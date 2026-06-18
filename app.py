"""Streamlit UI for PR Crisis War Room."""

from __future__ import annotations

from uuid import uuid4

import pandas as pd
import streamlit as st

import prompts
from config import get_settings
from llm_client import LLMClient, parse_json_array, parse_json_object
from models import Attack, BrandProfile, QAItem, RewriteSuggestion, RiskItem, WarRoomSession, utc_now
from storage import get_profile, load_profiles, load_sessions, save_profile, save_session


LIKELIHOOD_SCORE = {"low": 1, "medium": 2, "high": 3}
AGENT_LABELS = {"journalist": "🕵️ Vera Stone", "audience": "🎯 Audience", "rival": "🔥 Rival/Troll"}


st.set_page_config(page_title="PR Crisis War Room", page_icon="🛡️", layout="wide")


def init_state() -> None:
    defaults = {
        "profile_id": "",
        "release_text": "",
        "announcement_type": "product launch",
        "planned_channels": "",
        "embargo_date": None,
        "attacks": [],
        "risks": [],
        "qa_items": [],
        "rewrite_suggestions": [],
        "overall_verdict": "",
        "custom_attack_text": "",
    }
    for key, value in defaults.items():
        st.session_state.setdefault(key, value)


def selected_profile() -> BrandProfile | None:
    if not st.session_state.profile_id:
        return None
    return get_profile(st.session_state.profile_id)


def severity_badge(value: int) -> str:
    colors = {1: "#6b7280", 2: "#2563eb", 3: "#d97706", 4: "#dc2626", 5: "#7f1d1d"}
    return f"<span style='background:{colors.get(value, '#6b7280')}; color:white; padding:0.15rem 0.45rem; border-radius:0.35rem; font-size:0.8rem;'>Severity {value}</span>"


def attack_card(attack: Attack, index: int) -> None:
    with st.container(border=True):
        cols = st.columns([0.12, 0.88])
        with cols[0]:
            st.checkbox("Keep", value=attack.selected, key=f"attack_selected_{index}", label_visibility="collapsed")
            attack.selected = bool(st.session_state[f"attack_selected_{index}"])
        with cols[1]:
            st.markdown(f"**{AGENT_LABELS.get(attack.agent, attack.agent)}** · {severity_badge(attack.severity)}", unsafe_allow_html=True)
            st.markdown(f"> {attack.quote}")
            st.caption(f"Targets: {attack.what_it_targets}")
            st.caption(f"Likelihood: {attack.likelihood} · Type: {attack.attack_type}")
            st.write(attack.explanation)


def call_attack_agent(client: LLMClient, system: str, user: str) -> list[Attack]:
    text = client.generate_text(system, user)
    return [Attack.from_dict(item) for item in parse_json_array(text)]


def run_stress_test(profile: BrandProfile) -> None:
    client = LLMClient()
    release_text = st.session_state.release_text
    announcement_type = st.session_state.announcement_type
    channels = st.session_state.planned_channels
    all_attacks: list[Attack] = []
    builders = [
        prompts.journalist_attack_prompt(profile, announcement_type, channels, release_text),
        prompts.audience_attack_prompt(profile, announcement_type, channels, release_text),
        prompts.rival_attack_prompt(profile, channels, release_text),
    ]
    for system, user in builders:
        all_attacks.extend(call_attack_agent(client, system, user))
    st.session_state.attacks = sorted(all_attacks, key=lambda item: item.severity, reverse=True)


