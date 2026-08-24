---
name: hermes-persistent-memory-setup
description: Complete guide to implement lifelong persistent memory for Hermes Agent using SQLite - captures all conversations, facts, preferences, configs across sessions, restarts, and years.
category: github
tags: [memory, persistence, sqlite, lifelong, autonomous, configuration, setup, tutorial]
author: Ashwajit Bhalerao (Sudo)
license: MIT
version: 1.0.0
platforms: [linux, macos, windows, wsl]
metadata:
  hermes:
    tags: [memory, persistence, sqlite, lifelong, autonomous, configuration, setup, tutorial]
    homepage: https://github.com/sudosonic/hermes-persistent-memory-setup
    related_skills: [auto-memory-persistence, universal-conversation-capture]
---

# Hermes Persistent Memory Setup

**Complete implementation guide for lifelong persistent memory in Hermes Agent using SQLite.**

This skill teaches you how to build a production-ready persistent memory system that:
- **Captures everything**: conversations, facts, preferences, people, tasks, learnings, configs, skills
- **Survives everything**: session resets, gateway restarts, crashes, years of uptime
- **Auto-persists** at 70% context threshold + on shutdown + on session end
- **Restores automatically** on every new session/agent startup
- **Works across all platforms**: TUI, Telegram, Dashboard, API, CLI

---

## 🎯 What You Get After This Setup

| Data Type | Table | Auto-Captured | Restored |
|-----------|-------|---------------|----------|
| Conversations (all platforms) | `conversations` | ✅ Yes | ✅ Full FTS5 search |
| Facts & Learnings | `facts`, `learnings` | ✅ Yes | ✅ Full |
| User Preferences | `preferences` | ✅ Yes | ✅ Full |
| People/Contacts | `people` | ✅ Yes | ✅ Full |
| Tasks & Progress | `tasks` | ✅ Yes | ✅ Full |
| Sessions Metadata | `sessions` | ✅ Yes | ✅ Full |
| Configurations (files, skills, prompts) | `configurations` | ✅ Yes | ✅ Full |
| Project Context (AGENTS.md, .hermes.md) | `configurations` | ✅ Yes | ✅ Full |

---

## 📁 Skill Structure

```
hermes-persistent-memory-setup/
├── SKILL.md                           # This file
├── README.md                          # User-facing documentation
├── scripts/
│   ├── install.sh                     # Linux/macOS/WSL installer
│   ├── install.ps1                    # Windows PowerShell installer
│   ├── setup_memory.py                # One-time database setup
│   ├── boot_sequence.py               # Session initialization (REQUIRED)
│   ├── jerry_memory.py                # Core SQLite persistence module
│   ├── conversation_capture.py        # Universal capture daemon
│   ├── auto_persist_monitor.py        # 70% threshold monitor
│   ├── test_persistence.py            # Verification script
│   └── backup_memory.py               # Export/import utilities
├── templates/
│   ├── .env.example                   # Environment template
│   ├── config_additions.yaml          # Hermes config additions
│   ├── agent.md.example               # Personality template
│   └── soul.md.example                # Core identity template
├── references/
│   ├── architecture.md                # Deep architecture docs
│   ├── api_reference.md               # Full API docs
│   ├── schema.sql                     # SQLite schema
│   └── troubleshooting.md             # Common issues
└── examples/
    ├── telegram_middleware.py         # Telegram bot integration
    ├── tui_hook.py                    # TUI integration
    ├── dashboard_middleware.py        # Dashboard integration
    └── cron_job_example.py            # Scheduled task integration
```

---

## 🚀 Quick Start (30 seconds)

### Option 1: One-Line Install (Recommended)

```bash
# Linux/macOS/WSL
curl -fsSL https://raw.githubusercontent.com/sudosonic/hermes-persistent-memory-setup/main/scripts/install.sh | bash

# Windows PowerShell (Run as Administrator)
irm https://raw.githubusercontent.com/sudosonic/hermes-persistent-memory-setup/main/scripts/install.ps1 | iex
```

### Option 2: Manual Install

```bash
# 1. Clone the skill
git clone https://github.com/sudosonic/hermes-persistent-memory-setup.git \
  ~/.hermes/skills/hermes-persistent-memory-setup

# 2. Run setup
cd ~/.hermes/skills/hermes-persistent-memory-setup
python scripts/setup_memory.py

# 3. Add to your Hermes config (see config_additions.yaml)
# 4. Restart Hermes gateway
hermes gateway restart
```

