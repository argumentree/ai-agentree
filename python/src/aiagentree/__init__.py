"""AIAgentree Python SDK - AI Agent Decision Tracing."""

from .client import AgentreeClient
from .trace import Trace
from .exceptions import AgentreeError, ValidationError, RateLimitError
from .constants import RECOMMENDED_CATEGORIES, EVENT_TYPES, SIGNIFICANCE_LEVELS
from .file_transport import FileTransport
from .console_transport import ConsoleTransport
from .buffered_transport import BufferedTransport

# Auto-tracing components
from .auto import TracedAgent, TracedLLM, traced_decision
from .extractor import ReasoningExtractor, ExtractionError
from .local_tracer import LocalTracer
from .instrument import instrument_llm
from .redaction import RedactionConfig
from .prompts import (
    DECISION_SYSTEM_PROMPT,
    DECISION_SYSTEM_PROMPT_SIMPLE,
    DECISION_OUTPUT_SCHEMA,
    ARGUMENT_SYSTEM_PROMPT,
    ARGUMENT_OUTPUT_SCHEMA,
    format_decision_prompt,
    format_argument_prompt,
    get_openai_function_schema,
    get_anthropic_tool_schema,
    get_mcp_tools,
    MCP_TOOLS,
)

__version__ = "0.1.0"
__all__ = [
    # Core
    "AgentreeClient",
    "Trace",
    # Errors
    "AgentreeError",
    "ValidationError",
    "RateLimitError",
    "ExtractionError",
    # Constants
    "RECOMMENDED_CATEGORIES",
    "EVENT_TYPES",
    "SIGNIFICANCE_LEVELS",
    # Transports
    "FileTransport",
    "ConsoleTransport",
    "BufferedTransport",
    # Auto-tracing
    "TracedAgent",
    "TracedLLM",
    "traced_decision",
    "ReasoningExtractor",
    # Local-first
    "LocalTracer",
    "instrument_llm",
    # Redaction
    "RedactionConfig",
    # Prompts & Schemas
    "DECISION_SYSTEM_PROMPT",
    "DECISION_SYSTEM_PROMPT_SIMPLE",
    "DECISION_OUTPUT_SCHEMA",
    "ARGUMENT_SYSTEM_PROMPT",
    "ARGUMENT_OUTPUT_SCHEMA",
    "format_decision_prompt",
    "format_argument_prompt",
    "get_openai_function_schema",
    "get_anthropic_tool_schema",
    "get_mcp_tools",
    "MCP_TOOLS",
]
