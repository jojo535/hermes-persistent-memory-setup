#!/usr/bin/env python3
"""
================================================================================
Boot Sequence - Session Initialization & Memory Restoration for Hermes Agent
================================================================================

Complete session boot system that restores full memory context, loads agent
personality, and prepares the agent for interaction. Handles all session types:
interactive (Telegram, TUI, Dashboard), cron jobs, delegated tasks, and CLI.

Features:
- Full memory restoration from SQLite
- Agent personality loading (soul.md, agent.md)
- Platform-specific initialization
- Context injection for immediate continuity
- Session tracking with unique IDs
- Automatic checkpoint on exit
- Graceful degradation if DB unavailable

Usage:
    from boot_sequence import BootSequence
    
    # In every session - MUST call first
    boot = BootSequence()
    context = boot.boot(platform="telegram")
    
    # context contains:
    # - session_id, platform, boot_time
    # - latest_session, facts, preferences, people
    # - active_tasks, recent_learnings, conversations
    # - configurations, agent_personality, soul
    
    # At session end
    boot.shutdown(summary="Completed task X", token_count=1500)
"""

import os
import sys
import json
import atexit
import signal
import logging
from pathlib import Path
from datetime import datetime
from typing import Optional, Dict, Any, List
from dataclasses import dataclass, asdict, field

# =============================================================================
# CONFIGURATION
# =============================================================================

def get_boot_config() -> Dict[str, Any]:
    """Get boot configuration from environment."""
    hermes_home = Path(os.environ.get("HERMES_HOME", Path.home() / ".hermes")).expanduser()
    
    return {
        "hermes_home": hermes_home,
        "db_path": Path(os.environ.get("PERSISTENT_MEMORY_DB", 
            hermes_home / "jerry_memory.db")),
        "soul_path": hermes_home / "soul.md",
        "agent_path": hermes_home / "agent.md",
        "config_path": hermes_home / "config.yaml",
        "memory_threshold": int(os.environ.get("BOOT_MEMORY_THRESHOLD", "70")),  # %
        "auto_persist": os.environ.get("BOOT_AUTO_PERSIST", "true").lower() == "true",
        "persist_interval": int(os.environ.get("BOOT_PERSIST_INTERVAL", "300")),  # seconds
        "log_level": os.environ.get("BOOT_LOG_LEVEL", "INFO"),
    }

BOOT_CONFIG = get_boot_config()