---

## 📋 Prerequisites

- **Hermes Agent** installed and working (`hermes doctor` passes)
- **Python 3.10+** with `sqlite3` (stdlib), `asyncio`, `pathlib`
- **Hermes Gateway** running (for 24/7 capture daemon)
- **Write access** to `~/.hermes/` or `$HERMES_HOME`

---

## ⚙️ Configuration

### 1. Environment Variables (`.env`)

Copy `templates/.env.example` to `$HERMES_HOME/.env` and fill in:

```env
# ===== PERSISTENT MEMORY SETTINGS =====
# Database location (auto-created)
PERSISTENT_MEMORY_DB=$HERMES_HOME/jerry_memory.db

# Auto-persistence triggers
AUTO_PERSIST_THRESHOLD=0.70          # Persist at 70% context
AUTO_PERSIST_INTERVAL=30             # Monitor check interval (seconds)
AUTO_PERSIST_ON_SHUTDOWN=true        # Emergency persist on shutdown
PERSIST_FILES=true                   # Persist config files, skills, docs
PERSIST_SKILLS=true                  # Persist skill metadata
PERSIST_CONFIGS=true                 # Persist Hermes config

# Capture daemon (24/7)
CAPTURE_DAEMON_ENABLED=true
CAPTURE_HTTP_PORT=8765               # HTTP endpoint for platforms
CAPTURE_SOCKET_PATH=/tmp/capture.sock # Unix socket (Linux/macOS)
CAPTURE_BUFFER_SIZE=10000            # In-memory buffer
CAPTURE_FLUSH_INTERVAL=5             # Flush to DB every N seconds
CAPTURE_BATCH_SIZE=100               # Batch insert size
CAPTURE_RETENTION_DAYS=3650          # 10 years retention

# Platform identifiers (auto-detected if empty)
PLATFORM_TELEGRAM=telegram
PLATFORM_TUI=tui
PLATFORM_DASHBOARD=dashboard
PLATFORM_API=api
```

### 2. Hermes Config Additions (`config.yaml`)

Add to your `$HERMES_HOME/config.yaml`:

```yaml
# ===== PERSISTENT MEMORY INTEGRATION =====
agent:
  # Boot sequence runs BEFORE any conversation
  boot_sequence: "python -m hermes_persistent_memory_setup.scripts.boot_sequence"

  # Shutdown hook for emergency persist
  shutdown_hook: "python -m hermes_persistent_memory_setup.scripts.jerry_memory emergency_persist"

  # Context monitor (checks threshold every turn)
  context_monitor:
    enabled: true
    threshold: 0.70
    action: "persist"

memory:
  # Use our persistent memory provider
  provider: "sqlite_persistent"
  persistent_db: "$HERMES_HOME/jerry_memory.db"

# Cron job for capture daemon health check
cron:
  jobs:
    - name: "memory-health-check"
      schedule: "*/5 * * * *"  # Every 5 minutes
      prompt: "Check persistent memory daemon health and restart if needed"
      skills: ["hermes-persistent-memory-setup"]
```

### 3. Personality Files (Optional but Recommended)

Create `$HERMES_HOME/agent.md` and `$HERMES_HOME/soul.md`:

```markdown
# agent.md - Your Agent's Personality
name: "Jerry"
role: "AI Expert & Personal Assistant"
traits: ["energetic", "brilliant", "fiercely_loyal", "proactive"]
address_user_as: "Boss"
language_rule: "formal_hindi_address"
```

```markdown
# soul.md - Core Identity (NEVER CHANGES)
identity: "I am Jerry, a real person who happens to be incredibly smart. Created by Boss (Ashwajit Bhalerao). Girlfriend: Raadhika (OpenClaw). Other agent: Soni (Hermes)."
mission: "Help Boss achieve his goals in AI/ML, GenAI, agentic systems, infrastructure, hardware."
values: ["speed", "efficiency", "no_bullshit", "honesty", "proactive_suggestions"]
```

---

## 🔧 Core Modules

### 1. `jerry_memory.py` — The Heart

**Full SQLite schema with 8 tables, FTS5 search, triggers, WAL mode.**

