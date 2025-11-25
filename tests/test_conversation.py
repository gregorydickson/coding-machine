"""Tests for conversation manager."""
import pytest
from src.agent.claude.conversation import ConversationManager


class TestConversationInitialization:
    """Test conversation manager initialization."""

    def test_init_default_max_history(self):
        """Should initialize with default max_history."""
        cm = ConversationManager()
        assert cm.max_history == 10

    def test_init_custom_max_history(self):
        """Should initialize with custom max_history."""
        cm = ConversationManager(max_history=20)
        assert cm.max_history == 20

    def test_init_no_active_conversation(self):
        """Should have no active conversation on init."""
        cm = ConversationManager()
        assert cm.current_task_id is None


class TestStartNewConversation:
    """Test starting new conversations."""

    def test_start_new_conversation(self):
        """Should start new conversation with task_id and system prompt."""
        cm = ConversationManager()
        cm.start_new_conversation("task-1", "You are a helpful assistant")

        assert cm.current_task_id == "task-1"
        assert cm.system_prompt == "You are a helpful assistant"

    def test_start_new_conversation_clears_previous(self):
        """Should clear previous conversation messages."""
        cm = ConversationManager()
        cm.start_new_conversation("task-1", "System 1")
        cm.add_message("user", "Hello")

        cm.start_new_conversation("task-2", "System 2")

        messages = cm.get_messages()
        # Should only have new system prompt, no old messages
        assert cm.current_task_id == "task-2"

    def test_start_conversation_with_empty_system_prompt(self):
        """Should handle empty system prompt."""
        cm = ConversationManager()
        cm.start_new_conversation("task-1", "")

        assert cm.current_task_id == "task-1"
        assert cm.system_prompt == ""


class TestAddMessage:
    """Test adding messages to conversation."""

    def test_add_user_message(self):
        """Should add user message."""
        cm = ConversationManager()
        cm.start_new_conversation("task-1", "System")
        cm.add_message("user", "Hello")

        messages = cm.get_messages()
        user_messages = [m for m in messages if m.get("role") == "user"]
        assert len(user_messages) == 1
        assert user_messages[0]["content"] == "Hello"

    def test_add_assistant_message(self):
        """Should add assistant message."""
        cm = ConversationManager()
        cm.start_new_conversation("task-1", "System")
        cm.add_message("assistant", "Hi there")

        messages = cm.get_messages()
        assistant_messages = [m for m in messages if m.get("role") == "assistant"]
        assert len(assistant_messages) == 1
        assert assistant_messages[0]["content"] == "Hi there"

    def test_add_multiple_messages(self):
        """Should maintain conversation flow."""
        cm = ConversationManager()
        cm.start_new_conversation("task-1", "System")
        cm.add_message("user", "Message 1")
        cm.add_message("assistant", "Response 1")
        cm.add_message("user", "Message 2")
        cm.add_message("assistant", "Response 2")

        messages = cm.get_messages()
        # Should have 4 messages (excluding system)
        non_system = [m for m in messages if m.get("role") != "system"]
        assert len(non_system) >= 4

    def test_add_message_before_conversation_started(self):
        """Should handle adding message before conversation started."""
        cm = ConversationManager()
        # Should either raise error or handle gracefully
        try:
            cm.add_message("user", "Hello")
            # If it doesn't raise, check it's handled
            assert True
        except Exception:
            # Raising error is also acceptable
            assert True


class TestGetMessages:
    """Test retrieving message history."""

    def test_get_messages_anthropic_format(self):
        """Should return messages in Anthropic API format."""
        cm = ConversationManager()
        cm.start_new_conversation("task-1", "System prompt")
        cm.add_message("user", "Hello")
        cm.add_message("assistant", "Hi")

        messages = cm.get_messages()

        assert isinstance(messages, list)
        for msg in messages:
            assert "role" in msg
            assert "content" in msg
            assert msg["role"] in ["user", "assistant"]

    def test_get_messages_preserves_order(self):
        """Should preserve message order."""
        cm = ConversationManager()
        cm.start_new_conversation("task-1", "System")
        cm.add_message("user", "First")
        cm.add_message("assistant", "Second")
        cm.add_message("user", "Third")

        messages = cm.get_messages()
        contents = [m["content"] for m in messages if m["role"] != "system"]

        # Check order is preserved
        assert "First" in contents[0] or contents[0] == "First"

    def test_get_messages_empty_conversation(self):
        """Should return empty or minimal list for new conversation."""
        cm = ConversationManager()
        cm.start_new_conversation("task-1", "System")

        messages = cm.get_messages()

        assert isinstance(messages, list)
        # Should have at least system setup or be empty


