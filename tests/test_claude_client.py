"""Tests for Claude API client."""
import pytest
from unittest.mock import Mock, MagicMock, patch

from src.agent.claude.client import ClaudeClient, BudgetExceededError


class TestClaudeClientInit:
    """Tests for ClaudeClient initialization."""

    def test_init_creates_client(self):
        """Test creating a ClaudeClient instance."""
        client = ClaudeClient("test-api-key", "claude-3-5-haiku-20241022")

        assert client.api_key == "test-api-key"
        assert client.model == "claude-3-5-haiku-20241022"

    def test_init_with_rate_limiter(self):
        """Test creating client with rate limiter."""
        mock_limiter = Mock()

        client = ClaudeClient("test-key", "claude-3-5-haiku-20241022", rate_limiter=mock_limiter)

        assert client.rate_limiter == mock_limiter


class TestSendMessage:
    """Tests for send_message method."""

    @patch('src.agent.claude.client.Anthropic')
    def test_send_message_success(self, mock_anthropic):
        """Test sending a message successfully."""
        # Mock the Anthropic client
        mock_client_instance = Mock()
        mock_anthropic.return_value = mock_client_instance

        mock_response = Mock()
        mock_response.content = [Mock(text="Hello, how can I help?")]
        mock_response.stop_reason = "end_turn"
        mock_response.usage = Mock(input_tokens=10, output_tokens=20)

        mock_client_instance.messages.create.return_value = mock_response

        client = ClaudeClient("test-key", "claude-3-5-haiku-20241022")
        result = client.send_message([{"role": "user", "content": "Hello"}])

        assert result["content"] == "Hello, how can I help?"
        assert result["stop_reason"] == "end_turn"
        assert result["usage"]["input_tokens"] == 10
        assert result["usage"]["output_tokens"] == 20

    @patch('src.agent.claude.client.Anthropic')
    def test_send_message_with_system_prompt(self, mock_anthropic):
        """Test sending message with system prompt."""
        mock_client_instance = Mock()
        mock_anthropic.return_value = mock_client_instance

        mock_response = Mock()
        mock_response.content = [Mock(text="Response")]
        mock_response.stop_reason = "end_turn"
        mock_response.usage = Mock(input_tokens=10, output_tokens=20)

        mock_client_instance.messages.create.return_value = mock_response

        client = ClaudeClient("test-key", "claude-3-5-haiku-20241022")
        result = client.send_message(
            [{"role": "user", "content": "Hello"}],
            system="You are a helpful assistant"
        )

        # Verify system prompt was passed
        call_kwargs = mock_client_instance.messages.create.call_args[1]
        assert "system" in call_kwargs
        assert call_kwargs["system"] == "You are a helpful assistant"

    @patch('src.agent.claude.client.Anthropic')
    def test_send_message_checks_budget(self, mock_anthropic):
        """Test that send_message checks budget before calling API."""
        mock_client_instance = Mock()
        mock_anthropic.return_value = mock_client_instance

        mock_limiter = Mock()
        mock_limiter.check_budget.side_effect = BudgetExceededError("Budget exceeded")

        client = ClaudeClient("test-key", "claude-3-5-haiku-20241022", rate_limiter=mock_limiter)

        with pytest.raises(BudgetExceededError):
            client.send_message([{"role": "user", "content": "Hello"}])

        # API messages.create should not be called if budget check fails
        mock_client_instance.messages.create.assert_not_called()

    @patch('src.agent.claude.client.Anthropic')
    def test_send_message_records_usage(self, mock_anthropic):
        """Test that usage is recorded with rate limiter."""
        mock_client_instance = Mock()
        mock_anthropic.return_value = mock_client_instance

        mock_response = Mock()
        mock_response.content = [Mock(text="Response")]
        mock_response.stop_reason = "end_turn"
        mock_response.usage = Mock(input_tokens=100, output_tokens=200)

        mock_client_instance.messages.create.return_value = mock_response

        mock_limiter = Mock()
        client = ClaudeClient("test-key", "claude-3-5-haiku-20241022", rate_limiter=mock_limiter)

        client.send_message([{"role": "user", "content": "Hello"}])

        # Verify usage was recorded
        mock_limiter.record_request.assert_called_once_with(100, 200)

    @patch('src.agent.claude.client.Anthropic')
    def test_send_message_handles_api_error(self, mock_anthropic):
        """Test handling API errors."""
        mock_client_instance = Mock()
        mock_anthropic.return_value = mock_client_instance

        mock_client_instance.messages.create.side_effect = Exception("API error")

        client = ClaudeClient("test-key", "claude-3-5-haiku-20241022")

        with pytest.raises(Exception, match="API error"):
            client.send_message([{"role": "user", "content": "Hello"}])

    @patch('src.agent.claude.client.Anthropic')
    def test_send_message_logs_request(self, mock_anthropic, caplog):
        """Test that messages are logged."""
        import logging
        caplog.set_level(logging.INFO)

        mock_client_instance = Mock()
        mock_anthropic.return_value = mock_client_instance

        mock_response = Mock()
        mock_response.content = [Mock(text="Response")]
        mock_response.stop_reason = "end_turn"
        mock_response.usage = Mock(input_tokens=10, output_tokens=20)

        mock_client_instance.messages.create.return_value = mock_response

        client = ClaudeClient("test-key", "claude-3-5-haiku-20241022")
        client.send_message([{"role": "user", "content": "Hello"}])

        # Should log the message send
        assert any("sending message" in record.message.lower() or "claude" in record.message.lower()
                   for record in caplog.records)


class TestSendMessageStream:
    """Tests for send_message_stream method."""

    @patch('src.agent.claude.client.Anthropic')
    def test_send_message_stream_yields_chunks(self, mock_anthropic):
        """Test streaming message chunks."""
        mock_client_instance = Mock()
        mock_anthropic.return_value = mock_client_instance

        # Mock stream response
        mock_stream = [
            Mock(delta=Mock(text="Hello ")),
            Mock(delta=Mock(text="world")),
        ]

        # Create a proper context manager mock
        mock_stream_context = MagicMock()
        mock_stream_context.__enter__.return_value = mock_stream
        mock_stream_context.__exit__.return_value = None
        mock_client_instance.messages.stream.return_value = mock_stream_context

        client = ClaudeClient("test-key", "claude-3-5-haiku-20241022")
        chunks = list(client.send_message_stream([{"role": "user", "content": "Hello"}]))

        assert "Hello " in chunks
        assert "world" in chunks

    @patch('src.agent.claude.client.Anthropic')
    def test_send_message_stream_checks_budget(self, mock_anthropic):
        """Test that streaming checks budget before calling API."""
        mock_limiter = Mock()
        mock_limiter.check_budget.side_effect = BudgetExceededError("Budget exceeded")

        client = ClaudeClient("test-key", "claude-3-5-haiku-20241022", rate_limiter=mock_limiter)

        with pytest.raises(BudgetExceededError):
            list(client.send_message_stream([{"role": "user", "content": "Hello"}]))


class TestBudgetExceededError:
    """Tests for BudgetExceededError exception."""

    def test_budget_exceeded_error_can_be_raised(self):
        """Test that BudgetExceededError can be raised."""
        with pytest.raises(BudgetExceededError):
            raise BudgetExceededError("Budget limit reached")

    def test_budget_exceeded_error_message(self):
        """Test error message."""
        try:
            raise BudgetExceededError("Custom message")
        except BudgetExceededError as e:
            assert "Custom message" in str(e)