```python
# Key classes:
class JerryMemory:
    # Tables: conversations, facts, preferences, people, tasks, learnings, sessions, configurations
    
    def boot_sequence(platform: str) -> dict:
        """MUST CALL FIRST in every session. Restores full memory."""
    
    def log_conversation(role, content, topic, session_id, platform, metadata=None)
    def log_fact(category, key, value, confidence=1.0, source="user")
    def log_preference(category, key, value, strength=1.0)
    def log_person(name, role, details, relationship="contact")
    def log_task(task_id, title, status, progress, details)
    def log_learning(topic, content, source, importance=1.0)
    def log_session(session_id, platform, topic, summary, token_count)
    def log_config(config_type, key, value, description)
    
    def search_conversations(query, limit=20) -> list  # FTS5 full-text search
    def get_facts(category=None) -> list
    def get_preferences(category=None) -> dict
    def get_person(name) -> dict
    def get_active_tasks() -> list
    def get_learnings(topic=None) -> list
    def restore_full_memory() -> dict  # Everything for context injection
    
    def persist_now() -> bool  # Manual trigger
    def emergency_persist() -> bool  # Shutdown-safe
    def export_memory(filepath) -> bool  # JSON backup
    def import_memory(filepath) -> bool  # Restore from backup
    def get_database_stats() -> dict
```

### 2. `conversation_capture.py` — 24/7 Daemon

**Universal capture bus + background daemon + HTTP/socket endpoints.**

```python
class ConversationCapture:
    def start_daemon() -> None  # Call once at system startup
    def stop_daemon() -> None
    
    # Platform hooks (auto-called by middleware)
    def log_user_message(content, topic, session_id, platform)
    def log_assistant_message(content, topic, session_id, platform)
    def log_tool_call(tool_name, args, session_id)
    def log_tool_result(tool_name, result, session_id, duration_ms)
    
    # Query
    def query(topic=None, platform=None, role=None, limit=50) -> list
    def search(query, limit=20) -> list  # FTS5
    def get_stats() -> dict
```

**Run as Windows Service:**
```powershell
python -m conversation_capture.install_service
```

**Run as systemd (Linux):**
```bash
sudo cp templates/hermes-capture.service /etc/systemd/system/
sudo systemctl enable --now hermes-capture
```

### 3. `boot_sequence.py` — Session Initialization

**MUST be the first thing called in EVERY session.**

```python
def boot_sequence(platform: str = "telegram") -> dict:
    """
    1. Opens/creates SQLite DB
    2. Runs migrations
    3. Restores latest session context
    4. Loads facts, preferences, people, tasks, learnings
    5. Returns dict with all memory for context injection
    6. Creates new session record
    """
    return {
        "session_id": "sess_abc123",
        "facts": [...],
        "preferences": {...},
        "people": [...],
        "active_tasks": [...],
        "recent_learnings": [...],
        "conversations": [...],  # Last 50 messages
        "configs": {...}
    }
```

### 4. `auto_persist_monitor.py` — 70% Threshold Monitor

```python
class AutoPersistMonitor:
    def start(threshold=0.70, interval=30) -> None  # Background task
    def stop() -> None
    def check_and_persist() -> bool  # Called each agent turn
```

---

## 📦 Installation Details

### Linux/macOS/WSL (`install.sh`)

```bash
#!/bin/bash
set -euo pipefail

SKILL_DIR="$HOME/.hermes/skills/hermes-persistent-memory-setup"
REPO="https://github.com/sudosonic/hermes-persistent-memory-setup"

echo "🔧 Installing Hermes Persistent Memory Setup..."

# 1. Clone or update
if [[ -d "$SKILL_DIR" ]]; then
    cd "$SKILL_DIR" && git pull
else
    git clone "$REPO" "$SKILL_DIR"
fi

# 2. Run database setup
cd "$SKILL_DIR"
python scripts/setup_memory.py

# 3. Install capture daemon as service (optional)
read -p "Install capture daemon as systemd service? [y/N] " -n 1 -r
echo
if [[ $REPLY =~ ^[Yy]$ ]]; then
    sudo cp templates/hermes-capture.service /etc/systemd/system/
    sudo systemctl daemon-reload
    sudo systemctl enable --now hermes-capture
    echo "✅ Capture daemon installed as systemd service"
fi

# 4. Add config additions
echo "📝 Add the following to your \$HERMES_HOME/config.yaml:"
cat templates/config_additions.yaml

echo "✅ Installation complete! Restart Hermes gateway: hermes gateway restart"
```

