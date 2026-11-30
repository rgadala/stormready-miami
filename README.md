# 🌀 StormReady Miami

Personalized, plain-language, multilingual hurricane readiness plans and live weather alerts for Miami-Dade County households.

**Who it helps:** older adults, people who use oxygen/dialysis or other electric medical equipment, families with young kids or pets, people without a car, and Spanish- or Haitian Creole-speaking households — anyone who needs to know, in under 60 seconds and in their own language, what to do and which Miami-Dade program applies to them.

## What it does
- Sidebar in **English / Español / Kreyòl Ayisyen**: language, ZIP (sample data), and household needs (older adult, kids, pets, medications, medical equipment, mobility, no car).
- **Get my plan** → six sections: Your risk, 72 hours before, 24 hours before, Medications & equipment, If you evacuate, Who to call — at a 6th-grade reading level, in your language.
- Deterministic, verified county guidance: EEAP (305-513-7700), 311, pet-friendly evacuation centers, medication refrigeration, zone-based evacuation orders.
- Live NWS alerts for your area, active Atlantic storms from the NHC, a simulated Hurricane Warning, and email delivery (Gmail SMTP).
- **Demo mode works fully offline with no API key**; live AI (Groq via the OpenAI SDK) enriches plans when configured.

## How to run
```bash
pip install -r requirements.txt
cp .env.example .env   # optional: add your own keys (never commit .env)
streamlit run app.py
```
Runs locally at http://localhost:8501.

## Configuration (`.env`, gitignored)
| Variable | Purpose |
|---|---|
| `AI_BASE_URL` | OpenAI-compatible endpoint (default: Groq `https://api.groq.com/openai/v1`) |
| `AI_MODEL` | default `llama-3.3-70b-versatile` |
| `AI_API_KEY` | your Groq API key |
| `SMTP_USER` / `SMTP_APP_PASSWORD` | Gmail address + app password for "Email me this alert" (falls back to preview + mailto link if unset) |

## Tests
```bash
python -m unittest discover -s tests
```

## Important disclaimers
- ZIP/zone/shelter data is **SAMPLE DATA — not official**.
- **Always confirm with Miami-Dade Emergency Management or call 311.**
- See `PRD.md` and `RESEARCH.md` for sources (NWS, NHC, miamidade.gov).

## Screenshots
*(placeholder — add screenshots here)*
