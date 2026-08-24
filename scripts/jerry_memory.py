#!/usr/bin/env python3
"""
================================================================================
Jerry Memory - Core SQLite Persistent Memory Module for Hermes Agent
================================================================================

Complete persistent memory system with 8 tables, FTS5 search, WAL mode,
triggers, and full CRUD operations for lifelong memory across sessions.

Tables:
- conversations: All messages (user, assistant, tool, system) + FTS5 index
- facts: Learned facts with confidence scores
- preferences: User preferences with strength
- people: Known people/contacts with relationships
- tasks: Task tracking with progress
- learnings: Accumulated learnings by topic
- sessions: Session metadata
- configurations: Config files, skills, prompts, project docs

Usage:
    from jerry_memory import JerryMemory
    
    jm = JerryMemory()
    jm.boot_sequence("telegram")  # MUST call first in every session
    jm.log_fact("user", "favorite_color", "blue")
    jm.log_preference("communication", "language", "hindi_formal")
    results = jm.search_conversations("UCCE PG", limit=10)
"""

import os
import sys
import sqlite3
import json
import hashlib
import atexit
import threading
from pathlib import Path
from datetime import datetime
from typing import Optional, List, Dict, Any, Union
from contextlib import contextmanager
from dataclasses import dataclass, asdict
import logging

# Setup logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# =============================================================================
# CONFIGURATION
# =============================================================================

def get_db_path() -> Path:
    """Get database path from environment or default."""
    db_path = os.environ.get("PERSISTENT_MEMORY_DB")
    if db_path:
        return Path(db_path).expanduser()
    
    hermes_home = os.environ.get("HERMES_HOME")
    if hermes_home:
        return Path(hermes_home).expanduser() / "jerry_memory.db"
    
    # Default fallback
    return Path.home() / ".hermes" / "jerry_memory.db"

DB_PATH = get_db_path()
DB_PATH.parent.mkdir(parents=True, exist_ok=True)

# Thread-local storage for connections
_local = threading.local()

# =============================================================================
# DATABASE CONNECTION MANAGEMENT
# =============================================================================

@contextmanager
def get_connection():
    """Get thread-local database connection with WAL mode."""
    if not hasattr(_local, 'conn') or _local.conn is None:
        _local.conn = sqlite3.connect(DB_PATH, check_same_thread=False)
        _local.conn.row_factory = sqlite3.Row
        # Enable WAL mode for concurrent access
        _local.conn.execute("PRAGMA journal_mode=WAL")
        _local.conn.execute("PRAGMA synchronous=NORMAL")
        _local.conn.execute("PRAGMA cache_size=-32768")  # 32MB cache
        _local.conn.execute("PRAGMA temp_store=MEMORY")
        _local.conn.execute("PRAGMA mmap_size=268435456")  # 256MB mmap
        
        # Register cleanup
        atexit.register(close_connection)
    
    try:
        yield _local.conn
    except Exception:
        _local.conn.rollback()
        raise

def close_connection():
    """Close thread-local connection."""
    if hasattr(_local, 'conn') and _local.conn is not None:
        _local.conn.close()
        _local.conn = None

# =============================================================================
# SCHEMA & MIGRATIONS
# =============================================================================

SCHEMA_VERSION = 1

