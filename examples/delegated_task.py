#!/usr/bin/env python3
"""
================================================================================
Delegated Task Example - Persistent memory for agent-delegated tasks
================================================================================

Run: python examples/delegated_task.py

Shows how to use persistent memory in Hermes delegated tasks (subagents)
with full memory restoration and context inheritance.
"""

import os
import sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from scripts.jerry_memory import get_memory
from scripts.boot_sequence import boot_delegated, shutdown_session, inject_memory_context

class DelegatedTaskWithMemory:
    """Delegated task with full persistent memory access."""
    
    def __init__(self, task_name: str, parent_session_id: str = ""):
        self.task_name = task_name
        self.parent_session_id = parent_session_id
        self.memory = get_memory()
        self.context = None
    
    def run(self, goal: str, context_data: dict = None):
        """Main delegated task entry point."""
        # Boot with delegated-specific platform
        self.context = boot_delegated(self.task_name)
        print(f"🔀 Delegated task started: {self.context['session_id']}")
        print(f"   Parent session: {self.parent_session_id or 'unknown'}")
        print(f"   Restored facts: {len(self.context['facts'])}")
        
        # Build prompt with memory context + task-specific context
        base_prompt = self._get_base_prompt(goal, context_data)
        self.system_prompt = inject_memory_context(base_prompt)
        
        # Execute task
        result = self._execute_task(goal)
        
        # Store task learnings
        self._store_learnings(result)
        
        # Shutdown with summary
        shutdown_session(
            summary=f"Delegated task '{self.task_name}' completed: {result}",
            token_count=2000
        )
        
        return result
    
    def _get_base_prompt(self, goal: str, context_data: dict = None) -> str:
        ctx_str = json.dumps(context_data, indent=2) if context_data else "{}"
        return f"""You are Jerry executing delegated task: {self.task_name}
        
GOAL: {goal}

PARENT CONTEXT: {ctx_str}

You have full memory access from parent sessions. Use it to:
1. Understand user preferences and history
2. Access relevant facts and learnings
3. Continue interrupted work
4. Store new learnings for future tasks

Report progress and results back to memory."""
    
    def _execute_task(self, goal: str) -> str:
        """Your actual delegated task logic."""
        from scripts.jerry_memory import log_fact, log_learning, log_task, search_conversations
        
        # Search for relevant past conversations
        relevant = search_conversations(goal, limit=10)
        print(f"   Found {len(relevant)} relevant past conversations")
        
        # Log task
        log_task(f"delegated_{self.task_name}", goal, "in_progress", 0.3)
        
        # Simulate work
        result = f"Completed {self.task_name}: analyzed {len(relevant)} relevant conversations, generated response"
        
        # Store learnings
        log_learning(
            topic=f"delegated_{self.task_name}",
            content=result,
            source="delegated_execution",
            importance=0.8
        )
        
        log_task(f"delegated_{self.task_name}", goal, "completed", 1.0)
        
        return result
    
    def _store_learnings(self, result: str):
        """Store task-specific learnings."""
        from scripts.jerry_memory import log_fact
        log_fact("delegated_tasks", f"last_result_{self.task_name}", result, confidence=1.0, source="auto")


import json

# Example: Research task delegated from main agent
class ResearchDelegatedTask(DelegatedTaskWithMemory):
    """Research task that searches memory and web."""
    
    def _execute_task(self, goal: str) -> str:
        from scripts.jerry_memory import search_conversations, log_learning, log_fact
        
        # Search memory for related info
        memory_results = search_conversations(goal, limit=15)
        
        # Get relevant facts
        facts = self.memory.get_facts()
        
        # Generate research summary
        summary = f"""Research on: {goal}

Memory findings: {len(memory_results)} conversations, {len(facts)} facts

Key insights:
"""
        for r in memory_results[:5]:
            summary += f"  • [{r['platform']}] {r['content'][:150]}...\n"
        
        # Store as learning
        log_learning(
            topic="research",
            content=summary,
            source="delegated_research",
            importance=0.9
        )
        
        log_fact("research", f"last_topic_{self.task_name}", goal, confidence=1.0, source="delegated")
        
        return summary


# Example usage
def main():
    print("=" * 60)
    print("DELEGATED TASK EXAMPLES")
    print("=" * 60)
    
    # Example 1: Simple delegated task
    print("\n📋 Example 1: Code Review Task")
    task1 = DelegatedTaskWithMemory("code_review", "telegram_20240115_123456_abc123")
    task1.run(
        goal="Review PR #42 for memory leaks in conversation capture daemon",
        context_data={"pr_number": 42, "repo": "hermes-persistent-memory-setup"}
    )
    
    # Example 2: Research task
    print("\n🔍 Example 2: Research Task")
    task2 = ResearchDelegatedTask("tech_research", "telegram_20240115_123456_abc123")
    task2.run(
        goal="Find best practices for SQLite WAL mode performance tuning",
        context_data={"topic": "sqlite_optimization", "priority": "high"}
    )


if __name__ == "__main__":
    main()