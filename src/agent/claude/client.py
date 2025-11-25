"""Claude API client with budget enforcement and rate limiting."""
from typing import Optional, Dict, Generator, List

try:
    from anthropic import Anthropic
except ImportError:
    Anthropic = None

from src.agent.logger import get_logger

logger = get_logger("claude_client")


class BudgetExceededError(Exception):
    """Raised when API budget limit is exceeded."""
    pass


class ClaudeClient:
    """
    Wrapper for Anthropic Claude API with rate limiting and budget enforcement.

    Provides methods for sending messages and streaming responses with
    pre-flight budget checks.
    """

    def __init__(
        self,
        api_key: str,
        model: str,
        rate_limiter: Optional['RateLimiter'] = None
    ):
        """
        Initialize Claude API client.

        Args:
            api_key: Anthropic API key
            model: Model to use (e.g., "claude-3-5-haiku-20241022")
            rate_limiter: Optional rate limiter for budget enforcement
        """
        self.api_key = api_key
        self.model = model
        self.rate_limiter = rate_limiter

        if Anthropic is None:
            logger.warning("anthropic package not installed")
        else:
            self.client = Anthropic(api_key=api_key)

        logger.info(f"ClaudeClient initialized with model {model}")

    def send_message(
        self,
        messages: List[Dict],
        system: Optional[str] = None,
        max_tokens: int = 4096
    ) -> Dict:
        """
        Send a message to Claude and get a response.

        Args:
            messages: List of message dictionaries with 'role' and 'content'
            system: Optional system prompt
            max_tokens: Maximum tokens in response

        Returns:
            Dictionary with:
                - content: Response text
                - stop_reason: Why generation stopped
                - usage: Token usage statistics

        Raises:
            BudgetExceededError: If budget limit exceeded
        """
        # Pre-flight budget check
        if self.rate_limiter:
            self.rate_limiter.check_budget()

        logger.info(f"Sending message to Claude ({self.model})")
        logger.debug(f"Messages: {messages[:100] if len(str(messages)) > 100 else messages}")

        # Prepare request parameters
        request_params = {
            "model": self.model,
            "max_tokens": max_tokens,
            "messages": messages
        }

        if system:
            request_params["system"] = system

        # Send request
        try:
            response = self.client.messages.create(**request_params)

            # Extract response
            content = response.content[0].text if response.content else ""
            result = {
                "content": content,
                "stop_reason": response.stop_reason,
                "usage": {
                    "input_tokens": response.usage.input_tokens,
                    "output_tokens": response.usage.output_tokens
                }
            }

            logger.info(
                f"Claude response received: {response.usage.input_tokens} in, "
                f"{response.usage.output_tokens} out, stop_reason={response.stop_reason}"
            )

            # Log response (truncated)
            logger.debug(f"Response: {content[:1000]}")

            # Record usage with rate limiter
            if self.rate_limiter:
                self.rate_limiter.record_request(
                    response.usage.input_tokens,
                    response.usage.output_tokens
                )

            return result

        except Exception as e:
            logger.error(f"Error sending message to Claude: {str(e)}")
            raise

    def send_message_stream(
        self,
        messages: List[Dict],
        system: Optional[str] = None,
        max_tokens: int = 4096
    ) -> Generator[str, None, None]:
        """
        Stream a message response from Claude.

        Args:
            messages: List of message dictionaries with 'role' and 'content'
            system: Optional system prompt
            max_tokens: Maximum tokens in response

        Yields:
            Content chunks as they arrive

        Raises:
            BudgetExceededError: If budget limit exceeded
        """
        # Pre-flight budget check
        if self.rate_limiter:
            self.rate_limiter.check_budget()

        logger.info(f"Streaming message from Claude ({self.model})")

        # Prepare request parameters
        request_params = {
            "model": self.model,
            "max_tokens": max_tokens,
            "messages": messages
        }

        if system:
            request_params["system"] = system

        # Stream request
        try:
            with self.client.messages.stream(**request_params) as stream:
                for event in stream:
                    if hasattr(event, 'delta') and hasattr(event.delta, 'text'):
                        yield event.delta.text

        except Exception as e:
            logger.error(f"Error streaming from Claude: {str(e)}")
            raise
