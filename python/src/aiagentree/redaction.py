"""
AIAgentree SDK — PII Redaction.

Regex-based PII detection and masking for trace events.
Redacts common PII patterns (emails, phone numbers, SSNs, credit cards, IPs)
before data leaves the client.
"""

import re
from typing import Any, Dict, List, Optional, Set

# PII patterns with named groups
_PII_PATTERNS = {
    "email": re.compile(r'[a-zA-Z0-9._%+\-]+@[a-zA-Z0-9.\-]+\.[a-zA-Z]{2,}'),
    "phone": re.compile(r'(?<!\d)(?:\+?1[\s\-.]?)?\(?\d{3}\)?[\s\-.]?\d{3}[\s\-.]?\d{4}(?!\d)'),
    "ssn": re.compile(r'(?<!\d)\d{3}[\s\-]?\d{2}[\s\-]?\d{4}(?!\d)'),
    "credit_card": re.compile(r'(?<!\d)(?:4\d{3}|5[1-5]\d{2}|3[47]\d{2}|6(?:011|5\d{2}))[\s\-]?\d{4}[\s\-]?\d{4}[\s\-]?\d{4}(?!\d)'),
    "ip_address": re.compile(r'(?<!\d)(?:(?:25[0-5]|2[0-4]\d|[01]?\d\d?)\.){3}(?:25[0-5]|2[0-4]\d|[01]?\d\d?)(?!\d)'),
}

# Replacement tokens
_REDACTION_TOKENS = {
    "email": "[EMAIL_REDACTED]",
    "phone": "[PHONE_REDACTED]",
    "ssn": "[SSN_REDACTED]",
    "credit_card": "[CC_REDACTED]",
    "ip_address": "[IP_REDACTED]",
}


class RedactionConfig:
    """Configuration for PII redaction.

    Args:
        enabled: Whether redaction is active (default: False).
        patterns: Which PII types to redact. Default: all.
        additional_patterns: Custom regex patterns to redact {name: (pattern, replacement)}.
    """

    def __init__(
        self,
        enabled: bool = False,
        patterns: Optional[Set[str]] = None,
        additional_patterns: Optional[Dict[str, tuple]] = None,
    ):
        self.enabled = enabled
        self.patterns = patterns or set(_PII_PATTERNS.keys())
        self.additional_patterns = additional_patterns or {}

    def redact_string(self, text: str) -> str:
        """Redact PII from a string."""
        if not self.enabled or not isinstance(text, str):
            return text

        result = text
        for name in self.patterns:
            if name in _PII_PATTERNS:
                result = _PII_PATTERNS[name].sub(_REDACTION_TOKENS[name], result)

        for name, (pattern, replacement) in self.additional_patterns.items():
            if isinstance(pattern, str):
                pattern = re.compile(pattern)
            result = pattern.sub(replacement, result)

        return result

    def redact_value(self, value: Any) -> Any:
        """Recursively redact PII from a value (str, dict, list)."""
        if not self.enabled:
            return value
        if isinstance(value, str):
            return self.redact_string(value)
        if isinstance(value, dict):
            return {k: self.redact_value(v) for k, v in value.items()}
        if isinstance(value, list):
            return [self.redact_value(item) for item in value]
        return value
