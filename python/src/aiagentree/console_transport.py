"""Console transport for AIAgentree SDK — pretty-prints events to stdout."""

import json
import uuid
from datetime import datetime, timezone


class ConsoleTransport:
    """Pretty-prints trace events to stdout for debugging.

    Usage:
        from aiagentree import AgentreeClient
        from aiagentree.console_transport import ConsoleTransport

        client = AgentreeClient(
            api_key="unused", base_url="unused", tenant_id="unused",
            transport=ConsoleTransport(),
        )
    """

    def __init__(self, colored=True):
        self.colored = colored

    def _format(self, label, path, data):
        ts = datetime.now(timezone.utc).isoformat()
        payload = json.dumps(data, indent=2, default=str)
        if self.colored:
            return f"\033[36m[{ts}]\033[0m \033[33m{label}\033[0m {path}\n{payload}"
        return f"[{ts}] {label} {path}\n{payload}"

    def post(self, path, data):
        """Print a formatted POST event."""
        print(self._format("POST", path, data))
        # Return synthetic trace data when creating a trace so Trace.__init__ works
        if path == "/traces" and "agent_id" in (data or {}):
            return {
                "success": True,
                "data": {
                    "trace_id": f"local_{uuid.uuid4().hex[:12]}",
                    "trace_status": "started",
                },
            }
        return {"success": True}

    def get(self, path, params=None):
        """Print a formatted GET query."""
        print(self._format("GET", path, params or {}))
        return {"success": True, "data": {}}