def synthesize(profile: BrandProfile) -> None:
    selected_attacks = [attack for attack in st.session_state.attacks if attack.selected]
    client = LLMClient()
    system, user = prompts.risk_synthesis_prompt(profile, st.session_state.release_text, selected_attacks)
    risks = [RiskItem.from_dict(item) for item in parse_json_array(client.generate_text(system, user))]
    risks = sorted(risks, key=lambda item: (item.severity, LIKELIHOOD_SCORE[item.likelihood]), reverse=True)
    st.session_state.risks = risks

    system, user = prompts.qa_hardening_prompt(profile, st.session_state.release_text, risks, selected_attacks)
    qa_payload = parse_json_object(client.generate_text(system, user))
    st.session_state.qa_items = [QAItem.from_dict(item) for item in qa_payload.get("qa_items", []) if isinstance(item, dict)]
    st.session_state.rewrite_suggestions = [
        RewriteSuggestion.from_dict(item) for item in qa_payload.get("rewrite_suggestions", []) if isinstance(item, dict)
    ]
    st.session_state.overall_verdict = str(qa_payload.get("overall_verdict", ""))


def markdown_report(profile: BrandProfile | None) -> str:
    selected_attacks = [attack for attack in st.session_state.attacks if attack.selected]
    lines = [
        "# PR Crisis War Room Briefing",
        "",
        f"Company: {profile.company_name if profile else 'N/A'}",
        f"Announcement type: {st.session_state.announcement_type}",
        f"Planned channels: {st.session_state.planned_channels or 'N/A'}",
        f"Embargo date: {st.session_state.embargo_date or 'N/A'}",
        "",
        "## Draft Release",
        st.session_state.release_text or "N/A",
        "",
        "## Selected Attacks",
    ]
    for attack in selected_attacks:
        lines.extend(
            [
                f"- **{attack.agent} / {attack.attack_type} / severity {attack.severity} / {attack.likelihood}:** {attack.quote}",
                f"  - Targets: {attack.what_it_targets}",
            ]
        )
    lines.extend(["", "## Risk Map", "| Risk | Category | Severity | Likelihood | Fix |", "| --- | --- | ---: | --- | --- |"])
    for risk in st.session_state.risks:
        lines.append(f"| {risk.risk_title} | {risk.category} | {risk.severity} | {risk.likelihood} | {risk.recommended_fix} |")
    lines.extend(["", "## Hardened Q&A"])
    for item in st.session_state.qa_items:
        lines.extend(
            [
                f"### {item.question}",
                f"- Who would ask: {item.who_would_ask}",
                f"- Danger level: {item.danger_level}",
                f"- Recommended answer: {item.recommended_answer}",
                f"- Bridging line: {item.bridging_line}",
                f"- Do not say: {', '.join(item.do_not_say)}",
                "",
            ]
        )
    lines.extend(["## Rewrite Suggestions"])
    for suggestion in st.session_state.rewrite_suggestions:
        lines.extend(
            [
                f"- Original: {suggestion.original_fragment}",
                f"  Suggested fix: {suggestion.suggested_fix}",
                f"  Why: {suggestion.why}",
            ]
        )
    lines.extend(
        [
            "",
            "## Overall Verdict",
            st.session_state.overall_verdict or "N/A",
            "",
            "## Limitations",
            "This briefing is an adversarial simulation, not legal, regulatory, financial, or crisis communications advice. Verify facts, claims, approvals, and jurisdiction-specific obligations before publication.",
        ]
    )
    return "\n".join(lines)


def persist_current_session(profile: BrandProfile) -> None:
    session = WarRoomSession(
        id=str(uuid4()),
        profile_id=profile.id,
        release_text=st.session_state.release_text,
        attacks=st.session_state.attacks,
        risks=st.session_state.risks,
        qa_items=st.session_state.qa_items,
        revised_release_notes=st.session_state.rewrite_suggestions,
        overall_verdict=st.session_state.overall_verdict,
        created_at=utc_now(),
        announcement_type=st.session_state.announcement_type,
        planned_channels=st.session_state.planned_channels,
        embargo_date=str(st.session_state.embargo_date or ""),
    )
    save_session(session)


