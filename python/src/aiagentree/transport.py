"""HTTP transport layer for AIAgentree SDK."""

import time
import requests
from .exceptions import AgentreeError, RateLimitError


class HttpTransport:
    """Handles HTTP communication with the AIAgentree API."""

    def __init__(self, base_url, api_key, tenant_id, timeout=30, max_retries=3):
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key
        self.tenant_id = tenant_id
        self.timeout = timeout
        self.max_retries = max_retries

        self.session = requests.Session()
        self.session.headers.update({
            "x-api-key": api_key,
            "x-tenant-id": tenant_id,
            "Content-Type": "application/json",
            "User-Agent": "aiagentree-python-sdk/0.1.0",
        })

    def _url(self, path):
        return f"{self.base_url}/api/aiagentree{path}"

    def _handle_response(self, response):
        if response.status_code == 429:
            data = response.json() if response.content else {}
            raise RateLimitError(
                message=data.get("error", "Rate limit exceeded"),
                retry_after=data.get("retry_after"),
                resets_at=data.get("resets_at"),
            )

        if response.status_code >= 400:
            data = response.json() if response.content else {}
            raise AgentreeError(
                message=data.get("error", f"HTTP {response.status_code}"),
                status_code=response.status_code,
                response=data,
            )

        return response.json()

    def _retry_request(self, method, url, **kwargs):
        """Execute a request with retries and exponential backoff."""
        for attempt in range(self.max_retries):
            try:
                resp = method(url, timeout=self.timeout, **kwargs)
                return self._handle_response(resp)
            except (requests.ConnectionError, requests.Timeout) as exc:
                if attempt == self.max_retries - 1:
                    kind = "Connection" if isinstance(exc, requests.ConnectionError) else "Timeout"
                    raise AgentreeError(f"{kind} failed after {self.max_retries} retries")
                # Exponential backoff: 1s, 2s, 4s …
                time.sleep(2 ** attempt)

    def post(self, path, data):
        """Send a POST request with retries."""
        return self._retry_request(self.session.post, self._url(path), json=data)

    def get(self, path, params=None):
        """Send a GET request with retries."""
        return self._retry_request(self.session.get, self._url(path), params=params)