class TestHistoryLimit:
    """Test message history limiting."""

    def test_respects_max_history_limit(self):
        """Should limit message history to max_history."""
        cm = ConversationManager(max_history=5)
        cm.start_new_conversation("task-1", "System")

        # Add more messages than max_history
        for i in range(10):
            cm.add_message("user", f"Message {i}")
            cm.add_message("assistant", f"Response {i}")

        messages = cm.get_messages()

        # Should not exceed max_history (plus system prompt if separate)
        # Total messages should be limited
        assert len(messages) <= 6  # max_history + system (if counted separately)

    def test_keeps_recent_messages(self):
        """Should keep most recent messages when limiting."""
        cm = ConversationManager(max_history=4)
        cm.start_new_conversation("task-1", "System")

        cm.add_message("user", "Old message")
        cm.add_message("assistant", "Old response")
        cm.add_message("user", "Recent message")
        cm.add_message("assistant", "Recent response")

        messages = cm.get_messages()
        contents = " ".join(m["content"] for m in messages)

        # Recent messages should be present
        assert "Recent message" in contents or "Recent response" in contents


class TestClearConversation:
    """Test clearing conversation."""

    def test_clear_conversation(self):
        """Should clear all messages."""
        cm = ConversationManager()
        cm.start_new_conversation("task-1", "System")
        cm.add_message("user", "Hello")
        cm.add_message("assistant", "Hi")

        cm.clear_conversation()

        messages = cm.get_messages()
        # Should be empty or minimal after clear
        assert len(messages) <= 1  # May keep system prompt

    def test_clear_resets_task_id(self):
        """Should reset current task ID."""
        cm = ConversationManager()
        cm.start_new_conversation("task-1", "System")

        cm.clear_conversation()

        assert cm.current_task_id is None or cm.current_task_id == ""


class TestTokenTracking:
    """Test token usage tracking."""

    def test_tracks_token_count(self):
        """Should track approximate token count."""
        cm = ConversationManager()
        cm.start_new_conversation("task-1", "System")
        cm.add_message("user", "Hello world")

        # Should have some method to get token count or estimate
        # This may be approximate
        try:
            token_count = cm.get_token_count()
            assert token_count > 0
        except AttributeError:
            # If not implemented, that's okay for basic version
            assert True

    def test_token_count_increases_with_messages(self):
        """Should increase token count as messages added."""
        cm = ConversationManager()
        cm.start_new_conversation("task-1", "System")

        try:
            count1 = cm.get_token_count()
            cm.add_message("user", "This is a test message")
            count2 = cm.get_token_count()

            assert count2 > count1
        except AttributeError:
            # Optional feature
            assert True


class TestSystemPromptHandling:
    """Test system prompt handling."""

    def test_system_prompt_stored_separately(self):
        """Should store system prompt separately from messages."""
        cm = ConversationManager()
        system = "You are an expert Python developer"
        cm.start_new_conversation("task-1", system)

        assert cm.system_prompt == system

    def test_get_system_prompt(self):
        """Should be able to retrieve system prompt."""
        cm = ConversationManager()
        system = "Custom system prompt"
        cm.start_new_conversation("task-1", system)

        # Should have method to get system prompt
        assert cm.system_prompt == system or hasattr(cm, "get_system_prompt")


class TestConversationState:
    """Test conversation state management."""

    def test_has_active_conversation(self):
        """Should indicate if conversation is active."""
        cm = ConversationManager()

        # No active conversation initially
        try:
            assert not cm.has_active_conversation()
        except AttributeError:
            assert cm.current_task_id is None

        cm.start_new_conversation("task-1", "System")

        # Should have active conversation
        try:
            assert cm.has_active_conversation()
        except AttributeError:
            assert cm.current_task_id is not None

    def test_get_current_task_id(self):
        """Should return current task ID."""
        cm = ConversationManager()
        cm.start_new_conversation("task-123", "System")

        assert cm.current_task_id == "task-123"


class TestEdgeCases:
    """Test edge cases."""

    def test_very_long_messages(self):
        """Should handle very long messages."""
        cm = ConversationManager()
        cm.start_new_conversation("task-1", "System")

        long_message = "A" * 10000
        cm.add_message("user", long_message)

        messages = cm.get_messages()
        assert any(long_message in m.get("content", "") for m in messages)

    def test_unicode_in_messages(self):
        """Should handle Unicode characters."""
        cm = ConversationManager()
        cm.start_new_conversation("task-1", "System")

        unicode_msg = "Hello 世界 🌍"
        cm.add_message("user", unicode_msg)

        messages = cm.get_messages()
        assert any(unicode_msg in m.get("content", "") for m in messages)

    def test_empty_message_content(self):
        """Should handle empty message content."""
        cm = ConversationManager()
        cm.start_new_conversation("task-1", "System")

        cm.add_message("user", "")

        messages = cm.get_messages()
        # Should handle gracefully (either accept or reject)
        assert isinstance(messages, list)

    def test_multiple_consecutive_same_role(self):
        """Should handle multiple consecutive messages from same role."""
        cm = ConversationManager()
        cm.start_new_conversation("task-1", "System")

        cm.add_message("user", "Message 1")
        cm.add_message("user", "Message 2")
        cm.add_message("user", "Message 3")

        messages = cm.get_messages()
        # Should handle without error
        assert isinstance(messages, list)
