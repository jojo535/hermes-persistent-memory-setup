#!/usr/bin/env python3
"""
================================================================================
Cron Job Example - Persistent memory for automated cron jobs
================================================================================

Run: python examples/cron_job.py

Shows how to use persistent memory in Hermes cron jobs with full
memory restoration and automatic checkpoint on completion.
"""

import os
import sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from scripts.jerry_memory import get_memory
from scripts.boot_sequence import boot_cron, shutdown_session, inject_memory_context

class CronJobWithMemory:
    """Cron job with full persistent memory access."""
    
    def __init__(self, job_name: str):
        self.job_name = job_name
        self.memory = get_memory()
        self.context = None
    
    def run(self):
        """Main cron job entry point - MUST call this first."""
        # Boot with cron-specific platform
        self.context = boot_cron(self.job_name)
        print(f"⏰ Cron job started: {self.context['session_id']}")
        print(f"   Restored facts: {len(self.context['facts'])}")
        print(f"   Active tasks: {len(self.context['active_tasks'])}")
        
        # Build prompt with memory context
        base_prompt = self._get_base_prompt()
        self.system_prompt = inject_memory_context(base_prompt)
        
        # Run actual job logic
        result = self._execute_job()
        
        # Shutdown with summary
        shutdown_session(
            summary=f"Cron job '{self.job_name}' completed: {result}",
            token_count=1000  # approximate
        )
        
        return result
    
    def _get_base_prompt(self) -> str:
        return f"""You are Jerry running cron job: {self.job_name}.
        You have full memory access. Use it to make intelligent decisions.
        Report progress and learnings back to memory."""
    
    def _execute_job(self) -> str:
        """Your actual cron job logic here."""
        # Example: Check for new emails, process them, store learnings
        from scripts.jerry_memory import log_fact, log_learning, log_task
        
        # Simulate work
        log_task(f"cron_{self.job_name}", f"Daily {self.job_name} check", "in_progress", 0.5)
        
        # Learn something
        log_learning(
            topic="cron_operations",
            content=f"Job {self.job_name} runs daily at 9 AM. Check GPU utilization.",
            source="cron_execution",
            importance=0.8
        )
        
        # Store fact
        log_fact("cron", f"last_run_{self.job_name}", "success", confidence=1.0, source="auto")
        
        log_task(f"cron_{self.job_name}", f"Daily {self.job_name} check", "completed", 1.0)
        
        return f"Processed {self.job_name} successfully"


# Example: Daily briefing cron job
class DailyBriefingCron(CronJobWithMemory):
    """Daily briefing cron job that generates a summary for the user."""
    
    def _execute_job(self) -> str:
        from scripts.jerry_memory import log_learning, get_memory
        
        mem = get_memory()
        
        # Get recent conversations
        recent = mem.get_recent_conversations(limit=20)
        
        # Get active tasks
        tasks = mem.get_active_tasks()
        
        # Get new learnings
        learnings = mem.get_learnings(limit=10)
        
        # Generate briefing
        briefing = f"""🌅 DAILY BRIEFING - {self.context['boot_time'][:10]}
        
📊 Active Tasks: {len(tasks)}
💬 Recent Conversations: {len(recent)}
🧠 New Learnings: {len(learnings)}

"""
        for task in tasks[:5]:
            briefing += f"  • [{task['status']}] {task['title']}\n"
        
        for learning in learnings[:3]:
            briefing += f"  💡 {learning['topic']}: {learning['content'][:100]}...\n"
        
        # Store briefing as learning
        log_learning(
            topic="daily_briefings",
            content=briefing,
            source="cron_daily_briefing",
            importance=0.9
        )
        
        print(briefing)
        return briefing


# Example usage
def main():
    # Run a simple cron job
    job = CronJobWithMemory("system_health_check")
    job.run()
    
    print("\n" + "="*50)
    print("Running Daily Briefing...")
    print("="*50)
    
    # Run daily briefing
    briefing_job = DailyBriefingCron("daily_briefing")
    briefing_job.run()


if __name__ == "__main__":
    main()