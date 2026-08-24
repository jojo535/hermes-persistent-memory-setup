#!/usr/bin/env python3
"""
================================================================================
Test Suite - Verify Hermes Persistent Memory Setup installation
================================================================================

Run: python tests/test_installation.py
"""

import os
import sys
import tempfile
import shutil
from pathlib import Path

# Add scripts to path
sys.path.insert(0, str(Path(__file__).parent.parent / "scripts"))

def test_imports():
    """Test all modules can be imported."""
    print("Testing imports...")
    
    import jerry_memory
    print("  ✅ jerry_memory")
    
    import conversation_capture
    print("  ✅ conversation_capture")
    
    import boot_sequence
    print("  ✅ boot_sequence")
    
    return True

def test_jerry_memory_basic():
    """Test basic JerryMemory operations."""
    print("\nTesting JerryMemory basic operations...")
    
    # Use temp database
    with tempfile.TemporaryDirectory() as tmpdir:
        db_path = Path(tmpdir) / "test_memory.db"
        os.environ["PERSISTENT_MEMORY_DB"] = str(db_path)
        
        # Reimport to pick up new env
        import importlib
        import jerry_memory
        importlib.reload(jerry_memory)
        
        from jerry_memory import JerryMemory, get_memory, boot_sequence, log_fact, log_preference, search_conversations, persist_now
        
        # Create fresh instance
        jm = JerryMemory(db_path)
        
        # Boot
        context = boot_sequence("test")
        assert "session_id" in context
        print(f"  ✅ Boot: {context['session_id']}")
        
        # Log fact
        fact_id = log_fact("test", "key1", "value1", confidence=0.9)
        assert fact_id > 0
        print(f"  ✅ Log fact: id={fact_id}")
        
        # Get fact
        fact = jm.get_fact("test", "key1")
        assert fact is not None
        assert fact["value"] == "value1"
        assert fact["confidence"] == 0.9
        print(f"  ✅ Get fact: {fact['value']}")
        
        # Log preference
        pref_id = log_preference("test", "pref1", "value1", strength=0.8)
        assert pref_id > 0
        print(f"  ✅ Log preference: id={pref_id}")
        
        # Get preferences
        prefs = jm.get_preferences("test")
        assert "test" in prefs
        assert "pref1" in prefs["test"]
        assert prefs["test"]["pref1"]["value"] == "value1"
        print(f"  ✅ Get preferences")
        
        # Search (will be empty but shouldn't error)
        results = search_conversations("test", limit=5)
        print(f"  ✅ Search: {len(results)} results")
        
        # Persist
        assert persist_now()
        print(f"  ✅ Persist")
        
        # Export
        from jerry_memory import export_memory
        export_path = Path(tmpdir) / "backup.json.gz"
        assert export_memory(export_path)
        assert export_path.exists()
        print(f"  ✅ Export: {export_path}")
        
        # Stats
        stats = jm.get_database_stats()
        assert stats["tables"]["facts"] >= 1
        assert stats["tables"]["preferences"] >= 1
        print(f"  ✅ Stats: {stats['tables']}")
        
        # Close connections
        import jerry_memory as jm_module
        jm_module.close_connection()
    
    return True

def test_boot_sequence():
    """Test boot sequence."""
    print("\nTesting BootSequence...")
    
    with tempfile.TemporaryDirectory() as tmpdir:
        db_path = Path(tmpdir) / "test_memory.db"
        hermes_home = Path(tmpdir) / ".hermes"
        hermes_home.mkdir()
        
        os.environ["PERSISTENT_MEMORY_DB"] = str(db_path)
        os.environ["HERMES_HOME"] = str(hermes_home)
        
        # Create minimal agent.md and soul.md
        (hermes_home / "agent.md").write_text("""---
name: "TestAgent"
role: "Test Role"
address_user_as: "TestUser"
traits: ["helpful", "smart"]
---
""")
        
        (hermes_home / "soul.md").write_text("""---
identity: "I am a test agent"
mission: "Test things"
values: ["truth", "accuracy"]
hard_rules: ["never lie"]
---
""")
        
        import importlib
        import boot_sequence
        importlib.reload(boot_sequence)
        
        from boot_sequence import BootSequence, boot_session
        
        boot = BootSequence(platform="test", db_path=db_path, hermes_home=hermes_home)
        context = boot.boot("test")
        
        assert context.session_id.startswith("test_")
        assert context.agent_personality is not None
        assert context.agent_personality["name"] == "TestAgent"
        assert context.soul is not None
        assert context.soul["identity"] == "I am a test agent"
        
        print(f"  ✅ Boot with personality: {context.agent_personality['name']}")
        print(f"  ✅ Boot with soul: {context.soul['identity'][:30]}...")
        
        # Test context injection
        base_prompt = "You are a helpful assistant."
        full_prompt = boot.inject_context(base_prompt)
        assert "CORE IDENTITY" in full_prompt
        assert "AGENT PERSONALITY" in full_prompt
        assert "TestAgent" in full_prompt
        print(f"  ✅ Context injection works")
        
        # Shutdown
        assert boot.shutdown(summary="Test complete")
        print(f"  ✅ Shutdown")
        
        # Close connections
        import jerry_memory as jm_module
        jm_module.close_connection()
    
    return True

