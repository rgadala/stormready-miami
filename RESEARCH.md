# StormReady Miami — Technical & Domain Research

> Prepared for the StormReady Miami hackathon build. All findings below were verified against official documentation and live API endpoints on **November 30, 2026**.

---

## 1. Streamlit (Sidebar, Tabs, Chat UI, Session State, Local Run)

- **Running locally:** Run `streamlit run app.py` (or `python -m streamlit run app.py`). Streamlit starts a local server (default `http://localhost:8501`) and reruns the entire Python script from top to bottom on every widget interaction or file save.
  - Source: [Streamlit Basic Concepts](https://docs.streamlit.io/get-started/fundamentals/main-concepts)
- **Sidebar inputs (`st.sidebar`):** Supports both object notation (`st.sidebar.selectbox(...)`, `st.sidebar.checkbox(...)`) and context-manager `with st.sidebar:` notation. Note: `st.echo` only works with `with st.sidebar:`.
  - Source: [st.sidebar API Reference](https://docs.streamlit.io/develop/api-reference/layout/st.sidebar)
- **Tabs (`st.tabs`):** `tab1, tab2, tab3 = st.tabs([...])` creates multi-element tab containers populated via `with tab1:`. By default, all tab bodies execute on every rerun; optional `on_change="rerun"` enables lazy checking via `tab.open` when needed.
  - Source: [st.tabs API Reference](https://docs.streamlit.io/develop/api-reference/layout/st.tabs)
- **Chat UI (`st.chat_input` & `st.chat_message`):**
  - `st.chat_input(placeholder=...)` can be placed inline inside layout containers—including `st.tabs`, `st.columns`, `st.container`, or `st.sidebar`—making an "Ask StormReady" tab straightforward without layout hacks.
  - `st.chat_message("user")` / `st.chat_message("assistant")` renders styled message bubbles with default avatars (or emoji / `:material/icon_name:`). Do not nest `st.chat_message` containers.
  - Source: [st.chat_input API Reference](https://docs.streamlit.io/develop/api-reference/chat/st.chat_input), [st.chat_message API Reference](https://docs.streamlit.io/develop/api-reference/chat/st.chat_message), [Build a basic LLM chat app](https://docs.streamlit.io/develop/tutorials/chat-and-llm-apps/build-conversational-apps)
- **Session state (`st.session_state`):** Persists dictionary/attribute values across reruns per browser session (e.g., `if "messages" not in st.session_state: st.session_state.messages = []`). Every widget with a `key=` automatically syncs to `st.session_state[key]`. Note: button-like widgets (`st.button`, `st.download_button`) cannot have their state assigned directly via `st.session_state`.
  - Source: [st.session_state API Reference](https://docs.streamlit.io/develop/api-reference/caching-and-state/st.session_state)

---

## 2. GitHub Models & OpenAI Python SDK (Critical Finding)

- **CRITICAL FINDING — GitHub Models is Retired:** Official GitHub documentation confirms that **GitHub Models was fully retired as of July 30, 2026**. The playground, model catalog, inference API (`https://models.github.ai/inference`), and BYOK are no longer available to any customer. GitHub directs developers to **Azure AI Foundry** (or another OpenAI-compatible provider) for model inference.
  - Source: [GitHub Docs — GitHub Models](https://docs.github.com/en/github-models/use-github-models/prototyping-with-ai-models)
- **OpenAI Python SDK (`openai`):**
  - Supports any OpenAI-compatible provider simply by passing `base_url` and `api_key` to `OpenAI(base_url=..., api_key=..., timeout=20.0, max_retries=2)` and calling `client.chat.completions.create(model=..., messages=[...])` (the Chat Completions API is supported indefinitely across OpenAI and OpenAI-compatible gateways).
  - **Timeouts & Retries:** Default timeout is 10 minutes (far too long for an interactive Streamlit demo — explicitly set `timeout=20.0`). The SDK automatically retries transient errors (`408`, `409`, `429` Rate Limit, `5xx`, connection errors) twice by default with exponential backoff.
  - **Error Handling:** Catch `openai.RateLimitError` (HTTP `429`), `openai.AuthenticationError` (`401`), `openai.APITimeoutError`, `openai.APIConnectionError`, and `openai.APIStatusError` / `openai.OpenAIError`, and immediately fall back to **Demo Mode** with a clear, non-breaking UI notice so the demo never crashes.
  - **Recommended Hackathon Architecture:** Keep the OpenAI Python SDK and make the endpoint configurable via environment variables (`AI_API_KEY` / `OPENAI_API_KEY` / `GITHUB_TOKEN`, `AI_BASE_URL`, `AI_MODEL`), defaulting gracefully to Demo Mode whenever live inference fails or credentials are absent.
  - Sources: [openai/openai-python README](https://github.com/openai/openai-python), [GitHub Docs — GitHub Models Retirement](https://docs.github.com/en/github-models/use-github-models/prototyping-with-ai-models)

---

## 3. National Weather Service API (`api.weather.gov`)

- **Endpoint for Active Alerts by Point:**
  - `GET https://api.weather.gov/alerts/active?point={lat},{lon}`
  - Verified live on `2026-11-30` for Miami (`25.7617,-80.1918`): returns GeoJSON `FeatureCollection` with `features: []` when no alerts are active, plus `title` and `updated` (ISO-8601).
  - Source: [NWS API Web Service Documentation](https://www.weather.gov/documentation/services-web-api), live check: `https://api.weather.gov/alerts/active?point=25.7617,-80.1918`
- **Required `User-Agent` Header:**
  - Free, no API key required, but NWS **requires** a unique `User-Agent` header identifying the app and contact info (URL or email) to avoid blocks or rate-limit issues, e.g.:
    `User-Agent: StormReadyMiami/0.1 (https://github.com/rgadala/stormready-miami)`
  - Also recommend `Accept: application/geo+json` and an HTTP timeout (e.g., `timeout=10`).
  - Rate limits are generous for direct clients; if exceeded, NWS returns an error that typically clears within ~5 seconds.
  - Source: [NWS API Web Service Documentation](https://www.weather.gov/documentation/services-web-api)
- **Key Response Fields (inside each item in `features[i]["properties"]`):**
  - Verified against live active alert payload (`https://api.weather.gov/alerts/active?area=WA`):
    - `event` (str, e.g., `"Hurricane Warning"`, `"Flood Warning"`)
    - `headline` (str, human-readable summary with effective/expiry times and issuer)
    - `severity` (str, e.g., `"Extreme"`, `"Severe"`, `"Moderate"`, `"Minor"`, `"Unknown"`)
    - `urgency` (`"Immediate"`, `"Expected"`, etc.), `certainty`, `areaDesc`, `effective`, `expires`, `senderName`
    - `description` (detailed multi-line NWS text)
    - `instruction` (actionable safety guidance; may be `null` on some alerts, so handle `None` safely)
- **Official Hurricane / Tropical / Storm Surge Event Names (verified from `https://api.weather.gov/alerts/types`):**
  - `Hurricane Warning`
  - `Hurricane Watch`
  - `Tropical Storm Warning`
  - `Tropical Storm Watch`
  - `Storm Surge Warning`
  - `Storm Surge Watch`
  - `Extreme Wind Warning`
  - `Hurricane Force Wind Warning` / `Hurricane Force Wind Watch`
  - `Tropical Cyclone Local Statement`
  - (Related coastal/flood events also in the registry: `Coastal Flood Warning`, `Coastal Flood Watch`, `Flash Flood Warning`, `Flash Flood Watch`, `Evacuation Immediate`)
  - Source: [NWS Alert Event Types Registry](https://api.weather.gov/alerts/types)

---

## 4. National Hurricane Center (`CurrentStorms.json`)

- **URL:** `https://www.nhc.noaa.gov/CurrentStorms.json`
- **Behavior When No Storms Are Active (verified live on Nov 30, 2026 — last day of Atlantic hurricane season):**
  - Returns HTTP 200 with exact JSON:
    ```json
    {
      "activeStorms": []
    }
    ```
  - Source: Live fetch of [https://www.nhc.noaa.gov/CurrentStorms.json](https://www.nhc.noaa.gov/CurrentStorms.json) and [NHC GIS Data Portal](https://www.nhc.noaa.gov/gis/) (confirming "No current data" across Atlantic, Eastern Pacific, and Central Pacific).
- **Expected Fields When Active:**
  - Each object in `activeStorms` represents a cyclone across NHC/CPHC basins (filter Atlantic storms where `id` starts with `"al"` / `binNumber` starts with `"AT"`). Standard NHC fields include `id`, `binNumber`, `name`, `classification` (e.g., `HU`, `TS`, `TD`), `intensity` (knots), `pressure` (mb), `latitudeNumeric`, `longitudeNumeric`, `movementDir`, `movementSpeed`, `lastUpdate`, and `publicAdvisory` (`url`, `advNum`, `issuance`).
  - Because live structure can omit optional keys (e.g., missing `headline` or `publicAdvisory`), parse defensively with `.get(...)` and fall back cleanly to `"No active Atlantic storms right now."` when the filtered list is empty.

---

## 5. Email from Python (`smtplib` + Gmail App Password & Fallback)

- **Standard Library `smtplib` + `email.message.EmailMessage`:**
  - Use `smtplib.SMTP("smtp.gmail.com", 587, timeout=15)` inside a `with` context manager, call `server.ehlo()`, `server.starttls(context=ssl.create_default_context())`, `server.ehlo()`, `server.login(smtp_user, smtp_app_password)`, and `server.send_message(msg)` (which properly handles UTF-8 subjects and Spanish/Haitian Creole accents).
  - Catch `smtplib.SMTPAuthenticationError`, `smtplib.SMTPException`, and `OSError` / `TimeoutError`.
  - Source: [Python `smtplib` Documentation](https://docs.python.org/3/library/smtplib.html)
- **Gmail App Password Requirements:**
  - Requires **2-Step Verification** enabled on the Google Account; generates a 16-character passcode (`SMTP_APP_PASSWORD`) paired with `SMTP_USER`. Not available on some managed work/school accounts or accounts enrolled in Advanced Protection; passwords are revoked if the Google Account password changes.
  - Never hard-code credentials or commit `.env` files.
  - Source: [Google Account Help — Sign in with app passwords](https://support.google.com/accounts/answer/185833?hl=en)
- **No-Credentials Fallback:**
  - When `SMTP_USER` or `SMTP_APP_PASSWORD` is unset (or SMTP fails), render a clean email preview (`To`, `Subject`, formatted plain-text body) plus a URL-encoded `mailto:{to}?subject={...}&body={...}` link (using `urllib.parse.quote`) and a copyable text block so the feature works 100% offline.

---

## 6. Miami-Dade County Official Guidance (`miamidade.gov`)

All facts below were verified directly from official Miami-Dade County pages (note: Miami-Dade uses `service.page?Mduid_service=...` and `/initiative/weather-ready/...` URLs):

- **Emergency & Evacuation Assistance Program (EEAP):**
  - Free county service for Miami-Dade residents living at home (alone or with family) who need **specialized transportation**, **evacuation sheltering**, or a **post-disaster wellness call** because they:
    - are on **life-sustaining medical equipment that requires electricity**,
    - have medical needs or mobility limitations preventing independent evacuation (including homebound / bedbound / unable to walk to a bus pickup point with no one to drive them), or
    - need assistance with daily living activities.
  - **Important nuances verified on official page:**
    - Pre-registered residents get **priority** during an emergency (register *before* a storm).
    - Residents of nursing homes, assisted-living facilities, or group homes are **not** eligible (those facilities must maintain their own emergency plans).
    - A caregiver/companion is recommended to accompany the evacuee.
    - **Applications available in English, Spanish, and Haitian Creole** (plus online registration).
    - **Contacts:** EEAP Hotline for Registrants **`305-513-7700`**, TTY/TDD **`305-468-5402`**, email `eeap@miamidade.gov`, or call **311**.
  - Source: [Miami-Dade EEAP Service Page](https://www.miamidade.gov/global/service.page?Mduid_service=ser1470238193996672)

- **Storm Surge Planning Zones & Evacuation Orders:**
  - Five **Storm Surge Planning Zones: A, B, C, D, and E** (Zone A = greatest risk, Category 1+; Zone B = Cat 2+; Zone C = Cat 3+; Zone D = Cat 4+; Zone E = Cat 5). These measure **storm surge risk** (1.5+ ft), not general flood zones.
  - Two types of official notices: **Evacuation Recommendation** (extra time for mobility/flood-prone residents) and **Evacuation Order** (mandatory, issued by zone or partial zone depending on storm track and surge—*independent of category*).
  - **Official Disclaimer:** Residents of **mobile homes** and **people on electrically dependent life-sustaining medical equipment** should evacuate when **any** hurricane evacuation order is issued, regardless of their Storm Surge Planning Zone.
  - Open evacuation centers and emergency bus pickup locations are announced on **miamidade.gov**, via **311**, and in the county's **SAFE (Storm Aides For Everyone)** tool. Not every center opens for every storm.
  - Sources: [Miami-Dade Storm Surge](https://www.miamidade.gov/initiative/weather-ready/flooding/storm-surge.page), [Miami-Dade Emergency Evacuations](https://www.miamidade.gov/global/service.page?Mduid_service=ser1477583540306215), [Miami-Dade Hurricanes Hub](https://www.miamidade.gov/global/emergency/hurricane/home.page)

- **Evacuation Centers & What to Bring:**
  - Evacuation centers are a **shelter of last resort**—residents are encouraged to stay with family/friends inland in a non-evacuation area first.
  - Space is limited to **20 square feet per evacuee**; bring only essentials: sleeping bag/mat or folding chair, drinking water, snacks (meals like sandwiches/soups take time to set up), extra clothing, cash, personal hygiene items, infant/child care supplies (formula, diapers), comfort items, special items for older adults/disabilities, and **medications (refrigeration is available for prescription or emergency medication)**.
  - All centers meet ADA requirements, and **service animals are permitted at ALL evacuation centers**.
  - Emergency bus pickup sites operate during evacuations; riders can also take Miami-Dade Transit to a pickup site and notify the driver.
  - Source: [Miami-Dade Emergency Evacuations](https://www.miamidade.gov/global/service.page?Mduid_service=ser1477583540306215)

- **Pet-Friendly Evacuation Centers:**
  - Operated by Miami-Dade Animal Services for residents living in **evacuation zones, unsafe structures, or mobile homes/trailers**.
  - **No pre-registration required**; open locations are announced prior to the storm.
  - **What to bring / rules:**
    - **Proof of residency** in an evacuation zone (valid photo ID + recent utility bill showing address).
    - **Current medical & vaccination records** for each pet: **annual rabies vaccination** required for dogs and cats, plus a **visible Miami-Dade County dog license** for dogs.
    - **Pet supplies** (3-day supply of food, water — ½ gal/pet/day, meds, crate/carrier, bowls, leash/collar/muzzle, bedding, ID tags).
    - **Limit 4 pets per household**; at least one family member must remain at the center with the pet; a licensed vet examines pets upon arrival.
  - Source: [Miami-Dade Pet Preparedness During a Hurricane](https://www.miamidade.gov/global/emergency/hurricane/pet-preparedness.page)

- **311 Contact Center & County Emergency Numbers:**
  - Dial **311** or **`305-468-5900`** (outside Miami-Dade or on carriers that don't route 311). Hearing/speech disabilities: **711** (Florida Relay).
  - Live service in **English, Spanish, and Haitian Creole** (regular hours Mon–Fri 7 a.m.–7 p.m., Sat 8 a.m.–5 p.m.; extended during emergency activations).
  - Emergency Management main line: `305-468-5400`. Life-threatening emergencies: **911**.
  - Sources: [Miami-Dade 311 Contact Center](https://www.miamidade.gov/global/311.page), [Miami-Dade Emergency Management](https://www.miamidade.gov/global/emergency/home.page)

---

## 7. Plain-Language & Multilingual Emergency Messaging Best Practices (EN / ES / HT)

- **Plain Language Guidelines (PlainLanguage.gov / Digital.gov):**
  - Target **~6th-grade reading level**: short words, short sentences, short scannable sections with bullet lists.
  - Use **active voice** and **present tense** ("Pack your medicines" instead of "Medications should be packed").
  - Put the **most urgent action first** (lead with what to do now, then details and phone numbers).
  - Avoid jargon and hidden verbs; define technical terms like *Storm Surge* ("ocean water pushed onto land") and *Watch* vs. *Warning* ("Watch = possible in 48 hours; Warning = expected in 36 hours").
  - Source: [Digital.gov Plain Language — Writing for Understanding](https://digital.gov/guides/plain-language/writing/)
- **Crisis & Emergency Risk Communication (CDC CERC & Ready.gov):**
  - Follow core CERC principles: **be first, be right, be credible, express empathy, promote action, show respect**. Give concrete, doable steps rather than fear-inducing warnings.
  - Include **multiple alert channels** (NWS/WEA, Miami-Dade Alerts, 311) and remind residents to prefer **text messages over voice calls** after a storm when networks are congested.
  - **Multilingual quality (English, Spanish, Haitian Creole):**
    - Avoid literal word-for-word translation of English idioms; use natural, everyday South Florida Spanish (*aviso de huracán*, *marejada ciclónica*, *refugio*, *desalojar / evacuar*) and natural Haitian Creole (*avètisman siklòn*, *vag tanpèt / ond tanpèt*, *abri*, *evakye*, *medikaman*, *bèt kay*).
    - Keep official program names recognizable by pairing the translated name with the English acronym in parentheses — e.g., **Programa de Asistencia para Evacuación de Emergencia (EEAP)** and **Pwogram Èd pou Evakyasyon Ijans (EEAP)** — so residents recognize them when calling **311**.
  - Sources: [CDC CERC Program](https://emergency.cdc.gov/cerc/), [Ready.gov Hurricanes (EN)](https://www.ready.gov/hurricanes), [Ready.gov Huracanes (ES)](https://www.ready.gov/es/huracanes), [Ready.gov Siklòn yo (HT)](https://www.ready.gov/ht/hurricanes)

---

## 5-Line Summary: Key Learnings & Top Risks

1. **Critical Blocker — GitHub Models Retired:** Official GitHub Docs state GitHub Models (`models.github.ai/inference`) was retired on July 30, 2026; we must use an alternative OpenAI-SDK-compatible endpoint (e.g., OpenAI, Azure AI Foundry, or Gemini/OpenRouter) while keeping Demo Mode as default and automatic fallback.
2. **Live Weather APIs Verified & Quiet:** Both NWS (`api.weather.gov/alerts/active?point=lat,lon` with required `User-Agent`) and NHC (`CurrentStorms.json`, currently `{"activeStorms": []}`) work cleanly without keys, confirming the "Simulate hurricane warning" button is essential for today's demo.
3. **Verified Miami-Dade Details Strengthen Trust:** Official county pages confirm EEAP hotline `305-513-7700` (plus `311` / `305-468-5900`, applications in EN/ES/HT), Storm Surge Zones A–E with mandatory evacuation guidance for electric medical devices/mobile homes, 20 sq ft shelter space with prescription-med refrigeration, and pet-shelter rules (residency proof, annual rabies vaccine + dog license, limit 4 pets, no pre-registration).
4. **Streamlit & Email Patterns Are Low-Risk:** `st.tabs`, `st.sidebar`, `st.session_state`, and inline `st.chat_input` fit cleanly in a single `app.py`; `smtplib` + Gmail App Password needs 2FA and may be blocked on managed accounts, making the offline preview + `mailto:` fallback vital.
5. **Top Hackathon Risks:** (a) AI provider outage/missing key at demo time → mitigated by Demo Mode default + hard `20s` timeout + automatic fallback; (b) inaccurate Haitian Creole/Spanish idioms or county rules → mitigated by deterministic, hand-verified county guidance blocks in all 3 languages plus strict plain-language prompts.


## Groq implementation update

Working directory: `~/dev/stormready-miami`. OpenAI-compatible base URL: `https://api.groq.com/openai/v1` ([official compatibility docs](https://console.groq.com/docs/openai)). The [current models page](https://console.groq.com/docs/models) lists `openai/gpt-oss-120b` as its flagship production model and marks Llama 3.3 70B Enterprise. Default to `openai/gpt-oss-120b` for this free-key demo; override with AI_MODEL. Spanish and Haitian Creole quality has not been independently benchmarked here and needs native-speaker review. Use timeout=20 and max_retries=0 for immediate fallback; Azure is not used.
