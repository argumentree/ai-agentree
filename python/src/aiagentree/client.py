"""AIAgentree client - main entry point for the SDK."""

from .transport import HttpTransport
from .trace import Trace


class AgentreeClient:
    """Client for interacting with the AIAgentree API.

    Usage:
        client = AgentreeClient(
            api_key="ask_...",
            base_url="https://your-tenant.argumentree.com",
            tenant_id="..."
        )

        trace = client.start_trace(
            agent_id="claims-processor",
            workflow_id="claim_review",
            entity_type="claim",
            entity_id="CLM-4821"
        )
    """

    def __init__(self, api_key, base_url, tenant_id, timeout=30, max_retries=3,
                 transport=None):
        """Initialize the AIAgentree client.

        Args:
            api_key: API key (starts with "ask_")
            base_url: Base URL of the Argumentree backend
            tenant_id: Tenant ID for multi-tenant isolation
            timeout: Request timeout in seconds
            max_retries: Number of retries on connection failures
            transport: Optional custom transport (FileTransport, ConsoleTransport, etc.)
        """
        self._transport = transport or HttpTransport(
            base_url=base_url,
            api_key=api_key,
            tenant_id=tenant_id,
            timeout=timeout,
            max_retries=max_retries,
        )

    def start_trace(self, agent_id, workflow_id, entity_type, entity_id,
                    agent_version=None, agent_category=None,
                    correlation_id=None, discussion_data=None):
        """Start a new decision trace.

        Args:
            agent_id: Identifier for the AI agent
            workflow_id: Identifier for the workflow
            entity_type: Type of entity being decided on
            entity_id: ID of the entity
            agent_version: Optional version string
            agent_category: Optional category from predefined list
            correlation_id: Optional correlation ID for linking traces
            discussion_data: Optional dict with title, description, topic, tags

        Returns:
            Trace: A Trace builder object for adding events
        """
        data = {
            "agent_id": agent_id,
            "workflow_id": workflow_id,
            "entity_type": entity_type,
            "entity_id": entity_id,
            "agent_version": agent_version,
            "agent_category": agent_category,
            "correlation_id": correlation_id,
            "discussion_data": discussion_data,
        }

        result = self._transport.post("/traces", data)
        return Trace(self._transport, result)

    def get_trace(self, trace_id):
        """Get a trace by ID."""
        return self._transport.get(f"/traces/{trace_id}")

    def list_traces(self, status=None, agent_id=None, page=1, limit=20):
        """List traces with optional filtering."""
        params = {"page": page, "limit": limit}
        if status:
            params["status"] = status
        if agent_id:
            params["agent_id"] = agent_id
        return self._transport.get("/traces", params=params)

    def validate_trace(self, trace_id):
        """Validate a trace."""
        return self._transport.post(f"/traces/{trace_id}/validate", {})

    def transform_trace(self, trace_id):
        """Transform a validated trace into Argumentree objects."""
        return self._transport.post(f"/traces/{trace_id}/transform", {})

    def get_validation_stats(self):
        """Get validation statistics for the tenant."""
        return self._transport.get("/traces/stats/validation")
