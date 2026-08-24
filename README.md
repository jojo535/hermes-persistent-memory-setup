# Hermes Persistent Memory Setup

> **Complete guide to implement lifelong persistent memory for Hermes Agent using SQLite** — captures all conversations, facts, preferences, configs across sessions, restarts, and years.

[![Hermes Agent](https://img.shields.io/badge/Hermes-Agent-blue?logo=github)](https://github.com/NousResearch/hermes-agent)
[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)
[![Platform](https://img.shields.io/badge/Platform-Linux%20%7C%20macOS%20%7C%20Windows%20%7C%20WSL-lightgrey)]()
[![Python](https://img.shields.io/badge/Python-3.10%2B-blue)]()

---

## 🎯 What This Does

| Feature | Description |
|---------|-------------|
| **Lifelong Memory** | SQLite database survives session resets, gateway restarts, crashes, years |
| **Auto-Persist at 70%** | Proactively saves before context window fills up |
| **24/7 Capture Daemon** | Captures from Telegram, TUI, Dashboard, API automatically |
| **Full Restoration** | `boot_sequence()` restores everything on every new session |
| **FTS5 Search** | Full-text search across all conversations instantly |
| **Cross-Platform** | Works on Linux, macOS, Windows, WSL |
| **Zero External Deps** | Pure Python + SQLite (stdlib), no cloud required |

---

## 📊 Data Captured & Restored

| Data Type | Auto-Captured | Searchable | Restored |
|-----------|---------------|------------|----------|
| Conversations (all platforms) | ✅ | ✅ FTS5 | ✅ |
| Facts & Learnings | ✅ | ✅ | ✅ |
| User Preferences | ✅ | ✅ | ✅ |
| People/Contacts | ✅ | ✅ | ✅ |
| Tasks & Progress | ✅ | ✅ | ✅ |
| Sessions Metadata | ✅ | ✅ | ✅ |
| Config Files (agent.md, config.yaml, skills) | ✅ | ✅ | ✅ |
| Project Context (AGENTS.md, .hermes.md) | ✅ | ✅ | ✅ |

---

## 🚀 Quick Install (30 seconds)

### Linux / macOS / WSL

```bash
# One-liner (recommended)
curl -fsSL https://raw.githubusercontent.com/sudosonic/hermes-persistent-memory-setup/main/scripts/install.sh | bash

# Or manual
git clone https://github.com/sudosonic/hermes-persistent-memory-setup.git \
  ~/.hermes/skills/hermes-persistent-memory-setup
cd ~/.hermes/skills/hermes-persistent-memory-setup
python scripts/setup_memory.py
```

### Windows (PowerShell as Administrator)

```powershell
# One-liner
irm https://raw.githubusercontent.com/sudosonic/hermes-persistent-memory-setup/main/scripts/install.ps1 | iex

# Or manual
git clone https://github.com/sudosonic/hermes-persistent-memory-setup.git \
  $env:LOCALAPPDATA\hermes\skills\hermes-persistent-memory-setup
cd $env:LOCALAPPDATA\hermes\skills\hermes-persistent-memory-setup
python scripts/setup_memory.py
```

---

## ⚙️ Configuration (Required)

### 1. Add to `$HERMES_HOME/.env`

```env
# Copy from templates/.env.example and customize
PERSISTENT_MEMORY_DB=$HERMES_HOME/jerry_memory.db
AUTO_PERSIST_THRESHOLD=0.70
AUTO_PERSIST_INTERVAL=30
AUTO_PERSIST_ON_SHUTDOWN=true
PERSIST_FILES=true
PERSIST_SKILLS=true
PERSIST_CONFIGS=true

CAPTURE_DAEMON_ENABLED=true
CAPTURE_HTTP_PORT=8765
CAPTURE_BUFFER_SIZE=10000
CAPTURE_FLUSH_INTERVAL=5
CAPTURE_BATCH_SIZE=100
CAPTURE_RETENTION_DAYS=3650
```

### 2. Add to `$HERMES_HOME/config.yaml`

```yaml
# Copy from templates/config_additions.yaml
agent:
  boot_sequence: "python -m hermes_persistent_memory_setup.scripts.boot_sequence"
  shutdown_hook: "python -m hermes_persistent_memory_setup.scripts.jerry_memory emergency_persist"
  context_monitor:
    enabled: true
    threshold: 0.70
    action: "persist"

memory:
  provider: "sqlite_persistent"
  persistent_db: "$HERMES_HOME/jerry_memory.db"

cron:
  jobs:
    - name: "memory-health-check"
      schedule: "*/5 * * * *"
      prompt: "Check persistent memory daemon health and restart if needed"
      skills: ["hermes-persistent-memory-setup"]
```

### 3. Create Personality Files (Optional)

```bash
# $HERMES_HOME/agent.md
name: "YourAgentName"
role: "Your Role"
traits: ["trait1", "trait2"]
address_user_as: "Boss"

# $HERMES_HOME/soul.md
identity: "Core identity that never changes"
mission: "Your mission"
values: ["value1", "value2"]
```

---

## 🔄 Restart Hermes Gateway

```bash
# From a SEPARATE terminal (not inside gateway session)
hermes gateway restart
```

---

## ✅ Verify Installation

```bash
# 1. Database created with tables
python -c "import jerry_memory as jm; print(jm.get_database_stats())"

# 2. Boot sequence works
python -c "import boot_sequence; print(boot_sequence.boot_sequence('telegram'))"

# 3. Capture daemon healthy
curl http://localhost:8765/health

# 4. Send a test message in Telegram/TUI
# Then check capture:
python -c "from conversation_capture import ConversationCapture; c=ConversationCapture(); print(c.get_stats())"

# 5. Search conversations
python -c "import jerry_memory as jm; print(jm.search_conversations('test', 5))"
```

---

## 📁 Project Structure

```
hermes-persistent-memory-setup/
├── SKILL.md                      # Full technical documentation
├── README.md                     # This file
├── LICENSE                       # MIT License
├── scripts/
│   ├── install.sh                # Linux/macOS/WSL installer
│   ├── install.ps1               # Windows installer
│   ├── setup_memory.py           # One-time DB setup
│   ├── boot_sequence.py          # Session init (REQUIRED)
│   ├── jerry_memory.py           # Core SQLite module
│   ├── conversation_capture.py   # 24/7 capture daemon
│   ├── auto_persist_monitor.py   # 70% threshold monitor
│   ├── test_persistence.py       # Verification tests
│   └── backup_memory.py          # Export/import utilities
├── templates/
│   ├── .env.example              # Environment template
│   ├── config_additions.yaml     # Hermes config additions
│   ├── agent.md.example          # Personality template
│   └── soul.md.example           # Identity template
├── references/
│   ├── architecture.md           # Deep architecture
│   ├── api_reference.md          # Full API docs
│   ├── schema.sql                # SQLite schema
│   └── troubleshooting.md        # Common issues
└── examples/
    ├── telegram_middleware.py    # Telegram integration
    ├── tui_hook.py               # TUI integration
    ├── dashboard_middleware.py   # Dashboard integration
    └── cron_job_example.py       # Cron job integration
```

---

## 🔧 Core Usage

### In Your Code (Session Start - ALWAYS FIRST)

```python
# This MUST be the first call in every session/cron job/delegated task
from boot_sequence import boot_sequence

memory = boot_sequence("telegram")  # or "tui", "dashboard", "api", "cron"

# Now you have FULL memory context:
print(memory["facts"])           # All learned facts
print(memory["preferences"])     # User preferences
print(memory["people"])          # Known people
print(memory["active_tasks"])    # Ongoing tasks
print(memory["recent_learnings"])# Recent learnings
print(memory["conversations"])   # Last 50 messages
```

### Logging During Conversation

```python
from jerry_memory import JerryMemory
from conversation_capture import get_capture

jm = JerryMemory()
capture = get_capture()

# User message
capture.log_user_message("Hello!", "greeting", "sess_123", "telegram")

# Fact learned
jm.log_fact("user", "favorite_color", "blue", confidence=0.9, source="user")

# Preference noted
jm.log_preference("communication", "language", "hindi_formal", strength=1.0)

# Task update
jm.log_task("task_001", "Build Instagram Analyzer", "in_progress", 0.5, {"repo": "..."})

# Tool calls (auto-captured by middleware)
capture.log_tool_call("web_search", {"query": "UCCE PG"}, "sess_123")
capture.log_tool_result("web_search", "UCCE is...", "sess_123", 1200)
```

### Searching Memory

```python
# Full-text search across ALL conversations
results = jm.search_conversations("UCCE PG", limit=10)
for r in results:
    print(f"[{r['platform']}] {r['content'][:100]}")

# Get all facts
facts = jm.get_facts("user")
# [{"category": "user", "key": "favorite_color", "value": "blue", ...}]

# Get preferences
prefs = jm.get_preferences("communication")
# {"language": "hindi_formal", ...}
```

---

## 🌐 Platform Integration Examples

### Telegram Bot
```python
# examples/telegram_middleware.py
from conversation_capture import get_capture

capture = get_capture()

@bot.message_handler(func=lambda m: True)
async def handle(message):
    session_id = f"tg_{message.chat.id}_{message.message_id}"
    capture.log_user_message(message.text, "telegram", session_id, "telegram")
    # ... your logic ...
    capture.log_assistant_message(response, "telegram", session_id, "telegram")
```

### TUI / CLI
```python
# examples/tui_hook.py
from conversation_capture import get_capture

capture = get_capture()

def on_user_input(text, topic, session_id):
    capture.log_user_message(text, topic, session_id, "tui")

def on_assistant_output(text, topic, session_id):
    capture.log_assistant_message(text, topic, session_id, "tui")
```

### Cron Jobs / Background Tasks
```python
# examples/cron_job_example.py
from boot_sequence import boot_sequence

# ALWAYS call first in cron jobs
memory = boot_sequence("cron")

# Now use memory["facts"], memory["preferences"], etc.
# Your cron logic here...
```

---

## 🗄️ Database Schema

```sql
-- 8 tables + FTS5 virtual table
conversations       -- All messages (user, assistant, tool, system)
conversations_fts   -- FTS5 full-text search index
facts               -- Learned facts (category, key, value, confidence)
preferences         -- User preferences (category, key, value, strength)
people              -- Known people (name, role, details, relationship)
tasks               -- Task tracking (task_id, title, status, progress)
learnings           -- Learnings (topic, content, source, importance)
sessions            -- Session metadata (session_id, platform, topic, tokens)
configurations      -- Config files (agent_md, soul_md, hermes_config, skills)
```

All tables have:
- `created_at`, `updated_at` timestamps with triggers
- WAL mode for concurrent access
- Proper indexes for fast queries

---

## 🛡️ Recovery Guarantees

| Scenario | Data Recovery |
|----------|---------------|
| Context reset (70% threshold) | 100% - auto-persist triggered |
| Gateway restart | 100% - shutdown hook + boot_sequence |
| New session | 100% - boot_sequence restores all |
| Crash mid-session | ≤30s loss (configurable interval) |
| 10 years later | 100% - SQLite file is portable |

---

## 🐛 Troubleshooting

| Problem | Fix |
|---------|-----|
| `jerry_memory.db` locked | Only one writer at a time; WAL mode handles readers |
| Capture daemon not receiving | Check port 8765 free; verify middleware installed |
| Context not restoring | Ensure `boot_sequence()` called FIRST |
| FTS5 search empty | Run `python -c "import jerry_memory as jm; jm.rebuild_fts()"` |
| DB too large | Set `CAPTURE_RETENTION_DAYS`; run `VACUUM` periodically |
| Windows service fails | Run PowerShell as Admin; check Event Viewer |

---

## 🧪 Testing

```bash
# Run full test suite
python scripts/test_persistence.py

# Expected output:
# ✅ Database created with 8 tables
# ✅ FTS5 index working
# ✅ Boot sequence restores memory
# ✅ Capture daemon responds
# ✅ Auto-persist triggers at 70%
# ✅ Search returns results
# ✅ Export/import works
```

---

## 📦 Publishing to GitHub

### For the Skill Author (You)

```bash
# 1. Create GitHub repo
gh repo create sudosonic/hermes-persistent-memory-setup --public --description "Lifelong persistent memory for Hermes Agent using SQLite"

# 2. Push skill
cd ~/.hermes/skills/github/hermes-persistent-memory-setup
git init
git add .
git commit -m "Initial release: Hermes Persistent Memory Setup skill"
git branch -M main
git remote add origin https://github.com/sudosonic/hermes-persistent-memory-setup.git
git push -u origin main

# 3. Create release
gh release create v1.0.0 --title "v1.0.0 - Initial Release" --notes "Complete persistent memory setup for Hermes Agent"
```

### For Users Installing from GitHub

```bash
# Via Hermes skill system (once published to skills hub)
hermes skills install hermes-persistent-memory-setup

# Or manual clone
git clone https://github.com/sudosonic/hermes-persistent-memory-setup.git \
  ~/.hermes/skills/hermes-persistent-memory-setup
```

---

## 🤝 Contributing

1. Fork the repository
2. Create feature branch: `git checkout -b feature/amazing-feature`
3. Add tests in `scripts/test_persistence.py`
4. Update documentation in `references/`
5. Commit: `git commit -m 'Add amazing feature'`
6. Push: `git push origin feature/amazing-feature`
7. Open Pull Request

---

## 📄 License

MIT License - see [LICENSE](LICENSE) for details.

Free for personal and commercial use.

---

## 🙏 Acknowledgments

- **Hermes Agent** by [Nous Research](https://github.com/NousResearch/hermes-agent)
- **Jerry** - The loyal AI assistant who inspired this
- **SQLite** - The reliable foundation

---

## 🔗 Links

- [Hermes Agent Documentation](https://hermes-agent.nousresearch.com/docs/)
- [Skills Hub](https://github.com/NousResearch/hermes-agent-skills)
- [Report Issues](https://github.com/sudosonic/hermes-persistent-memory-setup/issues)
- [Discussions](https://github.com/sudosonic/hermes-persistent-memory-setup/discussions)

---

> **Built with ❤️ for the Hermes Agent community** — Never lose context again.