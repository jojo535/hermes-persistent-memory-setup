#!/usr/bin/env python3
"""
================================================================================
Memory Queries Example - Advanced querying and analytics
================================================================================

Run: python examples/memory_queries.py

Shows advanced query patterns for extracting insights from persistent memory.
"""

import os
import sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from scripts.jerry_memory import get_memory, JerryMemory

def main():
    jm = get_memory()
    
    # Boot to restore memory
    from scripts.boot_sequence import boot_session
    context = boot_session("cli")
    print(f"🔍 Memory Queries Demo - Session: {context['session_id']}")
    
    # =========================================================================
    # 1. BASIC QUERIES
    # =========================================================================
    print("\n" + "="*60)
    print("1. BASIC QUERIES")
    print("="*60)
    
    # All facts by category
    print("\n📚 Facts by Category:")
    for cat in ["user", "project", "learning", "technical", "cron", "research"]:
        facts = jm.get_facts(cat)
        if facts:
            print(f"  {cat}: {len(facts)} facts")
            for f in facts[:3]:
                print(f"    • {f['key']}: {f['value'][:60]}...")
    
    # All preferences
    print("\n⚙️ All Preferences:")
    prefs = jm.get_preferences()
    for cat, cat_prefs in prefs.items():
        print(f"  {cat}:")
        for key, val in cat_prefs.items():
            print(f"    {key} = {val['value']} (strength: {val['strength']})")
    
    # Active tasks
    print("\n📋 Active Tasks:")
    tasks = jm.get_active_tasks()
    for t in tasks:
        print(f"  [{t['status']}] {t['title']} ({t.get('progress', 0)*100:.0f}%)")
    
    # People
    print("\n👥 Known People:")
    people = jm.get_all_people()
    for p in people:
        role = p.get('role', 'N/A')
        rel = p.get('relationship', 'contact')
        print(f"  {p['name']} - {role} ({rel})")
    
    # =========================================================================
    # 2. CONVERSATION SEARCH
    # =========================================================================
    print("\n" + "="*60)
    print("2. CONVERSATION SEARCH (FTS5)")
    print("="*60)
    
    queries = [
        "persistent memory",
        "UCCE",
        "Instagram",
        "RTX 5070",
        "chain of thought",
        "SQLite",
    ]
    
    for query in queries:
        results = jm.search_conversations(query, limit=3)
        if results:
            print(f"\n🔍 '{query}' - {len(results)} results:")
            for r in results:
                platform = r.get('platform', '?')
                role = r.get('role', '?')
                content = r.get('content', '')[:80]
                print(f"  [{platform}/{role}] {content}...")
    
    # =========================================================================
    # 3. ADVANCED FILTERING
    # =========================================================================
    print("\n" + "="*60)
    print("3. ADVANCED FILTERING")
    print("="*60)
    
    # Search by platform
    telegram_msgs = jm.search_conversations("memory", platform="telegram", limit=5)
    print(f"\n📱 Telegram messages about 'memory': {len(telegram_msgs)}")
    
    # Search by role
    assistant_msgs = jm.search_conversations("SQLite", role="assistant", limit=5)
    print(f"🤖 Assistant messages about 'SQLite': {len(assistant_msgs)}")
    
    # Search by topic
    tech_msgs = jm.search_conversations("GPU", topic="technical", limit=5)
    print(f"🔧 Technical topic messages about 'GPU': {len(tech_msgs)}")
    
    # =========================================================================
    # 4. RECENT CONVERSATIONS
    # =========================================================================
    print("\n" + "="*60)
    print("4. RECENT CONVERSATIONS")
    print("="*60)
    
    recent = jm.get_recent_conversations(limit=10)
    print(f"\n🕐 Last 10 messages:")
    for msg in recent:
        platform = msg.get('platform', '?')
        role = msg.get('role', '?')
        topic = msg.get('topic', 'general')
        content = msg.get('content', '')[:80]
        ts = msg.get('timestamp', '')[:19]
        print(f"  {ts} [{platform}/{role}/{topic}] {content}...")
    
    # =========================================================================
    # 5. LEARNINGS & INSIGHTS
    # =========================================================================
    print("\n" + "="*60)
    print("5. LEARNINGS & INSIGHTS")
    print("="*60)
    
    learnings = jm.get_learnings(limit=10)
    print(f"\n🧠 Recent Learnings:")
    for l in learnings:
        topic = l.get('topic', 'unknown')
        content = l.get('content', '')[:100]
        importance = l.get('importance', 0)
        source = l.get('source', 'unknown')
        print(f"  [{topic}] (imp: {importance}, src: {source}) {content}...")
    
    # By topic
    research_learnings = jm.get_learnings(topic="research", limit=5)
    print(f"\n🔬 Research learnings: {len(research_learnings)}")
    
    # =========================================================================
    # 6. DATABASE STATS
    # =========================================================================
    print("\n" + "="*60)
    print("6. DATABASE STATISTICS")
    print("="*60)
    
    stats = jm.get_database_stats()
    print(f"\n💾 Database: {stats['database_path']}")
    print(f"   Size: {stats['database_size_bytes'] / 1024 / 1024:.2f} MB")
    print(f"   Journal Mode: {stats['journal_mode']}")
    print(f"   Pages: {stats['page_count']} x {stats['page_size']} bytes")
    print(f"\n📊 Table Counts:")
    for table, count in stats['tables'].items():
        print(f"   {table}: {count}")
    
    # =========================================================================
    # 7. EXPORT / BACKUP
    # =========================================================================
    print("\n" + "="*60)
    print("7. EXPORT / BACKUP")
    print("="*60)
    
    # Export compressed
    from scripts.jerry_memory import export_memory
    export_path = "memory_analytics_backup.json.gz"
    if export_memory(export_path):
        size = os.path.getsize(export_path)
        print(f"✅ Exported to {export_path} ({size / 1024:.1f} KB)")
    
    # =========================================================================
    # 8. CUSTOM ANALYTICS
    # =========================================================================
    print("\n" + "="*60)
    print("8. CUSTOM ANALYTICS")
    print("="*60)
    
    # Conversation volume by platform
    import sqlite3
    with sqlite3.connect(jm.db_path) as conn:
        conn.row_factory = sqlite3.Row
        
        # Messages per platform
        cursor = conn.execute("""
            SELECT platform, COUNT(*) as count, 
                   COUNT(DISTINCT session_id) as sessions
            FROM conversations 
            GROUP BY platform 
            ORDER BY count DESC
        """)
        print("\n📊 Conversations by Platform:")
        for row in cursor.fetchall():
            print(f"   {row['platform']}: {row['count']} msgs, {row['sessions']} sessions")
        
        # Messages per day (last 30 days)
        cursor = conn.execute("""
            SELECT DATE(timestamp) as date, COUNT(*) as count
            FROM conversations
            WHERE timestamp > datetime('now', '-30 days')
            GROUP BY DATE(timestamp)
            ORDER BY date DESC
        """)
        print("\n📅 Messages per Day (Last 30 Days):")
        for row in cursor.fetchall():
            print(f"   {row['date']}: {row['count']}")
        
        # Top topics
        cursor = conn.execute("""
            SELECT topic, COUNT(*) as count
            FROM conversations
            WHERE topic != 'general'
            GROUP BY topic
            ORDER BY count DESC
            LIMIT 10
        """)
        print("\n🏷️ Top Topics:")
        for row in cursor.fetchall():
            print(f"   {row['topic']}: {row['count']}")
        
        # Fact confidence distribution
        cursor = conn.execute("""
            SELECT 
                CASE 
                    WHEN confidence >= 0.9 THEN 'High (0.9+)'
                    WHEN confidence >= 0.7 THEN 'Medium (0.7-0.9)'
                    WHEN confidence >= 0.5 THEN 'Low (0.5-0.7)'
                    ELSE 'Very Low (<0.5)'
                END as conf_level,
                COUNT(*) as count
            FROM facts
            GROUP BY conf_level
        """)
        print("\n🎯 Fact Confidence Distribution:")
        for row in cursor.fetchall():
            print(f"   {row['conf_level']}: {row['count']}")
    
    print("\n" + "="*60)
    print("✅ QUERIES COMPLETE")
    print("="*60)


if __name__ == "__main__":
    main()