# Setup logging
logging.basicConfig(
    level=getattr(logging, BOOT_CONFIG["log_level"]),
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# =============================================================================
# DATA STRUCTURES
# =============================================================================

@dataclass
class BootContext:
    """Complete boot context returned after initialization."""
    session_id: str
    platform: str
    boot_time: str
    latest_session: Optional[Dict]
    facts: List[Dict]
    preferences: Dict[str, Dict]
    people: List[Dict]
    active_tasks: List[Dict]
    recent_learnings: List[Dict]
    conversations: List[Dict]
    configurations: List[Dict]
    agent_personality: Optional[Dict]
    soul: Optional[Dict]
    restored_at: str
    
    def __getitem__(self, key):
        """Allow dict-style access for backward compatibility."""
        return getattr(self, key)
    
    def get(self, key, default=None):
        """Allow dict-style get for backward compatibility."""
        return getattr(self, key, default)
    
    def __contains__(self, key):
        """Allow 'in' operator."""
        return hasattr(self, key)

@dataclass
class AgentPersonality:
    """Parsed agent personality from agent.md."""
    name: str = "Hermes"
    role: str = "AI Assistant"
    version: str = "1.0.0"
    traits: List[str] = field(default_factory=list)
    address_user_as: str = "User"
    language: Dict = field(default_factory=dict)
    style: Dict = field(default_factory=dict)
    expertise: List[str] = field(default_factory=list)
    relationships: Dict = field(default_factory=dict)
    rules: List[str] = field(default_factory=list)
    preferences: Dict = field(default_factory=dict)
    raw_content: str = ""

@dataclass
class Soul:
    """Parsed soul/core identity from soul.md."""
    identity: str = ""
    mission: str = ""
    values: List[str] = field(default_factory=list)
    relationships: Dict = field(default_factory=dict)
    hard_rules: List[str] = field(default_factory=list)
    behavior: Dict = field(default_factory=dict)
    memory_priorities: Dict = field(default_factory=dict)
    skills_philosophy: str = ""
    raw_content: str = ""

# =============================================================================
# MARKDOWN PARSERS
# =============================================================================

def parse_yaml_frontmatter(content: str) -> tuple[Dict[str, Any], str]:
    """Parse YAML frontmatter from markdown file."""
    import re
    
    # Match --- at start, then content, then ---
    match = re.match(r'^---\s*\n(.*?)\n---\s*\n(.*)$', content, re.DOTALL)
    if match:
        try:
            import yaml
            frontmatter = yaml.safe_load(match.group(1))
            body = match.group(2)
            return frontmatter or {}, body
        except Exception:
            pass
    return {}, content

def parse_agent_md(content: str) -> AgentPersonality:
    """Parse agent.md into AgentPersonality object."""
    frontmatter, body = parse_yaml_frontmatter(content)
    
    # Parse nested sections if they exist in body
    # For now, frontmatter contains all structured data
    return AgentPersonality(
        name=frontmatter.get("name", "Hermes"),
        role=frontmatter.get("role", "AI Assistant"),
        version=frontmatter.get("version", "1.0.0"),
        traits=frontmatter.get("traits", []),
        address_user_as=frontmatter.get("address_user_as", "User"),
        language=frontmatter.get("language", {}),
        style=frontmatter.get("style", {}),
        expertise=frontmatter.get("expertise", []),
        relationships=frontmatter.get("relationships", {}),
        rules=frontmatter.get("rules", []),
        preferences=frontmatter.get("preferences", {}),
        raw_content=content
    )

def parse_soul_md(content: str) -> Soul:
    """Parse soul.md into Soul object."""
    frontmatter, body = parse_yaml_frontmatter(content)
    
    return Soul(
        identity=frontmatter.get("identity", ""),
        mission=frontmatter.get("mission", ""),
        values=frontmatter.get("values", []),
        relationships=frontmatter.get("relationships", {}),
        hard_rules=frontmatter.get("hard_rules", []),
        behavior=frontmatter.get("behavior", {}),
        memory_priorities=frontmatter.get("memory_priorities", {}),
        skills_philosophy=frontmatter.get("skills_philosophy", ""),
        raw_content=content
    )

# =============================================================================
# BOOT SEQUENCE CLASS
# =============================================================================

class BootSequence:
    """Complete session boot sequence for Hermes Agent."""
    
    def __init__(
        self,
        platform: str = "cli",
        db_path: Optional[Path] = None,
        hermes_home: Optional[Path] = None
    ):
        """Initialize boot sequence."""
        self.platform = platform
        self.db_path = db_path or BOOT_CONFIG["db_path"]
        self.hermes_home = hermes_home or BOOT_CONFIG["hermes_home"]
        self.soul_path = self.hermes_home / "soul.md"
        self.agent_path = self.hermes_home / "agent.md"
        self.config_path = self.hermes_home / "config.yaml"
        
        self.session_id: Optional[str] = None
        self.boot_time: Optional[str] = None
        self._memory = None
        self._initialized = False
        self._shutdown_registered = False
        
        # Import memory module
        try:
            import jerry_memory
            self._memory = jerry_memory.get_memory()
        except ImportError:
            logger.warning("jerry_memory not available, using local fallback")
            self._memory = None
    
    def boot(self, platform: Optional[str] = None) -> BootContext:
        """
        Complete boot sequence - MUST be called first in every session.
        
        Returns full BootContext with all memory restored.
        """
        platform = platform or self.platform
        self.platform = platform
        
        logger.info(f"Starting boot sequence for platform: {platform}")
        
        # Step 1: Generate session ID
        self.session_id = self._generate_session_id(platform)
        self.boot_time = datetime.now().isoformat()
        
        # Step 2: Initialize database and create session record
        if self._memory:
            memory_context = self._memory.boot_sequence(platform)
        else:
            memory_context = self._fallback_boot(platform)
        
        # Step 3: Load agent personality
        agent_personality = self._load_agent_personality()
        
        # Step 4: Load soul/core identity
        soul = self._load_soul()
        
        # Step 5: Build complete context
        context = BootContext(
            session_id=self.session_id,
            platform=platform,
            boot_time=self.boot_time,
            latest_session=memory_context.get("latest_session"),
            facts=memory_context.get("facts", []),
            preferences=self._organize_preferences(memory_context.get("preferences", [])),
            people=memory_context.get("people", []),
            active_tasks=memory_context.get("active_tasks", []),
            recent_learnings=memory_context.get("recent_learnings", []),
            conversations=list(reversed(memory_context.get("conversations", []))),
            configurations=memory_context.get("configurations", []),
            agent_personality=asdict(agent_personality) if agent_personality else None,
            soul=asdict(soul) if soul else None,
            restored_at=datetime.now().isoformat()
        )
        
        # Step 6: Register shutdown handler
        if not self._shutdown_registered:
            atexit.register(self._on_shutdown)
            signal.signal(signal.SIGTERM, self._signal_handler)
            signal.signal(signal.SIGINT, self._signal_handler)
            self._shutdown_registered = True
        
        # Step 7: Log boot event
        self._log_boot_event(context)
        
        self._initialized = True
        logger.info(f"Boot complete: session={self.session_id}")
        
        return context
    
    def _generate_session_id(self, platform: str) -> str:
        """Generate unique session ID."""
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        import uuid
        return f"{platform}_{timestamp}_{uuid.uuid4().hex[:8]}"
    
    def _fallback_boot(self, platform: str) -> Dict[str, Any]:
        """Fallback boot when jerry_memory not available."""
        session_id = self._generate_session_id(platform)
        
        # Try to connect directly to SQLite
        try:
            import sqlite3
            conn = sqlite3.connect(self.db_path, check_same_thread=False)
            conn.row_factory = sqlite3.Row
            
            # Create session
            conn.execute("""
                INSERT INTO sessions (session_id, platform, topic, started_at)
                VALUES (?, ?, ?, ?)
            """, (session_id, platform, "general", self.boot_time))
            conn.commit()
            
            # Restore memory
            cursor = conn.execute("SELECT * FROM sessions ORDER BY started_at DESC LIMIT 1")
            latest_session = dict(cursor.fetchone()) if cursor.fetchone() else None
            
            cursor = conn.execute("SELECT * FROM facts ORDER BY category, key")
            facts = [dict(row) for row in cursor.fetchall()]
            
            cursor = conn.execute("SELECT * FROM preferences ORDER BY category, key")
            prefs = [dict(row) for row in cursor.fetchall()]
            
            cursor = conn.execute("SELECT * FROM people ORDER BY name")
            people = []
            for row in cursor.fetchall():
                p = dict(row)
                if p["details"]:
                    import json
                    p["details"] = json.loads(p["details"])
                people.append(p)
            
            cursor = conn.execute("SELECT * FROM tasks WHERE status != 'completed' ORDER BY updated_at DESC")
            tasks = []
            for row in cursor.fetchall():
                t = dict(row)
                if t["details"]:
                    import json
                    t["details"] = json.loads(t["details"])
                tasks.append(t)
            
            cursor = conn.execute("SELECT * FROM learnings ORDER BY importance DESC, created_at DESC LIMIT 20")
            learnings = [dict(row) for row in cursor.fetchall()]
            
            cursor = conn.execute("SELECT * FROM conversations ORDER BY timestamp DESC LIMIT 50")
            conversations = [dict(row) for row in cursor.fetchall()]
            
            cursor = conn.execute("SELECT * FROM configurations ORDER BY config_type, key")
            configs = []
            for row in cursor.fetchall():
                c = dict(row)
                try:
                    import json
                    c["value"] = json.loads(c["value"])
                except:
                    pass
                configs.append(c)
            
            conn.close()
            
            return {
                "session_id": session_id,
                "latest_session": latest_session,
                "facts": facts,
                "preferences": prefs,
                "people": people,
                "active_tasks": tasks,
                "recent_learnings": learnings,
                "conversations": conversations,
                "configurations": configs
            }
        except Exception as e:
            logger.error(f"Fallback boot failed: {e}")
            return {
                "session_id": session_id,
                "latest_session": None,
                "facts": [],
                "preferences": [],
                "people": [],
                "active_tasks": [],
                "recent_learnings": [],
                "conversations": [],
                "configurations": []
            }
    
    def _organize_preferences(self, prefs: List[Dict]) -> Dict[str, Dict]:
        """Organize flat preference list into nested dict by category."""
        result = {}
        for pref in prefs:
            cat = pref["category"]
            if cat not in result:
                result[cat] = {}
            result[cat][pref["key"]] = {
                "value": pref["value"],
                "strength": pref.get("strength", 1.0),
                "updated_at": pref.get("updated_at")
            }
        return result
    
    def _load_agent_personality(self) -> Optional[AgentPersonality]:
        """Load agent personality from agent.md."""
        try:
            if self.agent_path.exists():
                content = self.agent_path.read_text(encoding='utf-8')
                return parse_agent_md(content)
            else:
                logger.warning(f"agent.md not found at {self.agent_path}")
        except Exception as e:
            logger.error(f"Failed to load agent.md: {e}")
        return None
    
    def _load_soul(self) -> Optional[Soul]:
        """Load soul/core identity from soul.md."""
        try:
            if self.soul_path.exists():
                content = self.soul_path.read_text(encoding='utf-8')
                return parse_soul_md(content)
            else:
                logger.warning(f"soul.md not found at {self.soul_path}")
        except Exception as e:
            logger.error(f"Failed to load soul.md: {e}")
        return None
    
    def _log_boot_event(self, context: BootContext):
        """Log boot event to memory."""
        if self._memory:
            self._memory.log_conversation(
                role="system",
                content=f"Session started: {self.session_id} on {self.platform}",
                topic="system",
                session_id=self.session_id,
                platform=self.platform,
                metadata={
                    "event": "boot",
                    "facts_count": len(context.facts),
                    "preferences_categories": list(context.preferences.keys()),
                    "people_count": len(context.people),
                    "active_tasks_count": len(context.active_tasks),
                    "learnings_count": len(context.recent_learnings),
                    "conversations_restored": len(context.conversations)
                }
            )
    
    def _on_shutdown(self):
        """Called on normal shutdown."""
        self.shutdown()
    
    def _signal_handler(self, signum, frame):
        """Called on signal (SIGTERM, SIGINT)."""
        logger.info(f"Received signal {signum}, shutting down...")
        self.shutdown(summary=f"Interrupted by signal {signum}")
        sys.exit(0)
    
    def shutdown(self, summary: str = "", token_count: int = 0) -> bool:
        """Graceful shutdown with checkpoint."""
        if not self._initialized:
            return True
        
        logger.info(f"Shutting down session: {self.session_id}")
        
        try:
            if self._memory:
                self._memory.end_session(self.session_id, summary, token_count)
                if BOOT_CONFIG["auto_persist"]:
                    self._memory.persist_now()
            else:
                # Fallback: update session directly
                import sqlite3
                conn = sqlite3.connect(self.db_path)
                conn.execute("""
                    UPDATE sessions 
                    SET ended_at = ?, summary = ?, token_count = ?
                    WHERE session_id = ?
                """, (datetime.now().isoformat(), summary, token_count, self.session_id))
                conn.commit()
                conn.execute("PRAGMA wal_checkpoint(TRUNCATE)")
                conn.close()
            
            logger.info(f"Session {self.session_id} ended successfully")
            return True
        except Exception as e:
            logger.error(f"Shutdown failed: {e}")
            return False
    
    def emergency_shutdown(self) -> bool:
        """Emergency shutdown - minimal, fast."""
        if not self._initialized:
            return True
        
        try:
            if self._memory:
                self._memory.emergency_persist()
            else:
                import sqlite3
                conn = sqlite3.connect(self.db_path)
                conn.execute("PRAGMA wal_checkpoint(PASSIVE)")
                conn.close()
            
            logger.info("Emergency shutdown complete")
            return True
        except Exception as e:
            logger.error(f"Emergency shutdown failed: {e}")
            return False
    
    # -------------------------------------------------------------------------
    # CONVENIENCE METHODS (using restored context)
    # -------------------------------------------------------------------------
    
    def get_facts(self, category: Optional[str] = None) -> List[Dict]:
        """Get facts from restored memory."""
        if not self._initialized:
            raise RuntimeError("Must call boot() first")
        
        if self._memory:
            return self._memory.get_facts(category)
        
        # Return from cached context
        if category:
            return [f for f in self._memory.get("facts", []) if f["category"] == category]
        return self._memory.get("facts", [])
    
    def get_preferences(self, category: Optional[str] = None) -> Dict[str, Any]:
        """Get preferences from restored memory."""
        if not self._initialized:
            raise RuntimeError("Must call boot() first")
        
        if self._memory:
            return self._memory.get_preferences(category)
        
        prefs = self._organize_preferences(self._memory.get("preferences", []))
        if category:
            return prefs.get(category, {})
        return prefs
    
    def get_active_tasks(self) -> List[Dict]:
        """Get active tasks from restored memory."""
        if not self._initialized:
            raise RuntimeError("Must call boot() first")
        
        if self._memory:
            return self._memory.get_active_tasks()
        
        return self._memory.get("active_tasks", [])
    
    def search_conversations(
        self,
        query: str,
        limit: int = 20,
        **kwargs
    ) -> List[Dict]:
        """Search conversations using FTS5."""
        if not self._initialized:
            raise RuntimeError("Must call boot() first")
        
        if self._memory:
            return self._memory.search_conversations(query, limit, **kwargs)
        
        # Fallback: simple text search
        results = []
        for conv in self._memory.get("conversations", []):
            if query.lower() in conv.get("content", "").lower():
                results.append(conv)
                if len(results) >= limit:
                    break
        return results
    
    def log_fact(self, category: str, key: str, value: str, **kwargs) -> int:
        """Log a fact during session."""
        if self._memory:
            return self._memory.log_fact(category, key, value, **kwargs)
        raise RuntimeError("Memory module not available")
    
    def log_preference(self, category: str, key: str, value: str, **kwargs) -> int:
        """Log a preference during session."""
        if self._memory:
            return self._memory.log_preference(category, key, value, **kwargs)
        raise RuntimeError("Memory module not available")
    
    def log_conversation(self, role: str, content: str, **kwargs) -> int:
        """Log a conversation message during session."""
        if self._memory:
            return self._memory.log_conversation(
                role=role,
                content=content,
                session_id=self.session_id,
                platform=self.platform,
                **kwargs
            )
        raise RuntimeError("Memory module not available")
    
    def inject_context(self, system_prompt: str) -> str:
        """Inject restored memory into system prompt for continuity."""
        if not self._initialized:
            raise RuntimeError("Must call boot() first")
        
        context_parts = []
        
        # Soul/Identity
        if self.soul_path.exists():
            context_parts.append(f"=== CORE IDENTITY ===\n{self.soul_path.read_text()}")
        
        # Agent Personality
        if self.agent_path.exists():
            context_parts.append(f"=== AGENT PERSONALITY ===\n{self.agent_path.read_text()}")
        
        # Key Facts
        facts = self.get_facts()
        if facts:
            fact_lines = []
            for f in facts:
                fact_lines.append(f"  [{f['category']}] {f['key']}: {f['value']}")
            context_parts.append(f"=== KNOWN FACTS ===\n" + "\n".join(fact_lines))
        
        # Preferences
        prefs = self.get_preferences()
        if prefs:
            pref_lines = []
            for cat, cat_prefs in prefs.items():
                for key, val in cat_prefs.items():
                    pref_lines.append(f"  [{cat}] {key}: {val['value']}")
            context_parts.append(f"=== USER PREFERENCES ===\n" + "\n".join(pref_lines))
        
        # People
        if self._memory:
            people = self._memory.get_all_people()
        else:
            people = self._memory.get("people", [])
        if people:
            people_lines = []
            for p in people:
                role = p.get("role", "contact")
                rel = p.get("relationship", "contact")
                people_lines.append(f"  {p['name']} ({role}, {rel})")
            context_parts.append(f"=== KNOWN PEOPLE ===\n" + "\n".join(people_lines))
        
        # Active Tasks
        tasks = self.get_active_tasks()
        if tasks:
            task_lines = []
            for t in tasks:
                task_lines.append(f"  [{t['status']}] {t['title']} ({t.get('progress', 0)*100:.0f}%)")
            context_parts.append(f"=== ACTIVE TASKS ===\n" + "\n".join(task_lines))
        
        # Recent Conversations (last 10)
        if self._memory:
            conversations = self._memory.get_recent_conversations(self.session_id, 10)
        else:
            conversations = self._memory.get("conversations", [])[-10:]
        if conversations:
            conv_lines = []
            for c in conversations:
                role = c.get("role", "unknown")
                content = c.get("content", "")[:200]
                conv_lines.append(f"  [{role}] {content}")
            context_parts.append(f"=== RECENT CONVERSATION ===\n" + "\n".join(conv_lines))
        
        context_injection = "\n\n".join(context_parts)
        
        return f"{system_prompt}\n\n=== RESTORED MEMORY CONTEXT ===\n{context_injection}"


# =============================================================================
# SINGLETON & CONVENIENCE FUNCTIONS
# =============================================================================

_boot_instance: Optional[BootSequence] = None

def get_boot_sequence() -> BootSequence:
    """Get singleton BootSequence instance."""
    global _boot_instance
    if _boot_instance is None:
        _boot_instance = BootSequence()
    return _boot_instance

def boot_session(platform: str = "cli") -> BootContext:
    """Convenience function to boot a session."""
    return get_boot_sequence().boot(platform)

def shutdown_session(summary: str = "", token_count: int = 0) -> bool:
    """Convenience function to shutdown session."""
    return get_boot_sequence().shutdown(summary, token_count)

def inject_memory_context(system_prompt: str) -> str:
    """Convenience function to inject memory context."""
    return get_boot_sequence().inject_context(system_prompt)


# =============================================================================
# PLATFORM-SPECIFIC BOOT FUNCTIONS
# =============================================================================

def boot_telegram() -> BootContext:
    """Boot for Telegram platform."""
    return boot_session("telegram")

def boot_tui() -> BootContext:
    """Boot for TUI/Terminal platform."""
    return boot_session("tui")

def boot_dashboard() -> BootContext:
    """Boot for Web Dashboard platform."""
    return boot_session("dashboard")

def boot_api() -> BootContext:
    """Boot for API/Headless platform."""
    return boot_session("api")

def boot_cron(job_name: str = "") -> BootContext:
    """Boot for cron job."""
    platform = f"cron_{job_name}" if job_name else "cron"
    return boot_session(platform)

def boot_delegated(task_name: str = "") -> BootContext:
    """Boot for delegated task."""
    platform = f"delegated_{task_name}" if task_name else "delegated"
    return boot_session(platform)


# =============================================================================
# CLI ENTRY POINT
# =============================================================================

if __name__ == "__main__":
    import argparse
    
    parser = argparse.ArgumentParser(description="Boot Sequence - Session Initialization")
    parser.add_argument("command", nargs="?", default="boot",
                       choices=["boot", "inject", "test"])
    parser.add_argument("--platform", default="cli", help="Platform type")
    parser.add_argument("--prompt", help="System prompt to inject context into")
    
    args = parser.parse_args()
    
    if args.command == "boot":
        context = boot_session(args.platform)
        print(f"✅ Boot complete!")
        print(f"  Session: {context.session_id}")
        print(f"  Platform: {context.platform}")
        print(f"  Facts: {len(context.facts)}")
        print(f"  Preferences: {sum(len(v) for v in context.preferences.values())} across {len(context.preferences)} categories")
        print(f"  People: {len(context.people)}")
        print(f"  Active Tasks: {len(context.active_tasks)}")
        print(f"  Recent Learnings: {len(context.recent_learnings)}")
        print(f"  Conversations: {len(context.conversations)}")
        print(f"  Agent Personality: {'✓' if context.agent_personality else '✗'}")
        print(f"  Soul: {'✓' if context.soul else '✗'}")
    
    elif args.command == "inject":
        if not args.prompt:
            print("❌ --prompt required for inject")
            sys.exit(1)
        boot_session(args.platform)
        result = inject_memory_context(args.prompt)
        print(result)
    
    elif args.command == "test":
        # Test all platform boots
        for platform in ["telegram", "tui", "dashboard", "api", "cron_test", "delegated_test"]:
            try:
                ctx = boot_session(platform)
                print(f"✅ {platform}: {ctx.session_id}")
                shutdown_session()
            except Exception as e:
                print(f"❌ {platform}: {e}")