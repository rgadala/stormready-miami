# PRD — StormReady Miami

## Problem
South Florida households — especially older adults, people on electric medical equipment, and Spanish- or Haitian Creole-speaking families — get generic, English-first hurricane advice and don't know which Miami-Dade programs apply to them.

## Personas
1. **Maria**, 68, Spanish-speaking, home oxygen, no car.
2. **Jean**, Haitian Creole-speaking father of two with a dog, lives in an evacuation zone.

## Goal
In under 60 seconds, give a household a personalized, plain-language (6th-grade reading level) hurricane plan and live alert in their language, and point them to the right county help.

## Research corrections to the draft
- **GitHub Models (`models.github.ai/inference`) was retired July 30, 2026** (docs.github.com). Live AI therefore uses **Groq** via the OpenAI Python SDK: `AI_BASE_URL=https://api.groq.com/openai/v1`, default `AI_MODEL=openai/gpt-oss-120b` (flagship production model; Haitian Creole quality is unverified), `AI_API_KEY` from `.env`. `timeout=20`.
- NWS alerts: `GET https://api.weather.gov/alerts/active?point={lat},{lon}` with `User-Agent: StormReadyMiami/0.1 (https://github.com/rgadala/stormready-miami)` and `Accept: application/geo+json`; `properties.instruction` may be null.
- NHC: `https://www.nhc.noaa.gov/CurrentStorms.json` returns `{"activeStorms": []}` when quiet.
- Verified Miami-Dade facts (see RESEARCH.md): EEAP hotline **305-513-7700** (TTY 305-468-5402), 311/305-468-5900 in EN/ES/HT, Storm Surge Planning Zones A–E, shelter medication refrigeration, pet-friendly center rules (proof of residency, rabies records, limit 4 pets).

## P0 (must work)
1. Sidebar: language (English/Spanish/Haitian Creole), ZIP dropdown limited to 5 sample ZIPs, needs checkboxes: older adult, young kids, pets, daily medications, oxygen/dialysis/electric medical equipment, mobility needs, no car.
2. "Get my plan" → sections: **Your risk, 72 hours before, 24 hours before, Medications & equipment, If you evacuate, Who to call**. 6th-grade reading level, in the chosen language.
3. Deterministic county tips, always shown when triggered (EEAP + 311 for medical/mobility/no car; pet-friendly centers for pets; refrigeration for medications; zone-order/last-resort guidance for all).
4. **Demo mode default ON**: pre-written plans for both personas in all 3 languages; works with no internet or key. Any AI failure (missing key, 429, timeout, error) falls back to Demo content.

## Feature 8 — Alerts + email (M3)
- Alerts by ZIP point from NWS (headers above), filtered to hurricane/tropical-storm/storm-surge event names from RESEARCH.md; null-safe fields.
- Active Atlantic storms from NHC CurrentStorms.json, or "No active storms right now."
- "Simulate hurricane warning" — realistic sample Miami-Dade Hurricane Warning (live alerts unlikely at end of season).
- AI (or Demo mode) turns the alert into a personalized message in the user's language.
- "Email me this alert" via Gmail SMTP (smtp.gmail.com:587, STARTTLS) using `SMTP_USER`/`SMTP_APP_PASSWORD` from `.env`; if unset, show preview + `mailto:` link. Never hard-code credentials.

## P1 (M4, if time)
- "Ask StormReady" chat: follow-up questions in any language, answered with household context.
- "Text this to my family": plan summary under 300 characters.

## Data
`sample_data.json`: 5 Miami-Dade ZIPs → storm surge zone, lat/lon, 1–2 example shelters, labelled **"SAMPLE DATA - not official"**. Footer on every page: "Always confirm with Miami-Dade Emergency Management or call 311."

## Tech
Python + Streamlit, single `app.py`, `requirements.txt`, `.env` via python-dotenv (`.env` gitignored; `.env.example` placeholders only). No secrets in code or git.

## Repo
Public GitHub repo `rgadala/stormready-miami`, working copy at `~/dev/stormready-miami` (pushes via GitHub connector — no local git credential).

## Acceptance
`pip install -r requirements.txt && streamlit run app.py` works; plan renders in all 3 languages; EEAP tip appears for oxygen/dialysis; pet tip appears for pets; simulated warning + email preview work offline.

## Open questions & defaults (chosen, no further waiting)
1. **Live AI provider** — GitHub Models retired → **Groq** (`https://api.groq.com/openai/v1`, `openai/gpt-oss-120b`, OpenAI SDK, timeout=20). Default.
2. **Default mode** — Demo mode ON by default; live AI used only when the key is present and the user enables it. Default.
3. **Model choice** — `openai/gpt-oss-120b` (Groq flagship production model; Haitian Creole requires human review); user can override via `AI_MODEL`. Default.
4. **Storm zone data** — 5 sample ZIPs with approximate zones, clearly labelled non-official. Default.
5. **Alert languages offline** — AI-generated alert messages fall back to pre-written templates in Demo mode. Default.
6. **Email destination** — user types the address in the app; sender creds from `.env`. Default.

## Out of scope
Real zone lookup, user accounts, actually sending SMS, Azure, deployment.
