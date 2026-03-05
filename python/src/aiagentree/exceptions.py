"""AIAgentree SDK exceptions."""


class AgentreeError(Exception):
    """Base exception for all AIAgentree SDK errors."""

    def __init__(self, message, status_code=None, response=None):
        super().__init__(message)
        self.status_code = status_code
        self.response = response


class ValidationError(AgentreeError):
    """Raised when trace validation fails."""

    def __init__(self, message, errors=None):
        super().__init__(message)
        self.errors = errors or []


class RateLimitError(AgentreeError):
    """Raised when API rate limit or usage limit is exceeded."""

    def __init__(self, message, retry_after=None, resets_at=None):
        super().__init__(message, status_code=429)
        self.retry_after = retry_after
        self.resets_at = resets_at