SCHEMA_SQL = """
-- ===========================================================================
-- CORE TABLES
-- ===========================================================================

-- Conversations: All messages from all platforms
CREATE TABLE IF NOT EXISTS conversations (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    role TEXT NOT NULL CHECK (role IN ('user', 'assistant', 'tool', 'system', 'tool_call', 'tool_result')),
    content TEXT NOT NULL,
    topic TEXT DEFAULT 'general',
    platform TEXT DEFAULT 'unknown',
    session_id TEXT NOT NULL,
    timestamp DATETIME DEFAULT CURRENT_TIMESTAMP,
    metadata JSON  -- tool calls, tokens, duration, etc.
);

-- FTS5 Virtual Table for full-text search
CREATE VIRTUAL TABLE IF NOT EXISTS conversations_fts USING fts5(
    content, topic, platform, session_id,
    content='conversations', content_rowid='id'
);

-- Facts: Learned facts with confidence
CREATE TABLE IF NOT EXISTS facts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    category TEXT NOT NULL,
    key TEXT NOT NULL,
    value TEXT NOT NULL,
    confidence REAL DEFAULT 1.0 CHECK (confidence >= 0 AND confidence <= 1),
    source TEXT DEFAULT 'user',
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(category, key)
);

-- Preferences: User preferences with strength
CREATE TABLE IF NOT EXISTS preferences (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    category TEXT NOT NULL,
    key TEXT NOT NULL,
    value TEXT NOT NULL,
    strength REAL DEFAULT 1.0 CHECK (strength >= 0 AND strength <= 1),
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(category, key)
);

-- People: Known contacts
CREATE TABLE IF NOT EXISTS people (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL UNIQUE,
    role TEXT,
    details JSON,
    relationship TEXT DEFAULT 'contact',
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP
);

-- Tasks: Task tracking
CREATE TABLE IF NOT EXISTS tasks (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    task_id TEXT NOT NULL UNIQUE,
    title TEXT NOT NULL,
    status TEXT DEFAULT 'pending' CHECK (status IN ('pending', 'in_progress', 'completed', 'cancelled')),
    progress REAL DEFAULT 0.0 CHECK (progress >= 0 AND progress <= 1),
    details JSON,
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP
);

-- Learnings: Accumulated knowledge
CREATE TABLE IF NOT EXISTS learnings (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    topic TEXT NOT NULL,
    content TEXT NOT NULL,
    source TEXT,
    importance REAL DEFAULT 1.0 CHECK (importance >= 0 AND importance <= 1),
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP
);

-- Sessions: Session metadata
CREATE TABLE IF NOT EXISTS sessions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    session_id TEXT NOT NULL UNIQUE,
    platform TEXT,
    topic TEXT,
    summary TEXT,
    token_count INTEGER DEFAULT 0,
    started_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    ended_at DATETIME
);

-- Configurations: Config files, skills, prompts, project docs
CREATE TABLE IF NOT EXISTS configurations (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    config_type TEXT NOT NULL,
    key TEXT NOT NULL,
    value JSON NOT NULL,
    description TEXT,
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(config_type, key)
);

-- Schema version tracking
CREATE TABLE IF NOT EXISTS schema_version (
    version INTEGER PRIMARY KEY,
    applied_at DATETIME DEFAULT CURRENT_TIMESTAMP
);

-- ===========================================================================
-- INDEXES
-- ===========================================================================

CREATE INDEX IF NOT EXISTS idx_conversations_session ON conversations(session_id);
CREATE INDEX IF NOT EXISTS idx_conversations_topic ON conversations(topic);
CREATE INDEX IF NOT EXISTS idx_conversations_platform ON conversations(platform);
CREATE INDEX IF NOT EXISTS idx_conversations_timestamp ON conversations(timestamp);
CREATE INDEX IF NOT EXISTS idx_facts_category ON facts(category);
CREATE INDEX IF NOT EXISTS idx_preferences_category ON preferences(category);
CREATE INDEX IF NOT EXISTS idx_tasks_status ON tasks(status);
CREATE INDEX IF NOT EXISTS idx_learnings_topic ON learnings(topic);
CREATE INDEX IF NOT EXISTS idx_sessions_platform ON sessions(platform);
CREATE INDEX IF NOT EXISTS idx_config_type ON configurations(config_type);

-- ===========================================================================
-- TRIGGERS FOR updated_at
-- ===========================================================================

CREATE TRIGGER IF NOT EXISTS update_facts_timestamp 
AFTER UPDATE ON facts
BEGIN
    UPDATE facts SET updated_at = CURRENT_TIMESTAMP WHERE id = NEW.id;
END;

CREATE TRIGGER IF NOT EXISTS update_preferences_timestamp 
AFTER UPDATE ON preferences
BEGIN
    UPDATE preferences SET updated_at = CURRENT_TIMESTAMP WHERE id = NEW.id;
END;

CREATE TRIGGER IF NOT EXISTS update_people_timestamp 
AFTER UPDATE ON people
BEGIN
    UPDATE people SET updated_at = CURRENT_TIMESTAMP WHERE id = NEW.id;
END;

CREATE TRIGGER IF NOT EXISTS update_tasks_timestamp 
AFTER UPDATE ON tasks
BEGIN
    UPDATE tasks SET updated_at = CURRENT_TIMESTAMP WHERE id = NEW.id;
END;

CREATE TRIGGER IF NOT EXISTS update_configurations_timestamp 
AFTER UPDATE ON configurations
BEGIN
    UPDATE configurations SET updated_at = CURRENT_TIMESTAMP WHERE id = NEW.id;
END;

-- ===========================================================================
-- FTS5 TRIGGERS (keep FTS in sync)
-- ===========================================================================

CREATE TRIGGER IF NOT EXISTS conversations_ai AFTER INSERT ON conversations BEGIN
    INSERT INTO conversations_fts(rowid, content, topic, platform, session_id)
    VALUES (new.id, new.content, new.topic, new.platform, new.session_id);
END;

CREATE TRIGGER IF NOT EXISTS conversations_ad AFTER DELETE ON conversations BEGIN
    INSERT INTO conversations_fts(conversations_fts, rowid, content, topic, platform, session_id)
    VALUES ('delete', old.id, old.content, old.topic, old.platform, old.session_id);
END;

CREATE TRIGGER IF NOT EXISTS conversations_au AFTER UPDATE ON conversations BEGIN
    INSERT INTO conversations_fts(conversations_fts, rowid, content, topic, platform, session_id)
    VALUES ('delete', old.id, old.content, old.topic, old.platform, old.session_id);
    INSERT INTO conversations_fts(rowid, content, topic, platform, session_id)
    VALUES (new.id, new.content, new.topic, new.platform, new.session_id);
END;
"""

