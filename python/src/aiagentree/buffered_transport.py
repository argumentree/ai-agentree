"""Buffered transport that batches event POSTs before sending.

Wraps an ``HttpTransport`` instance and intercepts calls to
``POST /traces/events``, buffering them in memory.  The buffer is
flushed automatically when it reaches *max_buffer_size* or every
*flush_interval* seconds, whichever comes first.  All other requests
are forwarded to the wrapped transport unchanged.

Example usage::

    from aiagentree import AgentreeClient, BufferedTransport
    from aiagentree.transport import HttpTransport

    http = HttpTransport(base_url="...", api_key="...", tenant_id="...")
    transport = BufferedTransport(http, max_buffer_size=20, flush_interval=3.0)
    client = AgentreeClient(api_key="...", base_url="...", tenant_id="...", transport=transport)

    # Events are batched automatically
    with TracedAgent(client, workflow_id="review") as agent:
        agent.chat(llm, "Review claim")
    # Buffer is flushed on trace seal

    transport.close()  # Flush any remaining events
"""

import threading
from collections import defaultdict


_EVENT_PATH = "/traces/events"
_BATCH_PATH = "/traces/batch"


class BufferedTransport:
    """Transport wrapper that batches ``/traces/events`` calls.

    Parameters
    ----------
    transport:
        The underlying ``HttpTransport`` (or compatible) instance used
        for actual HTTP communication.
    max_buffer_size:
        Flush the buffer once it contains this many events.  Default 10.
    flush_interval:
        Maximum number of seconds between automatic flushes.  Default 5.0.
    """

    def __init__(self, transport, *, max_buffer_size=10, flush_interval=5.0):
        self._transport = transport
        self._max_buffer_size = max_buffer_size
        self._flush_interval = flush_interval

        self._buffer = []          # list of event dicts
        self._lock = threading.Lock()
        self._timer = None
        self._closed = False

        self._start_timer()

    # ------------------------------------------------------------------
    # Public interface (mirrors HttpTransport)
    # ------------------------------------------------------------------

    def post(self, path, data):
        """Buffer event posts; pass everything else through immediately."""
        if path == _EVENT_PATH:
            self._enqueue(data)
            return {"success": True, "buffered": True}
        return self._transport.post(path, data)

    def get(self, path, params=None):
        """Pass-through to the wrapped transport."""
        return self._transport.get(path, params=params)

    # ------------------------------------------------------------------
    # Flush / lifecycle
    # ------------------------------------------------------------------

    def flush(self):
        """Send all buffered events grouped by ``trace_id``."""
        with self._lock:
            events = list(self._buffer)
            self._buffer.clear()

        if not events:
            return

        groups = defaultdict(list)
        for event in events:
            groups[event.get("trace_id")].append(event)

        for trace_id, group in groups.items():
            self._transport.post(_BATCH_PATH, {
                "trace_id": trace_id,
                "events": group,
            })

    def close(self):
        """Flush remaining events and cancel the background timer."""
        self._closed = True
        self._cancel_timer()
        self.flush()

    # ------------------------------------------------------------------
    # Context manager
    # ------------------------------------------------------------------

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        self.close()
        return False

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    def _enqueue(self, event):
        """Add *event* to the buffer; flush if full."""
        flush_needed = False
        with self._lock:
            self._buffer.append(event)
            if len(self._buffer) >= self._max_buffer_size:
                flush_needed = True

        if flush_needed:
            self.flush()

    def _start_timer(self):
        """Schedule the next interval-based flush."""
        if self._closed:
            return
        self._timer = threading.Timer(self._flush_interval, self._on_timer)
        self._timer.daemon = True
        self._timer.start()

    def _cancel_timer(self):
        if self._timer is not None:
            self._timer.cancel()
            self._timer = None

    def _on_timer(self):
        """Called by the background timer."""
        if self._closed:
            return
        self.flush()
        self._start_timer()