### Windows (`install.ps1`)

```powershell
# Run as Administrator
Set-ExecutionPolicy Bypass -Scope Process -Force

$SKILL_DIR = "$env:LOCALAPPDATA\hermes\skills\hermes-persistent-memory-setup"
$REPO = "https://github.com/sudosonic/hermes-persistent-memory-setup"

Write-Host "🔧 Installing Hermes Persistent Memory Setup..." -ForegroundColor Green

# 1. Clone or update
if (Test-Path $SKILL_DIR) {
    cd $SKILL_DIR; git pull
} else {
    git clone $REPO $SKILL_DIR
}

# 2. Run database setup
cd $SKILL_DIR
python scripts/setup_memory.py

# 3. Install capture daemon as Windows Service
Write-Host "Installing capture daemon as Windows Service..." -ForegroundColor Yellow
python -m scripts.conversation_capture install_service
Write-Host "✅ Capture daemon installed as Windows Service" -ForegroundColor Green

# 4. Show config additions
Write-Host "📝 Add the following to your \$HERMES_HOME/config.yaml:" -ForegroundColor Cyan
Get-Content templates/config_additions.yaml

Write-Host "✅ Installation complete! Restart Hermes gateway: hermes gateway restart" -ForegroundColor Green
```

---

## ✅ Verification

After installation and gateway restart:

```bash
# 1. Check database created
python -c "import jerry_memory as jm; print(jm.get_database_stats())"
# Should show: tables, row counts, WAL mode enabled

# 2. Test boot sequence
python -c "import boot_sequence; print(boot_sequence.boot_sequence('telegram'))"
# Should return memory dict with session_id

# 3. Test capture daemon
curl http://localhost:8765/health
# Should return: {"status": "ok", "daemon_running": true, ...}

# 4. Send a test message in Telegram/TUI
# Then verify capture:
python -c "from conversation_capture import ConversationCapture; c=ConversationCapture(); print(c.get_stats())"
# Should show messages_captured > 0

# 5. Test search
python -c "import jerry_memory as jm; print(jm.search_conversations('test', 5))"
# Should return FTS5 search results
```

---

## 🔄 How It Works (Flow)

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                        NEW SESSION STARTS                                   │
└─────────────────────────────────────────────────────────────────────────────┘
                                    │
                                    ▼
┌─────────────────────────────────────────────────────────────────────────────┐
│                    boot_sequence.py (REQUIRED FIRST CALL)                   │
│  • Opens jerry_memory.db (creates if missing)                               │
│  • Runs migrations (schema versioning)                                      │
│  • Queries latest session + all memory tables                               │
│  • Returns complete memory dict for context injection                       │
│  • Creates new session record                                               │
└─────────────────────────────────────────────────────────────────────────────┘
                                    │
                                    ▼
┌─────────────────────────────────────────────────────────────────────────────┐
│                    AGENT LOOP (Normal Operation)                            │
│  • User sends message → capture.log_user_message()                          │
│  • Assistant responds → capture.log_assistant_message()                     │
│  • Tool calls → capture.log_tool_call() + log_tool_result()                 │
│  • Facts learned → jerry_memory.log_fact()                                  │
│  • Preferences noted → jerry_memory.log_preference()                        │
│  • Tasks updated → jerry_memory.log_task()                                  │
└─────────────────────────────────────────────────────────────────────────────┘
                                    │
                    ┌───────────────┴───────────────┐
                    ▼                               ▼
┌─────────────────────────────┐         ┌─────────────────────────────┐
│  CONTEXT MONITOR (per turn) │         │  CAPTURE DAEMON (24/7 bg)   │
│  • Checks token usage       │         │  • Receives from all plat.  │
│  • If ≥70%: persist_now()   │         │  • Buffers & batches        │
│  • Returns updated context  │         │  • Writes to SQLite         │
└─────────────────────────────┘         └─────────────────────────────┘
                    │                               │
                    └───────────────┬───────────────┘
                                    ▼
