"""Rate limiting and budget enforcement for Claude API.

This module implements request rate limiting and daily token budget enforcement
to prevent API quota issues and control costs.
"""
import time
from datetime import datetime, timedelta
from typing import Optional
from src.agent.logger import get_logger


logger = get_logger(__name__)


class RateLimitError(Exception):
    """Raised when API rate limit would be exceeded."""

    pass


class BudgetExceededError(Exception):
    """Raised when daily token budget is exceeded."""

    pass


class RateLimiter:
    """Rate limiter with sliding window and daily budget enforcement.

    Attributes:
        requests_per_minute: Maximum requests allowed per minute
        daily_token_limit: Maximum tokens allowed per day
        halt_on_budget_exceeded: If True, raise error when budget exceeded
    """

    def __init__(
        self,
        requests_per_minute: int,
        daily_token_limit: int,
        halt_on_budget_exceeded: bool = True,
    ):
        """Initialize rate limiter.

        Args:
            requests_per_minute: Max requests per minute (sliding window)
            daily_token_limit: Max tokens per day (input + output)
            halt_on_budget_exceeded: If True, raise BudgetExceededError when exceeded
        """
        self.requests_per_minute = requests_per_minute
        self.daily_token_limit = daily_token_limit
        self.halt_on_budget_exceeded = halt_on_budget_exceeded

        # Sliding window for rate limiting
        self.request_timestamps: list[float] = []

        # Daily tracking
        self.current_date = datetime.now().date()
        self.requests_today = 0
        self.tokens_today = 0

    def check_rate_limit(self) -> None:
        """Check if request is allowed based on rate limit.

        Uses sliding window to track requests per minute.
        Sleeps if rate limit would be exceeded.

        Raises:
            RateLimitError: If rate limit enforcement fails
        """
        now = time.time()
        one_minute_ago = now - 60

        # Remove timestamps older than 1 minute
        self.request_timestamps = [
            ts for ts in self.request_timestamps if ts > one_minute_ago
        ]

        # Check if we're at the limit
        if len(self.request_timestamps) >= self.requests_per_minute:
            # Calculate how long to wait
            oldest_request = self.request_timestamps[0]
            wait_time = 60 - (now - oldest_request)

            if wait_time > 0:
                logger.warning(
                    f"Rate limit reached ({self.requests_per_minute} req/min). "
                    f"Sleeping for {wait_time:.2f} seconds."
                )
                time.sleep(wait_time)

        # Add current timestamp
        self.request_timestamps.append(time.time())

    def check_budget(self) -> None:
        """Check if daily token budget has been exceeded.

        If halt_on_budget_exceeded=True, raises BudgetExceededError.
        Otherwise, logs warning but continues.

        Raises:
            BudgetExceededError: If budget exceeded and halt enabled
        """
        self._check_daily_reset()

        # Check if budget is exceeded
        if self.daily_token_limit > 0 and self.tokens_today > self.daily_token_limit:
            percentage = (
                self.tokens_today / self.daily_token_limit * 100
                if self.daily_token_limit > 0
                else 0
            )

            error_msg = (
                f"Daily token budget exceeded! "
                f"Used: {self.tokens_today:,} / {self.daily_token_limit:,} "
                f"({percentage:.1f}%)"
            )

            if self.halt_on_budget_exceeded:
                logger.error(error_msg)
                raise BudgetExceededError(error_msg)
            else:
                logger.warning(error_msg + " (continuing anyway)")

    def record_request(self, input_tokens: int, output_tokens: int) -> None:
        """Record API request and token usage.

        Args:
            input_tokens: Number of input tokens used
            output_tokens: Number of output tokens used
        """
        self._check_daily_reset()

        # Ensure non-negative
        input_tokens = max(0, input_tokens)
        output_tokens = max(0, output_tokens)

        total_tokens = input_tokens + output_tokens

        self.requests_today += 1
        self.tokens_today += total_tokens

        logger.debug(
            f"Request recorded: {input_tokens} input + {output_tokens} output "
            f"= {total_tokens} tokens. "
            f"Today: {self.requests_today} requests, {self.tokens_today:,} tokens"
        )

    def get_usage_stats(self) -> dict:
        """Get current usage statistics.

        Returns:
            Dictionary with usage stats:
            - requests_today: Number of requests made today
            - tokens_today: Total tokens used today
            - budget_remaining: Tokens remaining in budget
            - budget_percentage_used: Percentage of budget used
        """
        self._check_daily_reset()

        budget_remaining = max(0, self.daily_token_limit - self.tokens_today)
        budget_percentage_used = (
            (self.tokens_today / self.daily_token_limit * 100)
            if self.daily_token_limit > 0
            else 0
        )

        return {
            "requests_today": self.requests_today,
            "tokens_today": self.tokens_today,
            "budget_remaining": budget_remaining,
            "budget_percentage_used": budget_percentage_used,
        }

    def reset_daily_counters(self) -> None:
        """Reset daily counters (requests and tokens).

        This is called automatically at midnight but can be manually triggered.
        """
        logger.info("Resetting daily usage counters")
        self.requests_today = 0
        self.tokens_today = 0
        self.current_date = datetime.now().date()

    def _check_daily_reset(self) -> None:
        """Check if it's a new day and reset counters if needed.

        This is called automatically by other methods.
        """
        today = datetime.now().date()
        if today > self.current_date:
            logger.info(
                f"New day detected. Resetting counters. "
                f"Previous day: {self.requests_today} requests, {self.tokens_today:,} tokens"
            )
            self.reset_daily_counters()