def brand_profile_tab() -> None:
    profiles = load_profiles()
    if profiles:
        options = {f"{profile.company_name} · {profile.industry}": profile.id for profile in profiles}
        labels = list(options.keys())
        current_label = next((label for label, pid in options.items() if pid == st.session_state.profile_id), labels[0])
        selected = st.selectbox("Select profile", labels, index=labels.index(current_label))
        st.session_state.profile_id = options[selected]
    else:
        st.info("Create a brand profile to start.")

    st.divider()
    with st.form("profile_form"):
        st.subheader("Create or update profile")
        existing = selected_profile()
        company_name = st.text_input("Company name", value=existing.company_name if existing else "")
        industry = st.text_input("Industry", value=existing.industry if existing else "")
        market_geography = st.text_input("Market geography", value=existing.market_geography if existing else "")
        target_audience = st.text_area("Target audience", value=existing.target_audience if existing else "", height=90)
        positioning = st.text_area("Positioning", value=existing.positioning if existing else "", height=90)
        tone_of_voice = st.text_input("Tone of voice", value=existing.tone_of_voice if existing else "")
        known_sensitivities = st.text_area(
            "Known sensitivities (one per line)",
            value="\n".join(existing.known_sensitivities) if existing else "",
            height=90,
        )
        past_controversies = st.text_area(
            "Past controversies (optional, one per line)",
            value="\n".join(existing.past_controversies) if existing else "",
            height=90,
        )
        submitted = st.form_submit_button("Save profile", type="primary")

    if submitted:
        if not company_name.strip():
            st.error("Company name is required.")
            return
        profile = BrandProfile(
            company_name=company_name.strip(),
            industry=industry.strip(),
            market_geography=market_geography.strip(),
            target_audience=target_audience.strip(),
            positioning=positioning.strip(),
            tone_of_voice=tone_of_voice.strip(),
            known_sensitivities=[line.strip() for line in known_sensitivities.splitlines() if line.strip()],
            past_controversies=[line.strip() for line in past_controversies.splitlines() if line.strip()],
            id=existing.id if existing else str(uuid4()),
            created_at=existing.created_at if existing else utc_now(),
            updated_at=utc_now(),
        )
        save_profile(profile)
        st.session_state.profile_id = profile.id
        st.success("Profile saved.")
        st.rerun()


def draft_input_tab() -> None:
    st.session_state.announcement_type = st.selectbox(
        "Announcement type",
        ["product launch", "partnership", "crisis response", "funding", "other"],
        index=["product launch", "partnership", "crisis response", "funding", "other"].index(st.session_state.announcement_type),
    )
    st.session_state.planned_channels = st.text_input(
        "Planned channels",
        value=st.session_state.planned_channels,
        placeholder="Newswire, LinkedIn, X, email, website newsroom",
    )
    st.session_state.embargo_date = st.text_input(
        "Embargo date (optional)",
        value=str(st.session_state.embargo_date or ""),
        placeholder="YYYY-MM-DD or leave blank",
    )
    st.session_state.release_text = st.text_area(
        "Draft press release",
        value=st.session_state.release_text,
        height=420,
        placeholder="Paste the full draft announcement here.",
    )


def war_room_tab() -> None:
    profile = selected_profile()
    if profile is None:
        st.warning("Create or select a brand profile first.")
        return
    if not st.session_state.release_text.strip():
        st.warning("Paste a draft release in Draft Input first.")
        return

    if st.button("Run stress test", type="primary"):
        try:
            with st.spinner("Running adversarial agents..."):
                run_stress_test(profile)
            st.success("Stress test complete.")
        except Exception as exc:  # noqa: BLE001
            st.error(f"Stress test failed: {exc}")

    if st.session_state.attacks:
        for agent in ("journalist", "audience", "rival"):
            st.subheader(AGENT_LABELS[agent])
            for index, attack in enumerate(st.session_state.attacks):
                if attack.agent == agent:
                    attack_card(attack, index)

    st.divider()
    st.subheader("Custom attack")
    st.session_state.custom_attack_text = st.text_input(
        "Hostile question or angle",
        value=st.session_state.custom_attack_text,
        placeholder="Example: Are you hiding a price increase behind this launch?",
    )
    if st.button("Sharpen custom attack"):
        if not st.session_state.custom_attack_text.strip():
            st.warning("Type a hostile question or angle first.")
        else:
            try:
                client = LLMClient()
                system, user = prompts.custom_attack_prompt(profile, st.session_state.release_text, st.session_state.custom_attack_text)
                attack = Attack.from_dict(parse_json_object(client.generate_text(system, user)))
                st.session_state.attacks.append(attack)
                st.success("Custom attack added.")
            except Exception as exc:  # noqa: BLE001
                st.error(f"Custom attack failed: {exc}")