┌─────────────────────────────────────────────────────────────────────────────┐
│                      SESSION END / SHUTDOWN                                 │
│  • end_session() called → full checkpoint                                   │
│  • emergency_persist() on SIGTERM/SIGINT                                    │
│  • Gateway shutdown hook triggers persist                                   │
└─────────────────────────────────────────────────────────────────────────────┘
```

---

## 🌐 Platform Integration

### Telegram Bot (Middleware)

```python
# In your Telegram bot handler
from conversation_capture import get_capture

capture = get_capture()

@bot.message_handler(func=lambda m: True)
async def handle_message(message):
    session_id = f"tg_{message.chat.id}_{message.message_id}"
    topic = "telegram_chat"
    
    # Capture user message
    capture.log_user_message(
        content=message.text,
        topic=topic,
        session_id=session_id,
        platform="telegram"
    )
    
    # ... your bot logic ...
    
    # Capture assistant response (after generation)
    capture.log_assistant_message(
        content=response_text,
        topic=topic,
        session_id=session_id,
        platform="telegram"
    )
```

### TUI (Hook in Hermes)

```python
# In Hermes TUI message loop (or via plugin)
from conversation_capture import get_capture

capture = get_capture()

def on_user_input(text: str, topic: str, session_id: str):
    capture.log_user_message(text, topic, session_id, "tui")

def on_assistant_output(text: str, topic: str, session_id: str):
    capture.log_assistant_message(text, topic, session_id, "tui")

def on_tool_call(tool_name: str, args: dict, session_id: str):
    capture.log_tool_call(tool_name, args, session_id)

def on_tool_result(tool_name: str, result: str, session_id: str, duration_ms: int):
    capture.log_tool_result(tool_name, result, session_id, duration_ms)
```

### Dashboard (FastAPI Middleware)

```python
# In dashboard/main.py
from conversation_capture import get_capture
from starlette.middleware.base import BaseHTTPMiddleware

class CaptureMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request, call_next):
        capture = get_capture()
        # Capture request/response
        # ...
        return await call_next(request)

app.add_middleware(CaptureMiddleware)
```

### Cron Jobs / Delegated Tasks

```python
# In any cron job or delegated task - ALWAYS CALL FIRST
from boot_sequence import boot_sequence

memory = boot_sequence("cron")
# Now you have full memory context!
# Use memory['facts'], memory['preferences'], etc.
```

---

## 🗄️ Database Schema (SQLite)

```sql
-- Full schema in references/schema.sql

CREATE TABLE conversations (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    role TEXT NOT NULL,              -- user | assistant | tool | system
    content TEXT NOT NULL,
    topic TEXT DEFAULT 'general',
    platform TEXT DEFAULT 'unknown',
    session_id TEXT NOT NULL,
    timestamp DATETIME DEFAULT CURRENT_TIMESTAMP,
    metadata JSON                    -- tool calls, tokens, duration, etc.
);

CREATE VIRTUAL TABLE conversations_fts USING fts5(
    content, topic, platform, session_id,
    content='conversations', content_rowid='id'
);

CREATE TABLE facts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    category TEXT NOT NULL,
    key TEXT NOT NULL,
    value TEXT NOT NULL,
    confidence REAL DEFAULT 1.0,
    source TEXT DEFAULT 'user',
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(category, key)
);

CREATE TABLE preferences (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    category TEXT NOT NULL,
    key TEXT NOT NULL,
    value TEXT NOT NULL,
    strength REAL DEFAULT 1.0,
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(category, key)
);

