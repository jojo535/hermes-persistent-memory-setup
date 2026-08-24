#!/usr/bin/env python3
"""
================================================================================
Conversation Capture Daemon - 24/7 Universal Conversation Capture for Hermes Agent
================================================================================

Captures ALL conversations from ALL platforms (Telegram, TUI, Dashboard, API, CLI)
and persists to SQLite automatically. Runs as background daemon with HTTP/socket
endpoints for platform integration.

Features:
- 24/7 background daemon (systemd/Windows Service)
- HTTP endpoint (port 8765) for platform middleware
- Unix socket / Named pipe for local high-performance capture
- In-memory buffering with batch flush to SQLite
- Bidirectional: captures user messages, assistant responses, tool calls, tool results
- FTS5 searchable
- Zero external dependencies (pure Python stdlib)

Usage:
    # Start daemon (call once at system startup)
    from conversation_capture import ConversationCapture
    capture = ConversationCapture()
    capture.start_daemon()
    
    # Platform integrations call these (auto-called by middleware)
    capture.log_user_message("Hello", "greeting", "sess_123", "telegram")
    capture.log_assistant_message("Hi there!", "greeting", "sess_123", "telegram")
    capture.log_tool_call("web_search", {"query": "UCCE"}, "sess_123")
    capture.log_tool_result("web_search", "UCCE is...", "sess_123", 1200)
    
    # Query
    messages = capture.query(topic="cisco_ucce", limit=50)
    results = capture.search("UCCE PG", limit=10)
"""

import os
import sys
import json
import sqlite3
import threading
import time
import queue
import signal
import atexit
import logging
from pathlib import Path
from datetime import datetime
from typing import Optional, List, Dict, Any, Union
from dataclasses import dataclass, asdict
from contextlib import contextmanager
from http.server import HTTPServer, BaseHTTPRequestHandler
import socket
import select

# Try to import optional dependencies
try:
    import win32serviceutil
    import win32service
    import win32event
    import servicemanager
    HAS_WIN32SERVICE = True
except ImportError:
    HAS_WIN32SERVICE = False

# =============================================================================
# CONFIGURATION
# =============================================================================

def get_config() -> Dict[str, Any]:
    """Get configuration from environment."""
    return {
        "db_path": Path(os.environ.get("PERSISTENT_MEMORY_DB", 
            Path(os.environ.get("HERMES_HOME", Path.home() / ".hermes")).expanduser() / "jerry_memory.db")),
        "http_port": int(os.environ.get("CAPTURE_HTTP_PORT", "8765")),
        "socket_path": os.environ.get("CAPTURE_SOCKET_PATH", "/tmp/hermes_capture.sock"),
        "pipe_path": os.environ.get("CAPTURE_PIPE_PATH", r"\\.\pipe\hermes_capture"),
        "buffer_size": int(os.environ.get("CAPTURE_BUFFER_SIZE", "10000")),
        "flush_interval": int(os.environ.get("CAPTURE_FLUSH_INTERVAL", "5")),
        "batch_size": int(os.environ.get("CAPTURE_BATCH_SIZE", "100")),
        "retention_days": int(os.environ.get("CAPTURE_RETENTION_DAYS", "3650")),
        "enabled": os.environ.get("CAPTURE_DAEMON_ENABLED", "true").lower() == "true",
        "log_level": os.environ.get("CAPTURE_LOG_LEVEL", "INFO"),
    }

CONFIG = get_config()