def risk_qa_tab() -> None:
    profile = selected_profile()
    if profile is None:
        st.warning("Create or select a brand profile first.")
        return
    if not st.session_state.attacks:
        st.warning("Run the stress test first.")
        return

    if st.button("Synthesize", type="primary"):
        try:
            with st.spinner("Synthesizing risk map and Q&A..."):
                synthesize(profile)
            persist_current_session(profile)
            st.success("Briefing generated and saved.")
        except Exception as exc:  # noqa: BLE001
            st.error(f"Synthesis failed: {exc}")

    if st.session_state.risks:
        st.subheader("Risk Map")
        risk_rows = [
            {
                "Risk": risk.risk_title,
                "Category": risk.category,
                "Severity": risk.severity,
                "Likelihood": risk.likelihood,
                "Recommended fix": risk.recommended_fix,
            }
            for risk in st.session_state.risks
        ]
        st.dataframe(pd.DataFrame(risk_rows), use_container_width=True, hide_index=True)

    if st.session_state.qa_items:
        st.subheader("Hardened Q&A")
        for item in st.session_state.qa_items:
            with st.expander(f"Severity {item.danger_level}: {item.question}"):
                st.write(f"**Who would ask:** {item.who_would_ask}")
                st.write(f"**Recommended answer:** {item.recommended_answer}")
                st.write(f"**Bridging line:** {item.bridging_line}")
                st.write("**Do not say:**")
                for phrase in item.do_not_say:
                    st.write(f"- {phrase}")

    if st.session_state.rewrite_suggestions:
        st.subheader("Rewrite Suggestions")
        for suggestion in st.session_state.rewrite_suggestions:
            with st.container(border=True):
                st.write(f"**Original:** {suggestion.original_fragment}")
                st.write(f"**Suggested fix:** {suggestion.suggested_fix}")
                st.caption(suggestion.why)

        st.download_button(
            "Download briefing (Markdown)",
            data=markdown_report(profile),
            file_name="pr-crisis-war-room-briefing.md",
            mime="text/markdown",
        )


def saved_sessions_tab() -> None:
    sessions = load_sessions()
    if not sessions:
        st.info("No saved sessions yet.")
        return

    for session in sessions:
        profile = get_profile(session.profile_id)
        title = f"{profile.company_name if profile else 'Unknown profile'} · {session.created_at}"
        with st.expander(title):
            st.caption(f"{session.announcement_type} · {session.planned_channels or 'No channels'}")
            st.write(session.release_text[:700] + ("..." if len(session.release_text) > 700 else ""))
            st.write(f"Attacks: {len(session.attacks)} · Risks: {len(session.risks)} · Q&A items: {len(session.qa_items)}")


def main() -> None:
    init_state()
    settings = get_settings()
    st.title("PR Crisis War Room")
    st.caption("Pre-publication stress testing for press releases and campaign announcements.")
    if settings.demo_mode:
        st.info("Demo mode is active. Set GEMINI_API_KEY in .env to use Gemini.")

    tabs = st.tabs(["Brand Profile", "Draft Input", "War Room", "Risk Map & Q&A", "Saved Sessions"])
    with tabs[0]:
        brand_profile_tab()
    with tabs[1]:
        draft_input_tab()
    with tabs[2]:
        war_room_tab()
    with tabs[3]:
        risk_qa_tab()
    with tabs[4]:
        saved_sessions_tab()


if __name__ == "__main__":
    main()