def test_conversation_capture():
    """Test conversation capture daemon."""
    print("\nTesting ConversationCapture...")
    
    with tempfile.TemporaryDirectory() as tmpdir:
        db_path = Path(tmpdir) / "test_memory.db"
        os.environ["PERSISTENT_MEMORY_DB"] = str(db_path)
        os.environ["CAPTURE_HTTP_PORT"] = "18765"  # Different port for testing
        os.environ["CAPTURE_DAEMON_ENABLED"] = "true"
        
        import importlib
        import jerry_memory
        importlib.reload(jerry_memory)
        
        # Initialize database first
        from jerry_memory import init_database
        init_database()
        
        import conversation_capture
        importlib.reload(conversation_capture)
        
        from conversation_capture import ConversationCapture, get_capture
        
        capture = ConversationCapture()
        
        # Start daemon
        assert capture.start_daemon()
        print(f"  ✅ Daemon started")
        
        # Log messages
        assert capture.log_user_message("Hello", "test", "sess_1", "telegram")
        assert capture.log_assistant_message("Hi there!", "test", "sess_1", "telegram")
        assert capture.log_tool_call("search", {"q": "test"}, "sess_1")
        assert capture.log_tool_result("search", "results...", "sess_1", 100)
        print(f"  ✅ Messages logged")
        
        # Wait for flush
        import time
        time.sleep(3)
        
        # Query
        results = capture.query(limit=10)
        assert len(results) >= 4
        print(f"  ✅ Query: {len(results)} messages")
        
        # Search
        search_results = capture.search("Hello", limit=5)
        assert len(search_results) >= 1
        print(f"  ✅ Search: {len(search_results)} results")
        
        # Stats
        stats = capture.get_stats()
        assert stats["total_messages"] >= 4
        assert stats["daemon_running"] == True
        print(f"  ✅ Stats: {stats['total_messages']} total messages")
        
        # Stop daemon
        assert capture.stop_daemon()
        print(f"  ✅ Daemon stopped")
        
        # Close connections
        import jerry_memory as jm_module
        jm_module.close_connection()
    
    return True

def test_integration():
    """Test full integration flow."""
    print("\nTesting full integration flow...")
    
    with tempfile.TemporaryDirectory() as tmpdir:
        db_path = Path(tmpdir) / "test_memory.db"
        hermes_home = Path(tmpdir) / ".hermes"
        hermes_home.mkdir()
        
        os.environ["PERSISTENT_MEMORY_DB"] = str(db_path)
        os.environ["HERMES_HOME"] = str(hermes_home)
        
        # Create config files
        (hermes_home / "agent.md").write_text("""---
name: "IntegrationAgent"
role: "Integration Test"
address_user_as: "Boss"
traits: ["proactive", "thorough"]
language:
  hindi_formal_address: true
style:
  emojis: "minimal"
---
""")
        
        (hermes_home / "soul.md").write_text("""---
identity: "Integration test agent"
mission: "Verify everything works"
values: ["completeness", "correctness"]
hard_rules: ["test everything"]
---
""")
        
        import importlib
        import jerry_memory
        import conversation_capture
        import boot_sequence
        importlib.reload(jerry_memory)
        importlib.reload(conversation_capture)
        importlib.reload(boot_sequence)
        
        # 1. Boot session
        from boot_sequence import boot_session
        context = boot_session("integration_test")
        print(f"  ✅ Session booted: {context.session_id}")
        
        # 2. Store data via memory
        from jerry_memory import log_fact, log_preference, log_conversation
        log_fact("integration", "test_key", "test_value")
        log_preference("integration", "test_pref", "enabled")
        log_conversation("user", "Test message", "integration", context.session_id, "test")
        
        # 3. Start capture daemon
        from conversation_capture import get_capture
        capture = get_capture()
        capture.start_daemon()
        
        # 4. Capture more messages
        capture.log_user_message("Another message", "integration", context.session_id, "test")
        capture.log_assistant_message("Response", "integration", context.session_id, "test")
        
        # 5. Wait and query
        import time
        time.sleep(2)
        
        results = capture.query(limit=20)
        print(f"  ✅ Captured {len(results)} total messages")
        
        # 6. Search
        search_results = capture.search("Test message", limit=5)
        print(f"  ✅ Search found {len(search_results)} results")
        
        # 7. Shutdown
        from boot_sequence import shutdown_session
        shutdown_session(summary="Integration test complete")
        capture.stop_daemon()
        
        print(f"  ✅ Full integration flow complete")
        
        # Close connections
        import jerry_memory as jm_module
        jm_module.close_connection()
    
    return True

def run_all_tests():
    """Run all tests."""
    print("=" * 60)
    print("HERMES PERSISTENT MEMORY SETUP - TEST SUITE")
    print("=" * 60)
    
    tests = [
        ("Imports", test_imports),
        ("JerryMemory Basic", test_jerry_memory_basic),
        ("Boot Sequence", test_boot_sequence),
        ("Conversation Capture", test_conversation_capture),
        ("Full Integration", test_integration),
    ]
    
    passed = 0
    failed = 0
    
    for name, test_func in tests:
        try:
            result = test_func()
            if result:
                print(f"\n✅ {name} PASSED")
                passed += 1
            else:
                print(f"\n❌ {name} FAILED")
                failed += 1
        except Exception as e:
            print(f"\n❌ {name} FAILED: {e}")
            import traceback
            traceback.print_exc()
            failed += 1
    
    print("\n" + "=" * 60)
    print(f"RESULTS: {passed} passed, {failed} failed")
    print("=" * 60)
    
    return failed == 0

if __name__ == "__main__":
    success = run_all_tests()
    sys.exit(0 if success else 1)