def init_database() -> bool:
    """Initialize database with schema."""
    try:
        with get_connection() as conn:
            conn.executescript(SCHEMA_SQL)
            
            # Check/set schema version
            cursor = conn.execute("SELECT version FROM schema_version ORDER BY version DESC LIMIT 1")
            row = cursor.fetchone()
            current_version = row[0] if row else 0
            
            if current_version < SCHEMA_VERSION:
                conn.execute("INSERT OR REPLACE INTO schema_version (version) VALUES (?)", (SCHEMA_VERSION,))
                conn.commit()
                logger.info(f"Database schema upgraded to version {SCHEMA_VERSION}")
            else:
                logger.info(f"Database schema version {current_version} OK")
        
        return True
    except Exception as e:
        logger.error(f"Failed to initialize database: {e}")
        return False

# =============================================================================
# CORE MEMORY CLASS
# =============================================================================

class JerryMemory:
    """Core persistent memory system for Hermes Agent."""
    
    def __init__(self, db_path: Optional[Path] = None):
        """Initialize memory system."""
        global DB_PATH
        if db_path:
            DB_PATH = db_path
        self.db_path = DB_PATH
        init_database()
    
    # -------------------------------------------------------------------------
    # SESSION MANAGEMENT
    # -------------------------------------------------------------------------
    
    def boot_sequence(self, platform: str = "telegram") -> Dict[str, Any]:
        """
        Initialize session and restore full memory context.
        MUST be called FIRST in every session/cron job/delegated task.
        """
        session_id = self._generate_session_id(platform)
        
        with get_connection() as conn:
            # Create new session record
            conn.execute("""
                INSERT INTO sessions (session_id, platform, topic, started_at)
                VALUES (?, ?, ?, ?)
            """, (session_id, platform, "general", datetime.now().isoformat()))
            conn.commit()
        
        # Restore all memory
        memory = self.restore_full_memory()
        memory["session_id"] = session_id
        memory["platform"] = platform
        memory["boot_time"] = datetime.now().isoformat()
        
        logger.info(f"Boot sequence complete: session={session_id}, platform={platform}")
        return memory
    
    def end_session(self, session_id: str, summary: str = "", token_count: int = 0) -> bool:
        """End session and create full checkpoint."""
        try:
            with get_connection() as conn:
                conn.execute("""
                    UPDATE sessions 
                    SET ended_at = ?, summary = ?, token_count = ?
                    WHERE session_id = ?
                """, (datetime.now().isoformat(), summary, token_count, session_id))
                conn.commit()
            
            # Full persist
            return self.persist_now()
        except Exception as e:
            logger.error(f"Failed to end session: {e}")
            return False
    
    def _generate_session_id(self, platform: str) -> str:
        """Generate unique session ID."""
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        import uuid
        return f"{platform}_{timestamp}_{uuid.uuid4().hex[:8]}"
    
    # -------------------------------------------------------------------------
    # CONVERSATION LOGGING
    # -------------------------------------------------------------------------
    
    def log_conversation(
        self,
        role: str,
        content: str,
        topic: str = "general",
        session_id: str = "",
        platform: str = "unknown",
        metadata: Optional[Dict] = None
    ) -> int:
        """Log a conversation message."""
        if not session_id:
            session_id = self._generate_session_id(platform)
        
        meta_json = json.dumps(metadata) if metadata else None
        
        with get_connection() as conn:
            cursor = conn.execute("""
                INSERT INTO conversations (role, content, topic, platform, session_id, metadata)
                VALUES (?, ?, ?, ?, ?, ?)
            """, (role, content, topic, platform, session_id, meta_json))
            conn.commit()
            return cursor.lastrowid
    
    # -------------------------------------------------------------------------
    # FACTS
    # -------------------------------------------------------------------------
    
    def log_fact(
        self,
        category: str,
        key: str,
        value: str,
        confidence: float = 1.0,
        source: str = "user"
    ) -> int:
        """Store or update a fact."""
        with get_connection() as conn:
            cursor = conn.execute("""
                INSERT INTO facts (category, key, value, confidence, source)
                VALUES (?, ?, ?, ?, ?)
                ON CONFLICT(category, key) DO UPDATE SET
                    value = excluded.value,
                    confidence = excluded.confidence,
                    source = excluded.source,
                    updated_at = CURRENT_TIMESTAMP
            """, (category, key, value, confidence, source))
            conn.commit()
            return cursor.lastrowid
    
    def get_facts(self, category: Optional[str] = None) -> List[Dict]:
        """Get all facts, optionally filtered by category."""
        with get_connection() as conn:
            if category:
                cursor = conn.execute(
                    "SELECT * FROM facts WHERE category = ? ORDER BY updated_at DESC",
                    (category,)
                )
            else:
                cursor = conn.execute("SELECT * FROM facts ORDER BY category, key")
            return [dict(row) for row in cursor.fetchall()]
    
    def get_fact(self, category: str, key: str) -> Optional[Dict]:
        """Get a specific fact."""
        with get_connection() as conn:
            cursor = conn.execute(
                "SELECT * FROM facts WHERE category = ? AND key = ?",
                (category, key)
            )
            row = cursor.fetchone()
            return dict(row) if row else None
    
    # -------------------------------------------------------------------------
    # PREFERENCES
    # -------------------------------------------------------------------------
    
    def log_preference(
        self,
        category: str,
        key: str,
        value: str,
        strength: float = 1.0
    ) -> int:
        """Store or update a user preference."""
        with get_connection() as conn:
            cursor = conn.execute("""
                INSERT INTO preferences (category, key, value, strength)
                VALUES (?, ?, ?, ?)
                ON CONFLICT(category, key) DO UPDATE SET
                    value = excluded.value,
                    strength = excluded.strength,
                    updated_at = CURRENT_TIMESTAMP
            """, (category, key, value, strength))
            conn.commit()
            return cursor.lastrowid
    
    def get_preferences(self, category: Optional[str] = None) -> Dict[str, Any]:
        """Get all preferences as a nested dict."""
        with get_connection() as conn:
            if category:
                cursor = conn.execute(
                    "SELECT * FROM preferences WHERE category = ? ORDER BY key",
                    (category,)
                )
            else:
                cursor = conn.execute("SELECT * FROM preferences ORDER BY category, key")
            
            result = {}
            for row in cursor.fetchall():
                cat = row["category"]
                if cat not in result:
                    result[cat] = {}
                result[cat][row["key"]] = {
                    "value": row["value"],
                    "strength": row["strength"],
                    "updated_at": row["updated_at"]
                }
            return result
    
    # -------------------------------------------------------------------------
    # PEOPLE
    # -------------------------------------------------------------------------
    
    def log_person(
        self,
        name: str,
        role: Optional[str] = None,
        details: Optional[Dict] = None,
        relationship: str = "contact"
    ) -> int:
        """Store or update a person."""
        details_json = json.dumps(details) if details else None
        
        with get_connection() as conn:
            cursor = conn.execute("""
                INSERT INTO people (name, role, details, relationship)
                VALUES (?, ?, ?, ?)
                ON CONFLICT(name) DO UPDATE SET
                    role = excluded.role,
                    details = excluded.details,
                    relationship = excluded.relationship,
                    updated_at = CURRENT_TIMESTAMP
            """, (name, role, details_json, relationship))
            conn.commit()
            return cursor.lastrowid
    
    def get_person(self, name: str) -> Optional[Dict]:
        """Get a person by name."""
        with get_connection() as conn:
            cursor = conn.execute("SELECT * FROM people WHERE name = ?", (name,))
            row = cursor.fetchone()
            if row:
                result = dict(row)
                if result["details"]:
                    result["details"] = json.loads(result["details"])
                return result
            return None
    
    def get_all_people(self) -> List[Dict]:
        """Get all known people."""
        with get_connection() as conn:
            cursor = conn.execute("SELECT * FROM people ORDER BY name")
            results = []
            for row in cursor.fetchall():
                result = dict(row)
                if result["details"]:
                    result["details"] = json.loads(result["details"])
                results.append(result)
            return results
    
    # -------------------------------------------------------------------------
    # TASKS
    # -------------------------------------------------------------------------
    
    def log_task(
        self,
        task_id: str,
        title: str,
        status: str = "pending",
        progress: float = 0.0,
        details: Optional[Dict] = None
    ) -> int:
        """Store or update a task."""
        details_json = json.dumps(details) if details else None
        
        with get_connection() as conn:
            cursor = conn.execute("""
                INSERT INTO tasks (task_id, title, status, progress, details)
                VALUES (?, ?, ?, ?, ?)
                ON CONFLICT(task_id) DO UPDATE SET
                    title = excluded.title,
                    status = excluded.status,
                    progress = excluded.progress,
                    details = excluded.details,
                    updated_at = CURRENT_TIMESTAMP
            """, (task_id, title, status, progress, details_json))
            conn.commit()
            return cursor.lastrowid
    
    def get_active_tasks(self) -> List[Dict]:
        """Get all non-completed tasks."""
        with get_connection() as conn:
            cursor = conn.execute("""
                SELECT * FROM tasks 
                WHERE status != 'completed' 
                ORDER BY updated_at DESC
            """)
            results = []
            for row in cursor.fetchall():
                result = dict(row)
                if result["details"]:
                    result["details"] = json.loads(result["details"])
                results.append(result)
            return results
    
    def get_task(self, task_id: str) -> Optional[Dict]:
        """Get a specific task."""
        with get_connection() as conn:
            cursor = conn.execute("SELECT * FROM tasks WHERE task_id = ?", (task_id,))
            row = cursor.fetchone()
            if row:
                result = dict(row)
                if result["details"]:
                    result["details"] = json.loads(result["details"])
                return result
            return None
    
    # -------------------------------------------------------------------------
    # LEARNINGS
    # -------------------------------------------------------------------------
    
    def log_learning(
        self,
        topic: str,
        content: str,
        source: Optional[str] = None,
        importance: float = 1.0
    ) -> int:
        """Store a learning."""
        with get_connection() as conn:
            cursor = conn.execute("""
                INSERT INTO learnings (topic, content, source, importance)
                VALUES (?, ?, ?, ?)
            """, (topic, content, source, importance))
            conn.commit()
            return cursor.lastrowid
    
    def get_learnings(self, topic: Optional[str] = None, limit: int = 50) -> List[Dict]:
        """Get learnings, optionally filtered by topic."""
        with get_connection() as conn:
            if topic:
                cursor = conn.execute("""
                    SELECT * FROM learnings 
                    WHERE topic = ? 
                    ORDER BY importance DESC, created_at DESC 
                    LIMIT ?
                """, (topic, limit))
            else:
                cursor = conn.execute("""
                    SELECT * FROM learnings 
                    ORDER BY importance DESC, created_at DESC 
                    LIMIT ?
                """, (limit,))
            return [dict(row) for row in cursor.fetchall()]
    
    # -------------------------------------------------------------------------
    # CONFIGURATIONS
    # -------------------------------------------------------------------------
    
    def log_config(
        self,
        config_type: str,
        key: str,
        value: Any,
        description: Optional[str] = None
    ) -> int:
        """Store a configuration (file, skill, prompt, etc.)."""
        value_json = json.dumps(value) if not isinstance(value, str) else value
        
        with get_connection() as conn:
            cursor = conn.execute("""
                INSERT INTO configurations (config_type, key, value, description)
                VALUES (?, ?, ?, ?)
                ON CONFLICT(config_type, key) DO UPDATE SET
                    value = excluded.value,
                    description = excluded.description,
                    updated_at = CURRENT_TIMESTAMP
            """, (config_type, key, value_json, description))
            conn.commit()
            return cursor.lastrowid
    
    def get_config(self, config_type: str, key: str) -> Optional[Any]:
        """Get a configuration value."""
        with get_connection() as conn:
            cursor = conn.execute(
                "SELECT value FROM configurations WHERE config_type = ? AND key = ?",
                (config_type, key)
            )
            row = cursor.fetchone()
            if row:
                try:
                    return json.loads(row["value"])
                except json.JSONDecodeError:
                    return row["value"]
            return None
    
    def get_all_configs(self, config_type: Optional[str] = None) -> List[Dict]:
        """Get all configurations."""
        with get_connection() as conn:
            if config_type:
                cursor = conn.execute(
                    "SELECT * FROM configurations WHERE config_type = ? ORDER BY key",
                    (config_type,)
                )
            else:
                cursor = conn.execute("SELECT * FROM configurations ORDER BY config_type, key")
            
            results = []
            for row in cursor.fetchall():
                result = dict(row)
                try:
                    result["value"] = json.loads(result["value"])
                except json.JSONDecodeError:
                    pass
                results.append(result)
            return results
    
    # -------------------------------------------------------------------------
    # SEARCH & QUERY
    # -------------------------------------------------------------------------
    
    def search_conversations(
        self,
        query: str,
        limit: int = 20,
        topic: Optional[str] = None,
        platform: Optional[str] = None,
        role: Optional[str] = None
    ) -> List[Dict]:
        """Full-text search across conversations using FTS5."""
        with get_connection() as conn:
            # Build FTS5 query
            fts_query = query
            sql = """
                SELECT c.*, bm25(conversations_fts) as rank
                FROM conversations_fts
                JOIN conversations c ON c.id = conversations_fts.rowid
                WHERE conversations_fts MATCH ?
            """
            params = [fts_query]
            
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
    
    def get_recent_conversations(
        self,
        session_id: Optional[str] = None,
        limit: int = 50
    ) -> List[Dict]:
        """Get recent conversations."""
        with get_connection() as conn:
            if session_id:
                cursor = conn.execute("""
                    SELECT * FROM conversations 
                    WHERE session_id = ?
                    ORDER BY timestamp DESC
                    LIMIT ?
                """, (session_id, limit))
            else:
                cursor = conn.execute("""
                    SELECT * FROM conversations 
                    ORDER BY timestamp DESC
                    LIMIT ?
                """, (limit,))
            return [dict(row) for row in cursor.fetchall()]
    
    # -------------------------------------------------------------------------
    # FULL MEMORY RESTORE
    # -------------------------------------------------------------------------
    
    def restore_full_memory(self) -> Dict[str, Any]:
        """Restore complete memory for context injection."""
        with get_connection() as conn:
            # Get latest session
            cursor = conn.execute("""
                SELECT * FROM sessions 
                ORDER BY started_at DESC 
                LIMIT 1
            """)
            latest_session = cursor.fetchone()
            
            # Get all facts
            cursor = conn.execute("SELECT * FROM facts ORDER BY category, key")
            facts = [dict(row) for row in cursor.fetchall()]
            
            # Get all preferences
            cursor = conn.execute("SELECT * FROM preferences ORDER BY category, key")
            prefs = [dict(row) for row in cursor.fetchall()]
            
            # Get all people
            cursor = conn.execute("SELECT * FROM people ORDER BY name")
            people = []
            for row in cursor.fetchall():
                p = dict(row)
                if p["details"]:
                    p["details"] = json.loads(p["details"])
                people.append(p)
            
            # Get active tasks
            cursor = conn.execute("""
                SELECT * FROM tasks WHERE status != 'completed' ORDER BY updated_at DESC
            """)
            tasks = []
            for row in cursor.fetchall():
                t = dict(row)
                if t["details"]:
                    t["details"] = json.loads(t["details"])
                tasks.append(t)
            
            # Get recent learnings
            cursor = conn.execute("""
                SELECT * FROM learnings ORDER BY importance DESC, created_at DESC LIMIT 20
            """)
            learnings = [dict(row) for row in cursor.fetchall()]
            
            # Get recent conversations (last 50)
            cursor = conn.execute("""
                SELECT * FROM conversations ORDER BY timestamp DESC LIMIT 50
            """)
            conversations = [dict(row) for row in cursor.fetchall()]
            
            # Get configurations
            cursor = conn.execute("SELECT * FROM configurations ORDER BY config_type, key")
            configs = []
            for row in cursor.fetchall():
                c = dict(row)
                try:
                    c["value"] = json.loads(c["value"])
                except json.JSONDecodeError:
                    pass
                configs.append(c)
        
        return {
            "latest_session": dict(latest_session) if latest_session else None,
            "facts": facts,
            "preferences": prefs,
            "people": people,
            "active_tasks": tasks,
            "recent_learnings": learnings,
            "conversations": list(reversed(conversations)),  # Chronological
            "configurations": configs,
            "restored_at": datetime.now().isoformat()
        }
    
    # -------------------------------------------------------------------------
    # PERSISTENCE OPERATIONS
    # -------------------------------------------------------------------------
    
    def persist_now(self) -> bool:
        """Force immediate persistence (checkpoint)."""
        try:
            with get_connection() as conn:
                # WAL checkpoint
                conn.execute("PRAGMA wal_checkpoint(TRUNCATE)")
                conn.commit()
            logger.info("Manual persistence completed")
            return True
        except Exception as e:
            logger.error(f"Persist failed: {e}")
            return False
    
    def emergency_persist(self) -> bool:
        """Emergency persistence for shutdown - minimal, fast."""
        try:
            with get_connection() as conn:
                # Quick checkpoint
                conn.execute("PRAGMA wal_checkpoint(PASSIVE)")
            logger.info("Emergency persistence completed")
            return True
        except Exception as e:
            logger.error(f"Emergency persist failed: {e}")
            return False
    
    # -------------------------------------------------------------------------
    # BACKUP / EXPORT / IMPORT
    # -------------------------------------------------------------------------
    
    def export_memory(self, filepath: Union[str, Path], compress: bool = True) -> bool:
        """Export entire memory to JSON file."""
        try:
            memory = self.restore_full_memory()
            
            # Add metadata
            export_data = {
                "exported_at": datetime.now().isoformat(),
                "schema_version": SCHEMA_VERSION,
                "database_path": str(self.db_path),
                "memory": memory
            }
            
            filepath = Path(filepath)
            filepath.parent.mkdir(parents=True, exist_ok=True)
            
            if compress and filepath.suffix == ".gz":
                import gzip
                with gzip.open(filepath, 'wt', encoding='utf-8') as f:
                    json.dump(export_data, f, indent=2, default=str)
            else:
                with open(filepath, 'w', encoding='utf-8') as f:
                    json.dump(export_data, f, indent=2, default=str)
            
            logger.info(f"Memory exported to {filepath}")
            return True
        except Exception as e:
            logger.error(f"Export failed: {e}")
            return False
    
    def import_memory(self, filepath: Union[str, Path]) -> bool:
        """Import memory from JSON file."""
        try:
            filepath = Path(filepath)
            
            if filepath.suffix == ".gz":
                import gzip
                with gzip.open(filepath, 'rt', encoding='utf-8') as f:
                    data = json.load(f)
            else:
                with open(filepath, 'r', encoding='utf-8') as f:
                    data = json.load(f)
            
            memory = data.get("memory", {})
            
            # Import each table
            with get_connection() as conn:
                # Facts
                for fact in memory.get("facts", []):
                    conn.execute("""
                        INSERT OR REPLACE INTO facts (category, key, value, confidence, source, created_at, updated_at)
                        VALUES (?, ?, ?, ?, ?, ?, ?)
                    """, (
                        fact["category"], fact["key"], fact["value"],
                        fact.get("confidence", 1.0), fact.get("source", "import"),
                        fact.get("created_at"), fact.get("updated_at")
                    ))
                
                # Preferences
                for pref in memory.get("preferences", []):
                    conn.execute("""
                        INSERT OR REPLACE INTO preferences (category, key, value, strength, created_at, updated_at)
                        VALUES (?, ?, ?, ?, ?, ?)
                    """, (
                        pref["category"], pref["key"], pref["value"],
                        pref.get("strength", 1.0),
                        pref.get("created_at"), pref.get("updated_at")
                    ))
                
                # People
                for person in memory.get("people", []):
                    details = json.dumps(person["details"]) if person.get("details") else None
                    conn.execute("""
                        INSERT OR REPLACE INTO people (name, role, details, relationship, created_at, updated_at)
                        VALUES (?, ?, ?, ?, ?, ?)
                    """, (
                        person["name"], person.get("role"), details,
                        person.get("relationship", "contact"),
                        person.get("created_at"), person.get("updated_at")
                    ))
                
                # Tasks
                for task in memory.get("active_tasks", []):
                    details = json.dumps(task["details"]) if task.get("details") else None
                    conn.execute("""
                        INSERT OR REPLACE INTO tasks (task_id, title, status, progress, details, created_at, updated_at)
                        VALUES (?, ?, ?, ?, ?, ?, ?)
                    """, (
                        task["task_id"], task["title"], task["status"],
                        task.get("progress", 0.0), details,
                        task.get("created_at"), task.get("updated_at")
                    ))
                
                # Learnings
                for learning in memory.get("recent_learnings", []):
                    conn.execute("""
                        INSERT INTO learnings (topic, content, source, importance, created_at)
                        VALUES (?, ?, ?, ?, ?)
                    """, (
                        learning["topic"], learning["content"],
                        learning.get("source"), learning.get("importance", 1.0),
                        learning.get("created_at")
                    ))
                
                # Configurations
                for config in memory.get("configurations", []):
                    value = json.dumps(config["value"]) if not isinstance(config["value"], str) else config["value"]
                    conn.execute("""
                        INSERT OR REPLACE INTO configurations (config_type, key, value, description, created_at, updated_at)
                        VALUES (?, ?, ?, ?, ?, ?)
                    """, (
                        config["config_type"], config["key"], value,
                        config.get("description"),
                        config.get("created_at"), config.get("updated_at")
                    ))
                
                conn.commit()
            
            # Rebuild FTS
            self.rebuild_fts()
            
            logger.info(f"Memory imported from {filepath}")
            return True
        except Exception as e:
            logger.error(f"Import failed: {e}")
            return False
    
    def rebuild_fts(self) -> bool:
        """Rebuild FTS5 index from conversations table."""
        try:
            with get_connection() as conn:
                conn.execute("INSERT INTO conversations_fts(conversations_fts) VALUES('rebuild')")
                conn.commit()
            logger.info("FTS5 index rebuilt")
            return True
        except Exception as e:
            logger.error(f"FTS rebuild failed: {e}")
            return False
    
    def get_database_stats(self) -> Dict[str, Any]:
        """Get database statistics."""
        with get_connection() as conn:
            stats = {
                "database_path": str(self.db_path),
                "database_size_bytes": self.db_path.stat().st_size if self.db_path.exists() else 0,
                "tables": {}
            }
            
            tables = [
                "conversations", "facts", "preferences", "people",
                "tasks", "learnings", "sessions", "configurations"
            ]
            
            for table in tables:
                cursor = conn.execute(f"SELECT COUNT(*) as count FROM {table}")
                stats["tables"][table] = cursor.fetchone()["count"]
            
            # FTS stats
            cursor = conn.execute("SELECT COUNT(*) as count FROM conversations_fts")
            stats["tables"]["conversations_fts"] = cursor.fetchone()["count"]
            
            # WAL info
            cursor = conn.execute("PRAGMA journal_mode")
            stats["journal_mode"] = cursor.fetchone()[0]
            
            cursor = conn.execute("PRAGMA page_count")
            stats["page_count"] = cursor.fetchone()[0]
            
            cursor = conn.execute("PRAGMA page_size")
            stats["page_size"] = cursor.fetchone()[0]
            
            return stats