# Setup logging
logging.basicConfig(
    level=getattr(logging, CONFIG["log_level"]),
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# =============================================================================
# MESSAGE QUEUE & DATA STRUCTURES
# =============================================================================

@dataclass
class CaptureMessage:
    """Universal message format for capture."""
    role: str                    # user | assistant | tool_call | tool_result | system
    content: str                 # Message text or tool result
    topic: str = "general"       # Conversation topic/thread
    session_id: str = ""         # Session identifier
    platform: str = "unknown"    # telegram | tui | dashboard | api | cron | cli
    timestamp: str = ""          # ISO8601 (auto-generated if empty)
    metadata: Optional[Dict] = None  # tool_name, args, duration_ms, tokens, etc.
    
    def __post_init__(self):
        if not self.timestamp:
            self.timestamp = datetime.now().isoformat()
        if not self.session_id:
            self.session_id = f"{self.platform}_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
    
    def to_db_row(self) -> tuple:
        """Convert to database row tuple."""
        meta_json = json.dumps(self.metadata) if self.metadata else None
        return (
            self.role,
            self.content,
            self.topic,
            self.platform,
            self.session_id,
            self.timestamp,
            meta_json
        )

# Global message queue
_message_queue: queue.Queue = queue.Queue(maxsize=CONFIG["buffer_size"])
_daemon_thread: Optional[threading.Thread] = None
_daemon_running = False
_http_server: Optional[HTTPServer] = None
_socket_server: Optional[socket.socket] = None
_db_conn: Optional[sqlite3.Connection] = None
_db_lock = threading.Lock()

# =============================================================================
# DATABASE CONNECTION
# =============================================================================

@contextmanager
def get_db_connection():
    """Get database connection with proper configuration."""
    global _db_conn
    with _db_lock:
        if _db_conn is None:
            _db_conn = sqlite3.connect(CONFIG["db_path"], check_same_thread=False)
            _db_conn.row_factory = sqlite3.Row
            _db_conn.execute("PRAGMA journal_mode=WAL")
            _db_conn.execute("PRAGMA synchronous=NORMAL")
            _db_conn.execute("PRAGMA cache_size=-32768")
        yield _db_conn

def close_db_connection():
    """Close database connection."""
    global _db_conn
    with _db_lock:
        if _db_conn is not None:
            _db_conn.close()
            _db_conn = None

atexit.register(close_db_connection)

# =============================================================================
# DAEMON CORE
# =============================================================================

def _flush_batch(messages: List[CaptureMessage]) -> int:
    """Flush a batch of messages to database."""
    if not messages:
        return 0
    
    try:
        with get_db_connection() as conn:
            cursor = conn.cursor()
            for msg in messages:
                cursor.execute("""
                    INSERT INTO conversations (role, content, topic, platform, session_id, timestamp, metadata)
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                """, msg.to_db_row())
            conn.commit()
        return len(messages)
    except Exception as e:
        logger.error(f"Failed to flush batch: {e}")
        return 0

def _daemon_worker():
    """Background worker that flushes messages to database."""
    global _daemon_running
    
    batch = []
    last_flush = time.time()
    
    logger.info("Capture daemon worker started")
    
    while _daemon_running:
        try:
            # Get message with timeout
            try:
                msg = _message_queue.get(timeout=1.0)
                batch.append(msg)
            except queue.Empty:
                pass
            
            # Check if we should flush
            now = time.time()
            should_flush = (
                len(batch) >= CONFIG["batch_size"] or
                (batch and now - last_flush >= CONFIG["flush_interval"])
            )
            
            if should_flush:
                flushed = _flush_batch(batch)
                if flushed:
                    logger.debug(f"Flushed {flushed} messages to database")
                batch.clear()
                last_flush = now
                
        except Exception as e:
            logger.error(f"Daemon worker error: {e}")
            time.sleep(1)
    
    # Final flush on shutdown
    if batch:
        _flush_batch(batch)
    
    logger.info("Capture daemon worker stopped")

# =============================================================================
# HTTP SERVER FOR PLATFORM INTEGRATION
# =============================================================================

class CaptureRequestHandler(BaseHTTPRequestHandler):
    """HTTP request handler for capture endpoint."""
    
    def do_POST(self):
        """Handle POST /capture"""
        if self.path != "/capture":
            self.send_error(404)
            return
        
        try:
            content_length = int(self.headers.get('Content-Length', 0))
            body = self.rfile.read(content_length).decode('utf-8')
            data = json.loads(body)
            
            # Validate required fields
            required = ["role", "content", "topic", "session_id", "platform"]
            for field in required:
                if field not in data:
                    self.send_error(400, f"Missing required field: {field}")
                    return
            
            # Create message and queue it
            msg = CaptureMessage(**data)
            try:
                _message_queue.put_nowait(msg)
            except queue.Full:
                self.send_error(503, "Capture buffer full")
                return
            
            # Success response
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(json.dumps({"status": "ok", "queued": True}).encode())
            
        except json.JSONDecodeError:
            self.send_error(400, "Invalid JSON")
        except Exception as e:
            logger.error(f"HTTP handler error: {e}")
            self.send_error(500, str(e))
    
    def do_GET(self):
        """Handle GET /health"""
        if self.path == "/health":
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(json.dumps({
                "status": "ok",
                "daemon_running": _daemon_running,
                "queue_size": _message_queue.qsize(),
                "buffer_capacity": CONFIG["buffer_size"],
                "timestamp": datetime.now().isoformat()
            }).encode())
        elif self.path == "/stats":
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(json.dumps(get_stats()).encode())
        else:
            self.send_error(404)
    
    def log_message(self, format, *args):
        """Suppress default HTTP logging."""
        pass

def _http_server_worker():
    """Run HTTP server in background thread."""
    global _http_server
    
    server = HTTPServer(("0.0.0.0", CONFIG["http_port"]), CaptureRequestHandler)
    _http_server = server
    
    logger.info(f"HTTP capture server started on port {CONFIG['http_port']}")
    
    try:
        server.serve_forever()
    except Exception as e:
        logger.error(f"HTTP server error: {e}")
    finally:
        logger.info("HTTP capture server stopped")

# =============================================================================
# UNIX SOCKET / NAMED PIPE SERVER (High Performance)
# =============================================================================

def _socket_server_worker():
    """Run Unix socket / Named pipe server for high-performance local capture."""
    global _socket_server
    
    is_windows = sys.platform == "win32"
    
    if is_windows:
        # Windows Named Pipe
        import win32pipe
        import win32file
        import pywintypes
        
        pipe_name = CONFIG["pipe_path"]
        logger.info(f"Named pipe server starting on {pipe_name}")
        
        while _daemon_running:
            try:
                pipe = win32pipe.CreateNamedPipe(
                    pipe_name,
                    win32pipe.PIPE_ACCESS_DUPLEX,
                    win32pipe.PIPE_TYPE_MESSAGE | win32pipe.PIPE_READMODE_MESSAGE | win32pipe.PIPE_WAIT,
                    win32pipe.PIPE_UNLIMITED_INSTANCES,
                    65536, 65536, 0, None
                )
                
                win32pipe.ConnectNamedPipe(pipe, None)
                
                try:
                    while _daemon_running:
                        result, data = win32file.ReadFile(pipe, 65536)
                        if not data:
                            break
                        
                        try:
                            msg_data = json.loads(data.decode('utf-8'))
                            msg = CaptureMessage(**msg_data)
                            _message_queue.put_nowait(msg)
                            
                            # Send ack
                            win32file.WriteFile(pipe, json.dumps({"status": "ok"}).encode())
                        except Exception as e:
                            logger.error(f"Pipe message error: {e}")
                            win32file.WriteFile(pipe, json.dumps({"status": "error", "message": str(e)}).encode())
                
                finally:
                    win32file.CloseHandle(pipe)
                    
            except Exception as e:
                logger.error(f"Named pipe error: {e}")
                time.sleep(1)
    else:
        # Unix Domain Socket
        sock_path = CONFIG["socket_path"]
        
        # Clean up old socket
        try:
            os.unlink(sock_path)
        except OSError:
            pass
        
        server = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        server.bind(sock_path)
        server.listen(5)
        _socket_server = server
        
        logger.info(f"Unix socket server started on {sock_path}")
        
        while _daemon_running:
            try:
                ready, _, _ = select.select([server], [], [], 1.0)
                if not ready:
                    continue
                
                client, _ = server.accept()
                
                try:
                    data = client.recv(65536)
                    if data:
                        msg_data = json.loads(data.decode('utf-8'))
                        msg = CaptureMessage(**msg_data)
                        _message_queue.put_nowait(msg)
                        client.send(json.dumps({"status": "ok"}).encode())
                except Exception as e:
                    logger.error(f"Socket message error: {e}")
                    try:
                        client.send(json.dumps({"status": "error", "message": str(e)}).encode())
                    except:
                        pass
                finally:
                    client.close()
                    
            except Exception as e:
                logger.error(f"Socket server error: {e}")
                time.sleep(1)
        
        server.close()
        try:
            os.unlink(sock_path)
        except OSError:
            pass

# =============================================================================
# MAIN CAPTURE CLASS
# =============================================================================

class ConversationCapture:
    """Main conversation capture interface."""
    
    def __init__(self):
        self.started = False
    
    def start_daemon(self) -> bool:
        """Start the capture daemon (HTTP + socket + worker)."""
        global _daemon_running, _daemon_thread, _http_server
        
        if not CONFIG["enabled"]:
            logger.warning("Capture daemon disabled in config")
            return False
        
        if _daemon_running:
            logger.warning("Daemon already running")
            return True
        
        # Initialize database
        from jerry_memory import init_database
        init_database()
        
        _daemon_running = True
        
        # Start worker thread
        _daemon_thread = threading.Thread(target=_daemon_worker, daemon=True)
        _daemon_thread.start()
        
        # Start HTTP server thread
        http_thread = threading.Thread(target=_http_server_worker, daemon=True)
        http_thread.start()
        
        # Start socket server thread
        socket_thread = threading.Thread(target=_socket_server_worker, daemon=True)
        socket_thread.start()
        
        self.started = True
        logger.info("Conversation capture daemon started")
        return True
    
    def stop_daemon(self) -> bool:
        """Stop the capture daemon gracefully."""
        global _daemon_running, _http_server, _socket_server
        
        if not _daemon_running:
            return True
        
        _daemon_running = False
        
        # Stop HTTP server
        if _http_server:
            _http_server.shutdown()
            _http_server = None
        
        # Stop socket server
        if _socket_server:
            _socket_server.close()
            _socket_server = None
        
        # Wait for worker to finish
        if _daemon_thread:
            _daemon_thread.join(timeout=5)
        
        logger.info("Conversation capture daemon stopped")
        return True
    
    # -------------------------------------------------------------------------
    # PLATFORM HOOKS (Called by middleware)
    # -------------------------------------------------------------------------
    
    def log_user_message(
        self,
        content: str,
        topic: str,
        session_id: str,
        platform: str
    ) -> bool:
        """Capture a user message."""
        return self._log(CaptureMessage(
            role="user",
            content=content,
            topic=topic,
            session_id=session_id,
            platform=platform
        ))
    
    def log_assistant_message(
        self,
        content: str,
        topic: str,
        session_id: str,
        platform: str
    ) -> bool:
        """Capture an assistant response."""
        return self._log(CaptureMessage(
            role="assistant",
            content=content,
            topic=topic,
            session_id=session_id,
            platform=platform
        ))
    
    def log_tool_call(
        self,
        tool_name: str,
        args: Dict[str, Any],
        session_id: str
    ) -> bool:
        """Capture a tool call."""
        return self._log(CaptureMessage(
            role="tool_call",
            content=f"Tool: {tool_name}",
            topic="tool_calls",
            session_id=session_id,
            platform="system",
            metadata={"tool_name": tool_name, "args": args}
        ))
    
    def log_tool_result(
        self,
        tool_name: str,
        result: str,
        session_id: str,
        duration_ms: int
    ) -> bool:
        """Capture a tool result."""
        return self._log(CaptureMessage(
            role="tool_result",
            content=result,
            topic="tool_results",
            session_id=session_id,
            platform="system",
            metadata={"tool_name": tool_name, "duration_ms": duration_ms}
        ))
    
    def log_system_message(
        self,
        content: str,
        topic: str,
        session_id: str,
        platform: str
    ) -> bool:
        """Capture a system message."""
        return self._log(CaptureMessage(
            role="system",
            content=content,
            topic=topic,
            session_id=session_id,
            platform=platform
        ))
    
    def _log(self, msg: CaptureMessage) -> bool:
        """Queue a message for capture."""
        if not _daemon_running:
            # Auto-start if not running
            self.start_daemon()
        
        try:
            _message_queue.put_nowait(msg)
            return True
        except queue.Full:
            logger.warning("Capture buffer full, dropping message")
            return False
    
    # -------------------------------------------------------------------------
    # QUERY INTERFACE
    # -------------------------------------------------------------------------
    
    def query(
        self,
        topic: Optional[str] = None,
        platform: Optional[str] = None,
        role: Optional[str] = None,
        session_id: Optional[str] = None,
        limit: int = 50,
        offset: int = 0
    ) -> List[Dict]:
        """Query captured messages."""
        with get_db_connection() as conn:
            sql = "SELECT * FROM conversations WHERE 1=1"
            params = []
            
            if topic:
                sql += " AND topic = ?"
                params.append(topic)
            if platform:
                sql += " AND platform = ?"
                params.append(platform)
            if role:
                sql += " AND role = ?"
                params.append(role)
            if session_id:
                sql += " AND session_id = ?"
                params.append(session_id)
            
            sql += " ORDER BY timestamp DESC LIMIT ? OFFSET ?"
            params.extend([limit, offset])
            
            cursor = conn.execute(sql, params)
            return [dict(row) for row in cursor.fetchall()]
    
    def search(
        self,
        query: str,
        limit: int = 20,
        topic: Optional[str] = None,
        platform: Optional[str] = None,
        role: Optional[str] = None
    ) -> List[Dict]:
        """Full-text search using FTS5."""
        with get_db_connection() as conn:
            sql = """
                SELECT c.*, bm25(conversations_fts) as rank
                FROM conversations_fts
                JOIN conversations c ON c.id = conversations_fts.rowid
                WHERE conversations_fts MATCH ?
            """
            params = [query]
            
            if topic:
                sql += " AND c.topic = ?"
                params.append(topic)
            if platform:
                sql += " AND c.platform = ?"
                params.append(platform)
            if role:
                sql += " AND c.role = ?"
                params.append(role)
            
            sql += " ORDER BY rank LIMIT ?"
            params.append(limit)
            
            cursor = conn.execute(sql, params)
            return [dict(row) for row in cursor.fetchall()]
    
    def get_stats(self) -> Dict[str, Any]:
        """Get capture daemon statistics."""
        with get_db_connection() as conn:
            cursor = conn.execute("SELECT COUNT(*) as total FROM conversations")
            total = cursor.fetchone()["total"]
            
            cursor = conn.execute("""
                SELECT platform, COUNT(*) as count 
                FROM conversations 
                GROUP BY platform
            """)
            by_platform = {row["platform"]: row["count"] for row in cursor.fetchall()}
            
            cursor = conn.execute("""
                SELECT role, COUNT(*) as count 
                FROM conversations 
                GROUP BY role
            """)
            by_role = {row["role"]: row["count"] for row in cursor.fetchall()}
            
            cursor = conn.execute("""
                SELECT DATE(timestamp) as date, COUNT(*) as count
                FROM conversations
                WHERE timestamp > datetime('now', '-30 days')
                GROUP BY DATE(timestamp)
                ORDER BY date DESC
            """)
            by_date = [dict(row) for row in cursor.fetchall()]
        
        return {
            "daemon_running": _daemon_running,
            "queue_size": _message_queue.qsize(),
            "buffer_capacity": CONFIG["buffer_size"],
            "total_messages": total,
            "by_platform": by_platform,
            "by_role": by_role,
            "last_30_days": by_date,
            "config": {
                "http_port": CONFIG["http_port"],
                "flush_interval": CONFIG["flush_interval"],
                "batch_size": CONFIG["batch_size"],
                "retention_days": CONFIG["retention_days"]
            }
        }

# =============================================================================
# SINGLETON INSTANCE
# =============================================================================

_capture_instance: Optional[ConversationCapture] = None

def get_capture() -> ConversationCapture:
    """Get singleton ConversationCapture instance."""
    global _capture_instance
    if _capture_instance is None:
        _capture_instance = ConversationCapture()
    return _capture_instance

# Convenience functions
def log_user_message(content: str, topic: str, session_id: str, platform: str) -> bool:
    return get_capture().log_user_message(content, topic, session_id, platform)

def log_assistant_message(content: str, topic: str, session_id: str, platform: str) -> bool:
    return get_capture().log_assistant_message(content, topic, session_id, platform)

def log_tool_call(tool_name: str, args: Dict, session_id: str) -> bool:
    return get_capture().log_tool_call(tool_name, args, session_id)

def log_tool_result(tool_name: str, result: str, session_id: str, duration_ms: int) -> bool:
    return get_capture().log_tool_result(tool_name, result, session_id, duration_ms)

def query_messages(**kwargs) -> List[Dict]:
    return get_capture().query(**kwargs)

def search_messages(query: str, limit: int = 20, **kwargs) -> List[Dict]:
    return get_capture().search(query, limit, **kwargs)

def get_capture_stats() -> Dict[str, Any]:
    return get_capture().get_stats()

# =============================================================================
# WINDOWS SERVICE INSTALLATION
# =============================================================================

if HAS_WIN32SERVICE:
    class HermesCaptureService(win32serviceutil.ServiceFramework):
        """Windows Service for capture daemon."""
        _svc_name_ = "HermesCapture"
        _svc_display_name_ = "Hermes Agent Conversation Capture"
        _svc_description_ = "24/7 conversation capture daemon for Hermes Agent"
        
        def __init__(self, args):
            win32serviceutil.ServiceFramework.__init__(self, args)
            self.hWaitStop = win32event.CreateEvent(None, 0, 0, None)
            self.capture = ConversationCapture()
        
        def SvcStop(self):
            self.ReportServiceStatus(win32service.SERVICE_STOP_PENDING)
            self.capture.stop_daemon()
            win32event.SetEvent(self.hWaitStop)
        
        def SvcDoRun(self):
            self.capture.start_daemon()
            servicemanager.LogMsg(
                servicemanager.EVENTLOG_INFORMATION_TYPE,
                servicemanager.PYS_SERVICE_STARTED,
                (self._svc_name_, '')
            )
            win32event.WaitForSingleObject(self.hWaitStop, win32event.INFINITE)

def install_service():
    """Install Windows service."""
    if not HAS_WIN32SERVICE:
        raise RuntimeError("pywin32 not installed. Run: pip install pywin32")
    
    win32serviceutil.InstallService(
        HermesCaptureService.__module__ + ".HermesCaptureService",
        HermesCaptureService._svc_name_,
        HermesCaptureService._svc_display_name_,
        startType=win32service.SERVICE_AUTO_START
    )
    logger.info("Windows service installed")

def remove_service():
    """Remove Windows service."""
    if not HAS_WIN32SERVICE:
        raise RuntimeError("pywin32 not installed")
    
    win32serviceutil.RemoveService(HermesCaptureService._svc_name_)
    logger.info("Windows service removed")

# =============================================================================
# CLI ENTRY POINT
# =============================================================================

if __name__ == "__main__":
    import argparse
    
    parser = argparse.ArgumentParser(description="Conversation Capture Daemon")
    parser.add_argument("command", nargs="?", default="daemon",
                       choices=["daemon", "install-service", "remove-service", "stats", "health", "query", "search"])
    parser.add_argument("--query", help="Search query")
    parser.add_argument("--limit", type=int, default=20, help="Limit results")
    parser.add_argument("--topic", help="Filter by topic")
    parser.add_argument("--platform", help="Filter by platform")
    parser.add_argument("--role", help="Filter by role")
    
    args = parser.parse_args()
    
    capture = ConversationCapture()
    
    if args.command == "daemon":
        print("Starting capture daemon... (Ctrl+C to stop)")
        capture.start_daemon()
        try:
            while True:
                time.sleep(1)
        except KeyboardInterrupt:
            print("\nStopping...")
            capture.stop_daemon()
    
    elif args.command == "install-service":
        if not HAS_WIN32SERVICE:
            print("❌ pywin32 not installed. Run: pip install pywin32")
            sys.exit(1)
        install_service()
        print("✅ Windows service installed")
    
    elif args.command == "remove-service":
        if not HAS_WIN32SERVICE:
            print("❌ pywin32 not installed")
            sys.exit(1)
        remove_service()
        print("✅ Windows service removed")
    
    elif args.command == "stats":
        capture.start_daemon()
        time.sleep(1)
        stats = capture.get_stats()
        print(json.dumps(stats, indent=2, default=str))
        capture.stop_daemon()
    
    elif args.command == "health":
        capture.start_daemon()
        time.sleep(1)
        import urllib.request
        try:
            with urllib.request.urlopen(f"http://localhost:{CONFIG['http_port']}/health") as resp:
                print(resp.read().decode())
        except Exception as e:
            print(f"❌ Health check failed: {e}")
        capture.stop_daemon()
    
    elif args.command == "query":
        capture.start_daemon()
        time.sleep(0.5)
        results = capture.query(
            topic=args.topic,
            platform=args.platform,
            role=args.role,
            limit=args.limit
        )
        for r in results:
            print(f"[{r['platform']}] [{r['role']}] {r['content'][:100]}")
        capture.stop_daemon()
    
    elif args.command == "search":
        if not args.query:
            print("❌ --query required for search")
            sys.exit(1)
        capture.start_daemon()
        time.sleep(0.5)
        results = capture.search(args.query, args.limit, args.topic, args.platform, args.role)
        for r in results:
            print(f"[{r['platform']}] [{r['role']}] (rank: {r.get('rank', 'N/A'):.2f}) {r['content'][:100]}")
        capture.stop_daemon()