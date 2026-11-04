"""ASGI guard for a reviewer-only deployment of the web application."""
from __future__ import annotations

import json
import os
from typing import Any, Callable


def review_only_enabled(value: str | None = None) -> bool:
    """Opt in only for the explicit environment value ``1``."""
    return (os.environ.get("EXPERT_REVIEW_ONLY", "") if value is None else value).strip() == "1"


class ReviewOnlyGuard:
    """Allow only the review API and static reviewer shell when enabled.

    The guard narrows feature exposure; it does not authenticate reviewers or
    protect an internet-facing deployment from unauthorized users.
    """

    _API_ALLOW = ("/api/expert-review/",)
    _WEB_EXACT = {"/", "/uzman-incelemesi", "/uzman-incelemesi/", "/favicon.ico"}

    def __init__(self, app: Callable[..., Any], enabled: bool | None = None):
        self.app = app
        self.enabled = review_only_enabled() if enabled is None else bool(enabled)

    async def __call__(self, scope, receive, send):
        if not self.enabled or scope.get("type") != "http":
            await self.app(scope, receive, send)
            return

        path = scope.get("path", "/")
        if path in ("/api/health", "/api/client-profile") or any(path.startswith(prefix) for prefix in self._API_ALLOW):
            await self.app(scope, receive, send)
            return
        if path.startswith("/api/") or path == "/api":
            body = json.dumps({
                "detail": "Researcher endpoints are unavailable in expert-review-only mode.",
            }).encode("utf-8")
            await send({"type": "http.response.start", "status": 403,
                        "headers": [(b"content-type", b"application/json; charset=utf-8"),
                                    (b"content-length", str(len(body)).encode("ascii"))]})
            await send({"type": "http.response.body", "body": body})
            return

        if (path in self._WEB_EXACT or path.startswith("/assets/")
                or path.startswith("/favicon")):
            await self.app(scope, receive, send)
            return

        await send({"type": "http.response.start", "status": 307,
                    "headers": [(b"location", b"/uzman-incelemesi"),
                                (b"content-length", b"0")]})
        await send({"type": "http.response.body", "body": b""})
