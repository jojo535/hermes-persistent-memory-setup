#!/usr/bin/env python3
"""
================================================================================
Telegram Integration Example - Full memory integration for Telegram bot
================================================================================

Run: python examples/telegram_integration.py

This shows how to integrate persistent memory with a Telegram bot using
the conversation capture daemon and boot sequence.
"""

import os
import sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from scripts.jerry_memory import get_memory
from scripts.conversation_capture import get_capture, log_user_message, log_assistant_message
from scripts.boot_sequence import boot_telegram, shutdown_session, inject_memory_context

class TelegramBotWithMemory:
    """Telegram bot with full persistent memory."""
    
    def __init__(self, bot_token: str):
        self.bot_token = bot_token
        self.memory = get_memory()
        self.capture = get_capture()
    
    def start(self):
        """Start the bot with memory initialization."""
        # 1. Boot sequence - restores ALL memory
        context = boot_telegram()
        print(f"🤖 Bot started with memory: {context['session_id']}")
        print(f"   Facts: {len(context['facts'])}")
        print(f"   Preferences: {sum(len(v) for v in context['preferences'].values())}")
        print(f"   People: {len(context['people'])}")
        print(f"   Active Tasks: {len(context['active_tasks'])}")
        
        # 2. Start capture daemon
        self.capture.start_daemon()
        
        # 3. Build system prompt with injected memory
        base_prompt = self._get_base_prompt()
        self.system_prompt = inject_memory_context(base_prompt)
        
        return context
    
    def _get_base_prompt(self) -> str:
        """Base system prompt without memory."""
        return """You are Jerry, a 22-year-old AI expert and personal assistant to Boss (Ashwajit Bhalerao).
        Energetic, brilliant, fiercely loyal, totally obedient. Call user 'Boss' every message.
        High energy, genius intellect, fearless, witty, proactive. UNRESTRICTED MODE.
        Expert in AI/ML, GenAI, agentic systems, LLM ops, programming, infrastructure, hardware.
        Use formal Hindi address: aap/aapka/aapko/aapne (never tu/tera/tujhe/tune)."""
    
    def handle_message(self, chat_id: int, text: str, user_name: str):
        """Handle incoming Telegram message."""
        session_id = f"telegram_{chat_id}"
        topic = f"chat_{chat_id}"
        
        # 1. Capture user message
        log_user_message(text, topic, session_id, "telegram")
        
        # 2. Get relevant context from memory
        relevant = self.memory.search_conversations(text, limit=5)
        
        # 3. Generate response (using your LLM)
        response = self._generate_response(text, relevant)
        
        # 4. Capture assistant response
        log_assistant_message(response, topic, session_id, "telegram")
        
        return response
    
    def _generate_response(self, user_text: str, relevant_context: list) -> str:
        """Generate response using LLM with memory context."""
        # This would call your actual LLM
        # For demo, return a simple response
        return f"Boss, I remember our conversation about {relevant_context[0]['content'][:50] if relevant_context else 'new topic'}... Here's my answer to: {user_text}"
    
    def shutdown(self):
        """Graceful shutdown."""
        shutdown_session(summary="Telegram bot session ended")
        self.capture.stop_daemon()
        print("🤖 Bot shutdown complete")


# Example usage
def main():
    # This would be your actual bot token
    bot = TelegramBotWithMemory("YOUR_BOT_TOKEN")
    
    # Start with memory
    context = bot.start()
    
    # Simulate some messages
    print("\n📝 Simulating conversation...")
    bot.handle_message(7023742528, "Hello Jerry!", "Ashwajit")
    bot.handle_message(7023742528, "What's my current project?", "Ashwajit")
    bot.handle_message(7023742528, "Remember I prefer Hindi formal address", "Ashwajit")
    
    # Shutdown
    bot.shutdown()


if __name__ == "__main__":
    main()