"""Gemini client plus JSON parsing and deterministic demo outputs."""

from __future__ import annotations

import json
import random
import re
import time
from typing import Any

try:
    from google import genai
except ImportError:  # pragma: no cover - lets demo-mode diagnostics load before deps are installed.
    genai = None

from config import Settings, get_settings


MODEL_CHAIN = ("gemini-2.5-flash", "gemini-2.5-flash-lite")
MAX_RETRIES = 4
BACKOFF_BASE_SECONDS = 1.0
MAX_BACKOFF_SECONDS = 30.0
JITTER_MAX_SECONDS = 0.5
TRANSIENT_ERROR_MARKERS = (
    "503",
    "unavailable",
    "overloaded",
    "high demand",
    "429",
    "resource_exhausted",
    "rate limit",
    "try again",
    "deadline",
    "timeout",
    "500",
    "internal error",
    "empty response",
)


def _is_transient(exc: Exception) -> bool:
    error_text = str(exc).lower()
    return any(marker in error_text for marker in TRANSIENT_ERROR_MARKERS)


class LLMClient:
    def __init__(self, settings: Settings | None = None) -> None:
        self.settings = settings or get_settings()
        self.client = None
        if not self.settings.demo_mode and self.settings.gemini_api_key:
            if genai is None:
                raise RuntimeError("google-genai is not installed. Run pip install -r requirements.txt.")
            self.client = genai.Client(api_key=self.settings.gemini_api_key)

    def generate_text(self, system: str, user: str) -> str:
        if self.settings.demo_mode:
            return demo_response(user)
        if self.client is None:
            raise RuntimeError("Gemini client is not configured. Set GEMINI_API_KEY or enable demo mode.")

        last_error: Exception | None = None
        for model in MODEL_CHAIN:
            for attempt in range(MAX_RETRIES + 1):
                try:
                    response = self.client.models.generate_content(
                        model=model,
                        contents=user,
                        config={"system_instruction": system, "response_mime_type": "application/json"},
                    )
                    text = getattr(response, "text", None)
                    if text and text.strip():
                        return text
                    raise RuntimeError("Empty response from Gemini API.")
                except Exception as exc:  # noqa: BLE001 - surfaced in Streamlit while preserving state.
                    last_error = exc
                    if not _is_transient(exc) or attempt == MAX_RETRIES:
                        break
                    backoff = min(BACKOFF_BASE_SECONDS * (2**attempt), MAX_BACKOFF_SECONDS)
                    time.sleep(backoff + random.uniform(0, JITTER_MAX_SECONDS))
        raise RuntimeError(f"All Gemini models failed: {last_error}")


def _strip_fences(text: str) -> str:
    stripped = text.strip()
    if stripped.startswith("```"):
        stripped = re.sub(r"^```(?:json)?\s*", "", stripped, flags=re.IGNORECASE)
        stripped = re.sub(r"\s*```$", "", stripped)
    return stripped.strip()


def _extract_json(text: str, opener: str, closer: str) -> str:
    start = text.find(opener)
    end = text.rfind(closer)
    if start != -1 and end != -1 and end > start:
        return text[start : end + 1]
    return text


def parse_json_array(text: str) -> list[dict[str, Any]]:
    cleaned = _strip_fences(text)
    try:
        data = json.loads(cleaned)
    except json.JSONDecodeError:
        data = json.loads(_extract_json(cleaned, "[", "]"))
    if not isinstance(data, list):
        raise ValueError("Expected a JSON array.")
    return [item for item in data if isinstance(item, dict)]


def parse_json_object(text: str) -> dict[str, Any]:
    cleaned = _strip_fences(text)
    try:
        data = json.loads(cleaned)
    except json.JSONDecodeError:
        data = json.loads(_extract_json(cleaned, "{", "}"))
    if not isinstance(data, dict):
        raise ValueError("Expected a JSON object.")
    return data


