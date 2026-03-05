"""
AIAgentree SDK - Local-first tracer for GitHub / OSS usage.

Provides zero-config local tracing (console + file) without needing
an API key or backend. Great for trying AIAgentree before connecting
to a cloud tenant.

Usage:
    from aiagentree.local_tracer import LocalTracer

    tracer = LocalTracer()
    client = tracer.get_client()

    with TracedAgent(client, workflow_id="review", entity_id="CLM-1") as agent:
        response = agent.chat(my_llm, "Review this claim")
"""

import os
from .console_transport import ConsoleTransport
from .file_transport import FileTransport
from .client import AgentreeClient


class _CompositeTransport:
    """Fans out post()/get() calls to multiple transports."""

    def __init__(self, transports):
        self._transports = transports
        self._first_trace_done = False
        self._show_teaser = True

    def post(self, path, data):
        result = None
        for t in self._transports:
            r = t.post(path, data)
            if result is None:
                result = r
        # Print one-time teaser after first trace is sealed
        if (
            self._show_teaser
            and not self._first_trace_done
            and path == "/traces/events"
            and isinstance(data, dict)
            and data.get("type") == "decision.sealed"
        ):
            self._first_trace_done = True
            self._print_teaser()
        return result

    def get(self, path, params=None):
        result = None
        for t in self._transports:
            r = t.get(path, params)
            if result is None:
                result = r
        return result

    def _print_teaser(self):
        """Print a one-time teaser about cloud features."""
        # Only print to console transports
        for t in self._transports:
            if isinstance(t, ConsoleTransport):
                msg = (
                    "\n\033[35m╭─────────────────────────────────────────────────╮\033[0m\n"
                    "\033[35m│\033[0m  \033[1mAIAgentree\033[0m — Decision traced locally!          \033[35m│\033[0m\n"
                    "\033[35m│\033[0m                                                 \033[35m│\033[0m\n"
                    "\033[35m│\033[0m  Connect to cloud for: validation, precedent    \033[35m│\033[0m\n"
                    "\033[35m│\033[0m  search, audit trails & team dashboards.        \033[35m│\033[0m\n"
                    "\033[35m│\033[0m  → https://aiagentree.com/docs/quickstart       \033[35m│\033[0m\n"
                    "\033[35m╰─────────────────────────────────────────────────╯\033[0m\n"
                )
                print(msg)
                break


class LocalTracer:
    """
    Zero-config local tracer — console + file output, no API needed.

    Usage:
        tracer = LocalTracer()                          # console + file
        tracer = LocalTracer(console=False)              # file only
        tracer = LocalTracer(file_path="my-traces.jsonl") # custom path

        client = tracer.get_client()
    """

    def __init__(self, file_path=None, console=True, colored=True):
        """
        Initialize the local tracer.

        Args:
            file_path: Path to JSONL output file. Defaults to './agentree-traces.jsonl'.
            console: Whether to also print to stdout.
            colored: Whether to use ANSI colors in console output.
        """
        self.file_path = file_path or os.path.join(os.getcwd(), "agentree-traces.jsonl")
        self.console = console
        self.colored = colored

        transports = []
        if console:
            transports.append(ConsoleTransport(colored=colored))
        transports.append(FileTransport(self.file_path))

        self._transport = _CompositeTransport(transports)

    def get_client(self):
        """
        Return an AgentreeClient wired to local transports.

        The returned client works exactly like a cloud client but
        writes to console/file instead of the API.
        """
        return AgentreeClient(
            api_key="local",
            base_url="local",
            tenant_id="local",
            transport=self._transport,
        )