# =============================================================================
# CONVENIENCE FUNCTIONS (Module-level API)
# =============================================================================

_default_instance: Optional[JerryMemory] = None

def get_memory() -> JerryMemory:
    """Get singleton JerryMemory instance."""
    global _default_instance
    if _default_instance is None:
        _default_instance = JerryMemory()
    return _default_instance

def boot_sequence(platform: str = "telegram") -> Dict[str, Any]:
    """Convenience function for boot sequence."""
    return get_memory().boot_sequence(platform)

def log_conversation(role: str, content: str, topic: str = "general", 
                     session_id: str = "", platform: str = "unknown",
                     metadata: Optional[Dict] = None) -> int:
    """Convenience function to log conversation."""
    return get_memory().log_conversation(role, content, topic, session_id, platform, metadata)

def log_fact(category: str, key: str, value: str, confidence: float = 1.0, source: str = "user") -> int:
    """Convenience function to log fact."""
    return get_memory().log_fact(category, key, value, confidence, source)

def log_preference(category: str, key: str, value: str, strength: float = 1.0) -> int:
    """Convenience function to log preference."""
    return get_memory().log_preference(category, key, value, strength)

def search_conversations(query: str, limit: int = 20, **kwargs) -> List[Dict]:
    """Convenience function to search conversations."""
    return get_memory().search_conversations(query, limit, **kwargs)