def demo_response(user_prompt: str) -> str:
    prompt = user_prompt.upper()
    if "TASK: JOURNALIST_ATTACK" in prompt:
        return json.dumps(_demo_attacks("journalist"), indent=2)
    if "TASK: AUDIENCE_ATTACK" in prompt:
        return json.dumps(_demo_attacks("audience"), indent=2)
    if "TASK: RIVAL_ATTACK" in prompt:
        return json.dumps(_demo_attacks("rival")[:5], indent=2)
    if "TASK: RISK_SYNTHESIS" in prompt:
        return json.dumps(_demo_risks(), indent=2)
    if "TASK: QA_HARDENING" in prompt:
        return json.dumps(_demo_qa(), indent=2)
    if "TASK: CUSTOM_ATTACK" in prompt:
        return json.dumps(
            {
                "agent": "journalist",
                "attack_type": "custom",
                "quote": "You are asking us to trust the claim, but the release gives no evidence, no named customer, and no measurable result. Why should readers treat this as news rather than a sales pitch?",
                "what_it_targets": "MISSING: evidence supporting the announcement's core claim",
                "severity": 4,
                "likelihood": "high",
                "explanation": "This lands because the draft leaves the spokesperson without proof points.",
                "is_demo_data": True,
            },
            indent=2,
        )
    return "{}"


def _demo_attacks(agent: str) -> list[dict[str, Any]]:
    base = {
        "journalist": [
            ("evidence_demand", "According to whom is this 'leading' or 'innovative'? If there is no benchmark, the phrase reads like marketing filler.", "Superlative claim without source", 4, "high"),
            ("omission", "The release announces the change but avoids price, availability, and customer impact. That is usually where the real story is.", "MISSING: commercial details and customer impact", 4, "high"),
            ("accountability", "Who is accountable if this promise does not materialize, and what date should customers use to judge it?", "Future-facing promise", 3, "medium"),
            ("reframing", "So the announcement is less a breakthrough than a repackaging of an existing offer with stronger language?", "Broad benefit claim", 3, "medium"),
            ("inconsistency", "The draft says the offer is simple, then buries the conditions in vague language. Which is it?", "Claims of simplicity versus unclear terms", 2, "medium"),
        ],
        "audience": [
            ("whats_in_it_for_me", "This says a lot about the company and almost nothing about what gets easier for me.", "Company-centered announcement language", 4, "high"),
            ("trust_gap", "Another big promise with no proof. Show the result, not the slogan.", "Unsupported benefit promise", 4, "high"),
            ("tone_deaf", "If this affects price or access, why are they talking like it is a celebration?", "Positive tone around unspecified customer impact", 3, "medium"),
            ("comment_section", "Cool paragraph. Still do not know when I can use it or what it costs.", "MISSING: timing and pricing", 3, "high"),
            ("emotional_misfire", "The wording sounds like an awards submission, not a message to actual customers.", "Self-congratulatory tone", 2, "medium"),
        ],
        "rival": [
            ("receipts", "Bookmarking 'first' for the inevitable screenshots.", "Absolute first/leading claim", 4, "high"),
            ("quote_reframe", "When the whole announcement is 'transforming the future' and the details are 'coming soon.'", "Vague transformation language", 4, "high"),
            ("meme", "Corporate bingo called. It wants 'seamless innovative solution' back.", "Jargon-heavy phrase", 3, "medium"),
            ("comparison_trap", "Some brands explain the customer benefit. Others announce an announcement.", "Missing concrete customer benefit", 3, "medium"),
            ("hijack", "That campaign hashtag is doing a lot of work for a release with no proof points.", "Campaign language or hashtag", 2, "low"),
        ],
    }
    return [
        {
            "agent": agent,
            "attack_type": item[0],
            "quote": item[1],
            "what_it_targets": item[2],
            "severity": item[3],
            "likelihood": item[4],
            "explanation": "Demo-mode critique generated deterministically from common PR release weaknesses.",
            "is_demo_data": True,
        }
        for item in base[agent]
    ]


