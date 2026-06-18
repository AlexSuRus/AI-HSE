"""Dataclasses and defensive JSON parsing for PR Crisis War Room."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from typing import Any, Literal
from uuid import uuid4


Likelihood = Literal["low", "medium", "high"]
Agent = Literal["journalist", "audience", "rival"]


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _str(value: Any, default: str = "") -> str:
    if value is None:
        return default
    return str(value)


def _bool(value: Any, default: bool = False) -> bool:
    if isinstance(value, bool):
        return value
    return default


def _int_range(value: Any, default: int = 1, low: int = 1, high: int = 5) -> int:
    try:
        parsed = int(value)
    except (TypeError, ValueError):
        parsed = default
    return max(low, min(high, parsed))


def _list_str(value: Any) -> list[str]:
    if not isinstance(value, list):
        return []
    return [_str(item).strip() for item in value if _str(item).strip()]


def _likelihood(value: Any) -> Likelihood:
    parsed = _str(value).lower()
    if parsed in {"low", "medium", "high"}:
        return parsed  # type: ignore[return-value]
    return "medium"


@dataclass
class BrandProfile:
    company_name: str
    industry: str
    market_geography: str
    target_audience: str
    positioning: str
    tone_of_voice: str
    known_sensitivities: list[str] = field(default_factory=list)
    past_controversies: list[str] = field(default_factory=list)
    id: str = field(default_factory=lambda: str(uuid4()))
    created_at: str = field(default_factory=utc_now)
    updated_at: str = field(default_factory=utc_now)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "BrandProfile":
        return cls(
            company_name=_str(data.get("company_name")),
            industry=_str(data.get("industry")),
            market_geography=_str(data.get("market_geography")),
            target_audience=_str(data.get("target_audience")),
            positioning=_str(data.get("positioning")),
            tone_of_voice=_str(data.get("tone_of_voice")),
            known_sensitivities=_list_str(data.get("known_sensitivities")),
            past_controversies=_list_str(data.get("past_controversies")),
            id=_str(data.get("id"), str(uuid4())),
            created_at=_str(data.get("created_at"), utc_now()),
            updated_at=_str(data.get("updated_at"), utc_now()),
        )


@dataclass
class Attack:
    agent: Agent
    attack_type: str
    quote: str
    what_it_targets: str
    severity: int
    likelihood: Likelihood
    explanation: str
    is_demo_data: bool = False
    selected: bool = True

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "Attack":
        agent = _str(data.get("agent")).lower()
        if agent not in {"journalist", "audience", "rival"}:
            agent = "journalist"
        return cls(
            agent=agent,  # type: ignore[arg-type]
            attack_type=_str(data.get("attack_type"), "unknown"),
            quote=_str(data.get("quote")),
            what_it_targets=_str(data.get("what_it_targets")),
            severity=_int_range(data.get("severity"), 3),
            likelihood=_likelihood(data.get("likelihood")),
            explanation=_str(data.get("explanation")),
            is_demo_data=_bool(data.get("is_demo_data")),
            selected=_bool(data.get("selected"), True),
        )


@dataclass
class RiskItem:
    risk_title: str
    category: str
    severity: int
    likelihood: Likelihood
    affected_claims: list[str]
    summary: str
    recommended_fix: str

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "RiskItem":
        return cls(
            risk_title=_str(data.get("risk_title"), "Untitled risk"),
            category=_str(data.get("category"), "factual_gap"),
            severity=_int_range(data.get("severity"), 3),
            likelihood=_likelihood(data.get("likelihood")),
            affected_claims=_list_str(data.get("affected_claims")),
            summary=_str(data.get("summary")),
            recommended_fix=_str(data.get("recommended_fix")),
        )


@dataclass
class QAItem:
    question: str
    who_would_ask: str
    danger_level: int
    recommended_answer: str
    bridging_line: str
    do_not_say: list[str]

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "QAItem":
        return cls(
            question=_str(data.get("question")),
            who_would_ask=_str(data.get("who_would_ask"), "journalist"),
            danger_level=_int_range(data.get("danger_level"), 3),
            recommended_answer=_str(data.get("recommended_answer")),
            bridging_line=_str(data.get("bridging_line")),
            do_not_say=_list_str(data.get("do_not_say")),
        )


@dataclass
class RewriteSuggestion:
    original_fragment: str
    suggested_fix: str
    why: str

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "RewriteSuggestion":
        return cls(
            original_fragment=_str(data.get("original_fragment")),
            suggested_fix=_str(data.get("suggested_fix")),
            why=_str(data.get("why")),
        )


@dataclass
class WarRoomSession:
    id: str
    profile_id: str
    release_text: str
    attacks: list[Attack] = field(default_factory=list)
    risks: list[RiskItem] = field(default_factory=list)
    qa_items: list[QAItem] = field(default_factory=list)
    revised_release_notes: list[RewriteSuggestion] = field(default_factory=list)
    overall_verdict: str = ""
    created_at: str = field(default_factory=utc_now)
    announcement_type: str = ""
    planned_channels: str = ""
    embargo_date: str = ""

    def to_dict(self) -> dict[str, Any]:
        data = asdict(self)
        data["attacks"] = [item.to_dict() for item in self.attacks]
        data["risks"] = [item.to_dict() for item in self.risks]
        data["qa_items"] = [item.to_dict() for item in self.qa_items]
        data["revised_release_notes"] = [item.to_dict() for item in self.revised_release_notes]
        return data

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "WarRoomSession":
        return cls(
            id=_str(data.get("id"), str(uuid4())),
            profile_id=_str(data.get("profile_id")),
            release_text=_str(data.get("release_text")),
            attacks=[Attack.from_dict(item) for item in data.get("attacks", []) if isinstance(item, dict)],
            risks=[RiskItem.from_dict(item) for item in data.get("risks", []) if isinstance(item, dict)],
            qa_items=[QAItem.from_dict(item) for item in data.get("qa_items", []) if isinstance(item, dict)],
            revised_release_notes=[
                RewriteSuggestion.from_dict(item)
                for item in data.get("revised_release_notes", [])
                if isinstance(item, dict)
            ],
            overall_verdict=_str(data.get("overall_verdict")),
            created_at=_str(data.get("created_at"), utc_now()),
            announcement_type=_str(data.get("announcement_type")),
            planned_channels=_str(data.get("planned_channels")),
            embargo_date=_str(data.get("embargo_date")),
        )
