"""LLM client interface.

Only the mock client is implemented in stage 1. The live Claude client is an
intentional stub: it enforces the paid-call gate and then stops, because the
integration has not been verified against the real API yet (see docs/ROADMAP.md).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Mapping, Protocol

from .cost_guard import CostGuard, ensure_paid_allowed


@dataclass
class LLMResult:
    text: str
    data: dict[str, Any] | None
    input_tokens: int
    output_tokens: int
    web_searches: int = 0
    source_urls: list[str] = field(default_factory=list)   # URLs actually returned by tools
    is_mock: bool = True


class LLMClient(Protocol):
    def complete(self, *, agent: str, model: str, prompt: str, max_tokens: int,
                 est_input_tokens: int) -> LLMResult: ...


class MockLLMClient:
    """Returns canned responses; records usage as mock (never counts against real spend)."""

    def __init__(self, guard: CostGuard, responses: list[LLMResult] | None = None):
        self.guard = guard
        self.responses = list(responses or [])
        self.calls: list[dict[str, Any]] = []

    def complete(self, *, agent: str, model: str, prompt: str, max_tokens: int,
                 est_input_tokens: int) -> LLMResult:
        self.calls.append({"agent": agent, "model": model, "prompt": prompt})
        res = self.responses.pop(0) if self.responses else LLMResult(
            text="(mock)", data=None, input_tokens=est_input_tokens, output_tokens=max_tokens // 4)
        self.guard.record(agent=agent, model=model, input_tokens=res.input_tokens,
                          output_tokens=res.output_tokens, web_searches=0, is_mock=True)
        return res


class ClaudeClient:
    """Live client – NOT IMPLEMENTED in stage 1 (no API access to verify against)."""

    def __init__(self, guard: CostGuard, settings: Mapping[str, Any]):
        ensure_paid_allowed(settings)
        self.guard = guard

    def complete(self, *, agent: str, model: str, prompt: str, max_tokens: int,
                 est_input_tokens: int) -> LLMResult:
        worst_case = self.guard.cost_for(model, est_input_tokens, max_tokens)
        self.guard.check(worst_case)
        raise NotImplementedError(
            "Live Claude klient zatím není implementován. Implementuje se až po získání "
            "API přístupu a ověření proti živému API (docs/ROADMAP.md, etapa 2).")