def _demo_risks() -> list[dict[str, Any]]:
    return [
        {
            "risk_title": "Unsupported Superlatives",
            "category": "factual_gap",
            "severity": 4,
            "likelihood": "high",
            "affected_claims": ["leading", "first", "innovative", "transforming"],
            "summary": "Journalist and rival attacks converge on claims that sound absolute but lack evidence. These are easy to challenge publicly.",
            "recommended_fix": "Replace broad superlatives with sourced metrics, named proof points, or narrower phrasing.",
        },
        {
            "risk_title": "Missing Customer Impact",
            "category": "social_backlash",
            "severity": 4,
            "likelihood": "high",
            "affected_claims": ["MISSING: price, availability, timeline, customer benefit"],
            "summary": "Audience reactions focus on practical details the draft does not answer. The gap can make the announcement feel evasive.",
            "recommended_fix": "Add a short customer-impact paragraph covering who benefits, when, how, and any cost or access limits.",
        },
        {
            "risk_title": "Self-Congratulatory Tone",
            "category": "tone",
            "severity": 3,
            "likelihood": "medium",
            "affected_claims": ["company-centered language"],
            "summary": "The audience attack flags a mismatch between celebratory wording and unanswered practical questions.",
            "recommended_fix": "Shift the opening from company achievement to the audience problem and concrete outcome.",
        },
    ]


def _demo_qa() -> dict[str, Any]:
    return {
        "qa_items": [
            {
                "question": "What evidence supports the strongest claim in this release?",
                "who_would_ask": "journalist",
                "danger_level": 5,
                "recommended_answer": "[NEEDS INPUT: independent benchmark, customer proof, or internal metric that supports the claim.]",
                "bridging_line": "What matters is the specific customer outcome we can document.",
                "do_not_say": ["No one has done this before", "Trust us", "We cannot share any details"],
            },
            {
                "question": "How will this change price, access, or availability for customers?",
                "who_would_ask": "audience",
                "danger_level": 4,
                "recommended_answer": "[NEEDS INPUT: pricing, rollout timing, eligible customer segments, and limitations.]",
                "bridging_line": "The practical customer impact is the center of this announcement.",
                "do_not_say": ["Details are coming soon", "Customers should be excited", "There is no downside"],
            },
            {
                "question": "Is this really new, or just old packaging with bigger language?",
                "who_would_ask": "rival",
                "danger_level": 4,
                "recommended_answer": "[NEEDS INPUT: precise explanation of what changed compared with the prior offer.]",
                "bridging_line": "The important distinction is what customers can now do that they could not do before.",
                "do_not_say": ["Revolutionary", "Game-changing", "Same as before"],
            },
        ],
        "rewrite_suggestions": [
            {
                "original_fragment": "leading / first / innovative",
                "suggested_fix": "built to help customers achieve a specific, measurable outcome",
                "why": "Narrows unsupported superlatives into a claim that can be proven.",
            },
            {
                "original_fragment": "future-facing benefit paragraph",
                "suggested_fix": "Starting on [DATE], [AUDIENCE] can use [OFFER] to [PRACTICAL BENEFIT], with [LIMITS OR AVAILABILITY].",
                "why": "Adds timing, audience, and customer impact.",
            },
            {
                "original_fragment": "company-centered opening",
                "suggested_fix": "For [AUDIENCE], [PAIN POINT] has made [TASK] harder than it should be. [COMPANY] is introducing [OFFER] to address that problem.",
                "why": "Moves the lead from self-promotion to audience relevance.",
            },
        ],
        "overall_verdict": "Demo mode verdict: the draft can likely be hardened with proof points and customer-impact details. The biggest risk is unsupported broad claims that invite evidence demands and public screenshot attacks.",
    }