def restore_full_memory() -> Dict[str, Any]:
    """Convenience function to restore full memory."""
    return get_memory().restore_full_memory()

def persist_now() -> bool:
    """Convenience function to persist now."""
    return get_memory().persist_now()

def emergency_persist() -> bool:
    """Convenience function for emergency persist."""
    return get_memory().emergency_persist()

def export_memory(filepath: Union[str, Path], compress: bool = True) -> bool:
    """Convenience function to export memory."""
    return get_memory().export_memory(filepath, compress)

def import_memory(filepath: Union[str, Path]) -> bool:
    """Convenience function to import memory."""
    return get_memory().import_memory(filepath)

def get_database_stats() -> Dict[str, Any]:
    """Convenience function to get database stats."""
    return get_memory().get_database_stats()


# =============================================================================
# CLI ENTRY POINT
# =============================================================================

if __name__ == "__main__":
    import argparse
    
    parser = argparse.ArgumentParser(description="Jerry Memory - Persistent Memory for Hermes Agent")
    parser.add_argument("command", nargs="?", default="stats", 
                       choices=["stats", "init", "persist", "emergency", "export", "import", "rebuild-fts", "boot"])
    parser.add_argument("--platform", default="cli", help="Platform for boot sequence")
    parser.add_argument("--file", help="File path for export/import")
    parser.add_argument("--compress", action="store_true", default=True, help="Compress export")
    
    args = parser.parse_args()
    
    jm = JerryMemory()
    
    if args.command == "init":
        print("Initializing database...")
        if init_database():
            print("✅ Database initialized")
        else:
            print("❌ Failed to initialize")
            sys.exit(1)
    
    elif args.command == "stats":
        stats = jm.get_database_stats()
        print(json.dumps(stats, indent=2, default=str))
    
    elif args.command == "persist":
        if jm.persist_now():
            print("✅ Persisted")
        else:
            print("❌ Failed")
            sys.exit(1)
    
    elif args.command == "emergency":
        if jm.emergency_persist():
            print("✅ Emergency persist complete")
        else:
            print("❌ Failed")
            sys.exit(1)
    
    elif args.command == "export":
        filepath = args.file or f"{DB_PATH.parent}/memory_backup_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json.gz"
        if jm.export_memory(filepath, args.compress):
            print(f"✅ Exported to {filepath}")
        else:
            print("❌ Export failed")
            sys.exit(1)
    
    elif args.command == "import":
        if not args.file:
            print("❌ --file required for import")
            sys.exit(1)
        if jm.import_memory(args.file):
            print("✅ Imported")
        else:
            print("❌ Import failed")
            sys.exit(1)
    
    elif args.command == "rebuild-fts":
        if jm.rebuild_fts():
            print("✅ FTS5 index rebuilt")
        else:
            print("❌ Failed")
            sys.exit(1)
    
    elif args.command == "boot":
        memory = jm.boot_sequence(args.platform)
        print(f"✅ Boot complete: session={memory['session_id']}")
        print(json.dumps({k: v for k, v in memory.items() if k != 'conversations'}, indent=2, default=str))