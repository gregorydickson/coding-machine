"""Conversation manager for Claude API interactions.

This module manages conversation state, message history, and token tracking
for multi-turn conversations with Claude. Each task gets its own conversation
context.
"""
from typing import Optional


class ConversationManager:
    """Manages conversation history and context for Claude API calls.

    Attributes:
        max_history: Maximum number of message pairs to keep in history
        current_task_id: ID of currently active task
        system_prompt: System prompt for current conversation
        messages: List of conversation messages
    """

    def __init__(self, max_history: int = 10):
        """Initialize conversation manager.

        Args:
            max_history: Maximum number of messages to keep (default: 10)
        """
        self.max_history = max_history
        self.current_task_id: Optional[str] = None
        self.system_prompt: str = ""
        self.messages: list[dict[str, str]] = []

    def start_new_conversation(self, task_id: str, system_prompt: str) -> None:
        """Start a new conversation for a task.

        Args:
            task_id: Unique identifier for the task
            system_prompt: System prompt to set conversation context

        This clears any existing conversation and initializes a new one.
        """
        self.current_task_id = task_id
        self.system_prompt = system_prompt
        self.messages = []

    def add_message(self, role: str, content: str) -> None:
        """Add a message to the conversation.

        Args:
            role: Message role ("user" or "assistant")
            content: Message content

        Messages are appended to history. If history exceeds max_history,
        older messages are removed (keeping most recent).
        """
        if self.current_task_id is None:
            # Initialize a default conversation if none exists
            self.start_new_conversation("default", "")

        message = {"role": role, "content": content}
        self.messages.append(message)

        # Trim history if needed (keep most recent messages)
        if len(self.messages) > self.max_history:
            # Keep the most recent max_history messages
            self.messages = self.messages[-self.max_history :]

    def get_messages(self) -> list[dict[str, str]]:
        """Get conversation messages in Anthropic API format.

        Returns:
            List of message dictionaries with "role" and "content" keys

        Format: [{"role": "user", "content": "..."}, {"role": "assistant", "content": "..."}, ...]

        Note: System prompt is NOT included in messages list. It should be
        passed separately to the API call.
        """
        return self.messages.copy()

    def clear_conversation(self) -> None:
        """Clear conversation history and reset state.

        This removes all messages and resets the task ID.
        """
        self.messages = []
        self.current_task_id = None
        self.system_prompt = ""

    def get_token_count(self) -> int:
        """Estimate token count for current conversation.

        Returns:
            Approximate token count for all messages

        This is a rough estimate based on character count.
        Actual token count may vary. Rule of thumb: ~4 chars per token.
        """
        total_chars = len(self.system_prompt)
        for message in self.messages:
            total_chars += len(message.get("content", ""))

        # Rough estimate: 4 characters per token
        return total_chars // 4

    def has_active_conversation(self) -> bool:
        """Check if there's an active conversation.

        Returns:
            True if conversation is active, False otherwise
        """
        return self.current_task_id is not None

    def get_current_task_id(self) -> Optional[str]:
        """Get current task ID.

        Returns:
            Current task ID or None if no active conversation
        """
        return self.current_task_id

    def get_system_prompt(self) -> str:
        """Get current system prompt.

        Returns:
            Current system prompt
        """
        return self.system_prompt

    def get_message_count(self) -> int:
        """Get number of messages in conversation.

        Returns:
            Number of messages (excluding system prompt)
        """
        return len(self.messages)
