# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Added
- Initial release preparation

## [1.0.0] - 2025-01-15

### Added
- **jerry_memory.py**: Core SQLite persistence module with 8 tables
  - conversations, facts, preferences, people, tasks, learnings, sessions, configurations
  - FTS5 full-text search on conversations
  - WAL mode for concurrent access
  - Triggers for auto-timestamps and FTS5 sync
  - Import/export with compression support
  - CLI interface for common operations

- **conversation_capture.py**: 24/7 conversation capture daemon
  - HTTP endpoint (port 8765) for platform integration
  - Unix socket / Windows named pipe for high-performance local capture
  - In-memory buffering with batch flush
  - Bidirectional capture: user, assistant, tool calls, tool results
  - Windows service installation support
  - Health check and stats endpoints

- **boot_sequence.py**: Session initialization with full memory restoration
  - Restores all memory: facts, preferences, people, tasks, learnings, conversations
  - Loads agent personality from agent.md (YAML frontmatter)
  - Loads core identity from soul.md (YAML frontmatter)
  - Injects memory context into system prompt
  - Platform-specific boot functions (telegram, tui, dashboard, api, cron, delegated)
  - Graceful shutdown with checkpoint
  - Emergency persist for signals

- **Installation Scripts**
  - install.sh: Linux/macOS/WSL installer with systemd service
  - install.ps1: Windows installer with scheduled task / service

- **Configuration Templates**
  - .env.example: Environment variables
  - config_additions.yaml: Hermes config.yaml additions
  - agent.md.example: Agent personality template
  - soul.md.example: Core identity template

- **Examples**
  - basic_usage.py: Core module usage
  - telegram_integration.py: Telegram bot with memory
  - cron_job.py: Cron job with memory (includes DailyBriefingCron)
  - delegated_task.py: Delegated task with memory (includes ResearchDelegatedTask)
  - memory_queries.py: Advanced querying and analytics

- **Tests**
  - test_installation.py: Complete test suite covering all modules

- **Documentation**
  - SKILL.md: Hermes skill definition
  - README.md: Complete user guide
  - GITHUB_PUBLISHING_GUIDE.md: Publishing instructions
  - CHANGELOG.md: This file

### Features
- Zero external dependencies for core modules (stdlib only)
- Cross-platform: Linux, macOS, Windows
- Works with all Hermes platforms: Telegram, TUI, Dashboard, API, Cron, Delegated tasks
- FTS5 search with BM25 ranking
- Automatic schema migrations
- Thread-safe database access
- Memory threshold monitoring (70% auto-persist)

### Security
- Local-only persistence (no external calls)
- SQLite database with WAL mode
- Optional encryption via SQLCipher (future)

[1.0.0]: https://github.com/sudosonic/hermes-persistent-memory-setup/releases/tag/v1.0.0