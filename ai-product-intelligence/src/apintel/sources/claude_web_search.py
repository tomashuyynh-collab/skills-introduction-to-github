"""Claude web search source – PLANNED, NOT IMPLEMENTED (stage 2).

Planned design (see docs/ROADMAP.md):
* Claude Messages API with the server-side `web_search` tool, restricted to
  `allowed_domains` from config/sources.yaml.
* Claude returns facts via a strict tool schema; every fact must cite a URL.
* Code accepts a fact only if its URL is among the URLs the search tool actually
  returned in that response; otherwise it is dropped (prevents invented sources).
* Accepted facts are stored as Method.WEB_SEARCH / VerificationStatus.UNVERIFIED.
* Every call goes through CostGuard and requires the paid-call gate.
"""

from __future__ import annotations

from .base import SourceNotImplemented


class ClaudeWebSearchSource:
    name = "claude_web_search"

    def __init__(self, *args, **kwargs):
        raise SourceNotImplemented(
            "claude_web_search ještě není implementován (etapa 2). Nech ho v sources.yaml vypnutý.")
