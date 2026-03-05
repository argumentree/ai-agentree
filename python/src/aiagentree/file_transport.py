"""File transport for AIAgentree SDK — writes events as JSONL."""

import json
import uuid
from datetime import datetime, timezone


class FileTransport:
    """Appends trace events as JSON lines to a local file.

    Useful for offline capture or batch upload.

    Usage:
        from aiagentree import AgentreeClient
        from aiagentree.file_transport import FileTransport

        client = AgentreeClient(
            api_key="unused", base_url="unused", tenant_id="unused",
            transport=FileTransport("traces.jsonl"),
        )
    """

    def __init__(self, file_path):
        self.file_path = file_path

    def _write_line(self, record):
        record["timestamp"] = datetime.now(timezone.utc).isoformat()
        with open(self.file_path, "a", encoding="utf-8") as f:
            f.write(json.dumps(record) + "\n")

    def post(self, path, data):
        """Append a POST event as a JSON line."""
        self._write_line({"method": "POST", "path": path, "data": data})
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
        """Record a GET as a JSON line (no-op for data retrieval)."""
        self._write_line({"method": "GET", "path": path, "params": params})
        return {"success": True, "data": {}}
