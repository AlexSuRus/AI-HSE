# PR Crisis War Room

Pre-publication stress testing for press releases and campaign announcements.

The app runs a draft release through adversarial agents:

- Hostile investigative journalist
- Skeptical target-audience persona
- Rival brand / social-media troll
- Risk synthesizer
- Q&A hardening and rewrite coach

## Setup

```bash
python3.10 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

Optional `.env`:

```bash
GEMINI_API_KEY=your_api_key_here
```

If `GEMINI_API_KEY` is missing, the app runs in deterministic demo mode. Demo outputs include `"is_demo_data": true` where applicable, and the full UI flow works offline.

## Run

```bash
streamlit run app.py
```

## Demo Flow

1. Open **Brand Profile** and create a profile with audience, positioning, tone, sensitivities, and any known controversies.
2. Open **Draft Input** and paste a press release. Add announcement type, planned channels, and optional embargo date.
3. Open **War Room** and click **Run stress test**. Review the grouped attack cards and deselect noisy items.
4. Use **Custom attack** during a live demo to sharpen an examiner's hostile question into a journalist-style attack.
5. Open **Risk Map & Q&A** and click **Synthesize**. Review the prioritized risk table, hardened Q&A, and rewrite suggestions.
6. Download the Markdown briefing or revisit generated work in **Saved Sessions**.

## Files

- `app.py` - Streamlit UI and session flow
- `models.py` - dataclasses with defensive `from_dict` / `to_dict`
- `prompts.py` - prompt builders
- `llm_client.py` - Gemini client, fallback chain, JSON parsing, demo responses
- `storage.py` - local JSON persistence in `data/`
- `config.py` - `.env` loading and demo-mode flag