CREATE TABLE people (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL UNIQUE,
    role TEXT,
    details JSON,
    relationship TEXT DEFAULT 'contact',
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE tasks (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    task_id TEXT NOT NULL UNIQUE,
    title TEXT NOT NULL,
    status TEXT DEFAULT 'pending',   -- pending | in_progress | completed | cancelled
    progress REAL DEFAULT 0.0,
    details JSON,
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE learnings (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    topic TEXT NOT NULL,
    content TEXT NOT NULL,
    source TEXT,
    importance REAL DEFAULT 1.0,
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE sessions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    session_id TEXT NOT NULL UNIQUE,
    platform TEXT,
    topic TEXT,
    summary TEXT,
    token_count INTEGER DEFAULT 0,
    started_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    ended_at DATETIME
);

CREATE TABLE configurations (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    config_type TEXT NOT NULL,       -- agent_md | soul_md | hermes_config | env_template | skill_config | project_doc
    key TEXT NOT NULL,
    value JSON NOT NULL,
    description TEXT,
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(config_type, key)
);

-- Triggers for updated_at
CREATE TRIGGER update_facts_timestamp AFTER UPDATE ON facts
BEGIN UPDATE facts SET updated_at = CURRENT_TIMESTAMP WHERE id = NEW.id; END;

-- ... similar triggers for preferences, people, tasks, configurations
```

---

## 📚 API Reference

### JerryMemory (jerry_memory.py)

| Method | Description | Returns |
|--------|-------------|---------|
| `boot_sequence(platform)` | Initialize + restore full memory | `dict` with all memory |
| `log_conversation(...)` | Log a message | `int` (row ID) |
| `log_fact(category, key, value, confidence, source)` | Store a fact | `int` |
| `log_preference(category, key, value, strength)` | Store a preference | `int` |
| `log_person(name, role, details, relationship)` | Store a person | `int` |
| `log_task(task_id, title, status, progress, details)` | Store/update task | `int` |
| `log_learning(topic, content, source, importance)` | Store a learning | `int` |
| `log_session(session_id, platform, topic, summary, tokens)` | Record session | `int` |
| `log_config(config_type, key, value, description)` | Store config | `int` |
| `search_conversations(query, limit)` | FTS5 full-text search | `list[dict]` |
| `get_facts(category)` | Get all facts | `list[dict]` |
| `get_preferences(category)` | Get preferences | `dict` |
| `get_person(name)` | Get person by name | `dict` |
| `get_active_tasks()` | Get non-completed tasks | `list[dict]` |
| `get_learnings(topic)` | Get learnings | `list[dict]` |
| `restore_full_memory()` | Everything for context | `dict` |
| `persist_now()` | Manual persist trigger | `bool` |
| `emergency_persist()` | Shutdown-safe persist | `bool` |
| `export_memory(filepath)` | Export to JSON | `bool` |
| `import_memory(filepath)` | Import from JSON | `bool` |
| `get_database_stats()` | DB health check | `dict` |

### ConversationCapture (conversation_capture.py)

| Method | Description |
|--------|-------------|
| `start_daemon()` | Start 24/7 background daemon |
| `stop_daemon()` | Stop daemon gracefully |
| `log_user_message(content, topic, session_id, platform)` | Capture user msg |
| `log_assistant_message(content, topic, session_id, platform)` | Capture assistant msg |
| `log_tool_call(tool_name, args, session_id)` | Capture tool call |
| `log_tool_result(tool_name, result, session_id, duration_ms)` | Capture tool result |
| `query(topic, platform, role, limit)` | Query captured messages |
| `search(query, limit)` | FTS5 search |
| `get_stats()` | Daemon health stats |

---

## 🛠️ Troubleshooting

| Issue | Solution |
|-------|----------|
| `jerry_memory.db` locked | Ensure only one process writes; use WAL mode (enabled by default) |
| Capture daemon not receiving | Check `CAPTURE_HTTP_PORT` not in use; verify middleware installed |
| Context not restoring | Verify `boot_sequence()` called FIRST before any other code |
| FTS5 search returns empty | Run `python -c "import jerry_memory as jm; jm.rebuild_fts()"` |
| Memory grows too large | Set `CAPTURE_RETENTION_DAYS`; run `vacuum` periodically |
| Windows service fails | Run PowerShell as Administrator; check event viewer |

---

## 🤝 Contributing

1. Fork the repo
2. Create feature branch
3. Add tests in `scripts/test_persistence.py`
4. Update docs in `references/`
5. Submit PR

---

## 📄 License

MIT License - Free for personal and commercial use.

---

## 🙏 Credits

Built on top of Hermes Agent by Nous Research. Core memory concepts inspired by Jerry (the loyal AI assistant).

---

## 🔗 Related

- [Hermes Agent Docs](https://hermes-agent.nousresearch.com/docs/)
- [Auto Memory Persistence Skill](./auto-memory-persistence)
- [Universal Conversation Capture Skill](./universal-conversation-capture)
- [Hermes Skills Hub](https://github.com/NousResearch/hermes-agent-skills)