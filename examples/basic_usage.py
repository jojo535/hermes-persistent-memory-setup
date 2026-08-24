#!/usr/bin/env python3
"""
================================================================================
Example Usage Scripts - Complete examples for Hermes Persistent Memory Setup
================================================================================

Run these to test and verify your installation:
    python examples/basic_usage.py
    python examples/telegram_integration.py
    python examples/cron_job.py
    python examples/delegated_task.py
    python examples/memory_queries.py
"""

# =============================================================================
# EXAMPLE 1: BASIC USAGE
# =============================================================================

# basic_usage.py
"""
Basic usage of JerryMemory - the core persistence module.
Run: python examples/basic_usage.py
"""

import os
import sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from scripts.jerry_memory import JerryMemory, get_memory, boot_sequence, log_fact, log_preference, search_conversations, persist_now

def main():
    print("=" * 60)
    print("BASIC USAGE EXAMPLE")
    print("=" * 60)
    
    # 1. Initialize (or get singleton)
    jm = get_memory()
    
    # 2. Boot sequence - MUST call first in every session
    context = boot_session("cli")
    print(f"✅ Booted: {context['session_id']}")
    
    # 3. Store some facts
    log_fact("user", "name", "Ashwajit Bhalerao")
    log_fact("user", "role", "Cisco UCCE L2 Engineer")
    log_fact("project", "current", "Instagram Profile Analyzer")
    log_fact("learning", "prompt_engineering", "Chain-of-thought improves reasoning")
    
    # 4. Store preferences
    log_preference("communication", "hindi_formal", "true")
    log_preference("communication", "address_as", "Boss")
    log_preference("technical", "detail_level", "high")
    log_preference("style", "emojis", "minimal")
    
    # 5. Log conversations
    from scripts.jerry_memory import log_conversation
    log_conversation("user", "How do I set up persistent memory?", "memory_setup", context["session_id"], "cli")
    log_conversation("assistant", "Use JerryMemory with SQLite...", "memory_setup", context["session_id"], "cli")
    
    # 6. Search conversations
    results = search_conversations("persistent memory", limit=5)
    print(f"\n🔍 Search results: {len(results)} found")
    for r in results:
        print(f"  [{r['role']}] {r['content'][:80]}...")
    
    # 7. Get all facts
    facts = jm.get_facts()
    print(f"\n📚 Facts stored: {len(facts)}")
    for f in facts:
        print(f"  [{f['category']}] {f['key']}: {f['value']}")
    
    # 8. Get preferences
    prefs = jm.get_preferences()
    print(f"\n⚙️ Preferences:")
    for cat, cat_prefs in prefs.items():
        for key, val in cat_prefs.items():
            print(f"  [{cat}] {key}: {val['value']}")
    
    # 9. Persist
    persist_now()
    print("\n✅ Persisted to disk")
    
    # 10. Export backup
    from scripts.jerry_memory import export_memory
    export_memory("memory_backup.json.gz")
    print("✅ Backup exported")

if __name__ == "__main__":
    main()