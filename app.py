"""StormReady Miami — personalized, plain-language multilingual hurricane plans.

Demo mode works fully offline; live AI (Groq via the OpenAI SDK) is optional
and every failure falls back to Demo content. See PRD.md.
"""
import json
import os
import smtplib
import ssl
import urllib.parse
from email.message import EmailMessage
from pathlib import Path

import requests
import streamlit as st
from dotenv import load_dotenv

load_dotenv()

HERE = Path(__file__).parent
DATA = json.loads((HERE / "sample_data.json").read_text(encoding="utf-8"))

LANGS = {"English": "en", "Español": "es", "Kreyòl Ayisyen": "ht"}
NEEDS = [
    "older_adult", "young_kids", "pets", "medications", "medical_equipment",
    "mobility", "no_car",
]

AI_BASE_URL = (os.getenv("AI_BASE_URL") or "https://api.groq.com/openai/v1")
AI_MODEL = (os.getenv("AI_MODEL") or "openai/gpt-oss-120b")
AI_API_KEY = os.getenv("AI_API_KEY", "")
SMTP_USER = os.getenv("SMTP_USER", "")
SMTP_APP_PASSWORD = os.getenv("SMTP_APP_PASSWORD", "")

NWS_USER_AGENT = "StormReadyMiami/0.1 (https://github.com/rgadala/stormready-miami)"
HURRICANE_EVENTS = {
    "Hurricane Warning", "Hurricane Watch", "Tropical Storm Warning",
    "Tropical Storm Watch", "Storm Surge Warning", "Storm Surge Watch",
    "Extreme Wind Warning", "Hurricane Force Wind Warning",
    "Hurricane Force Wind Watch", "Tropical Cyclone Local Statement",
    "Evacuation Immediate",
}

FOOTER = {
    "en": "Always confirm with Miami-Dade Emergency Management or call 311.",
    "es": "Confirme siempre con la Gerencia de Emergencias de Miami-Dade o llame al 311.",
    "ht": "Tout tan verifye ak Manadjman Ijans Miami-Dade oswa rele 311.",
}

UI = {
    "en": {
        "title": "StormReady Miami",
        "subtitle": "Your hurricane plan in under 60 seconds — plain language, your language.",
        "zip": "Your ZIP code (sample data)",
        "needs": "Your household needs",
        "needs_labels": {
            "older_adult": "Older adult (65+)",
            "young_kids": "Young kids",
            "pets": "Pets",
            "medications": "Daily medications",
            "medical_equipment": "Oxygen, dialysis or electric medical equipment",
            "mobility": "Mobility needs (walker, wheelchair)",
            "no_car": "No car / no way to drive",
        },
        "demo_plan": "Use the Demo plan (works offline, no AI key needed)",
        "live_ai": "Use live AI (Groq) to personalize my plan",
        "get_plan": "Get my plan",
        "your_risk": "Your risk",
        "hours72": "72 hours before",
        "hours24": "24 hours before",
        "meds": "Medications & equipment",
        "evacuate": "If you evacuate (what to bring)",
        "who": "Who to call",
        "county_tips": "Miami-Dade County help that applies to YOU",
        "sample_note": "SAMPLE DATA - not official",
        "zone_when": "If a hurricane threatens, Zone A and B residents are usually told to leave first. Check miamidade.gov or call 311 for the real order.",
        "error_zip": "Please pick a ZIP code.",
        "ai_fallback": "Live AI was unavailable, so this is the offline Demo plan.",
        "tab_plan": "My plan",
        "tab_alerts": "Alerts",
        "tab_chat": "Ask StormReady",
        "check_alerts": "Check alerts for my area",
        "no_alerts": "No hurricane-related alerts right now.",
        "no_storms": "No active storms right now.",
        "simulate": "Simulate hurricane warning",
        "simulated": "SIMULATED ALERT — for demo only, not a real warning",
        "personalize": "What this means for YOU",
        "email_me": "Email me this alert",
        "email_to": "Your email address",
        "email_sent": "Email sent!",
        "email_preview": "Email preview (no SMTP credentials set — showing preview and mailto link)",
        "family_text": "Text this to my family",
        "family_copy": "Copy this text and paste it into a message to your family:",
        "chat_placeholder": "Ask any question about your storm plan…",
        "chat_fallback": "(Demo mode) I can't reach the AI right now. Please call 311 for live help — Miami-Dade answers in English, Spanish and Haitian Creole.",
    },
    "es": {
        "title": "StormReady Miami",
        "subtitle": "Su plan de huracán en menos de 60 segundos — lenguaje sencillo, en su idioma.",
        "zip": "Su código postal (datos de muestra)",
        "needs": "Las necesidades de su hogar",
        "needs_labels": {
            "older_adult": "Adulto mayor (65+)",
            "young_kids": "Niños pequeños",
            "pets": "Mascotas",
            "medications": "Medicamentos diarios",
            "medical_equipment": "Oxígeno, diálisis o equipo médico eléctrico",
            "mobility": "Necesidades de movilidad (andador, silla de ruedas)",
            "no_car": "Sin carro / nadie que maneje",
        },
        "demo_plan": "Usar el plan de demostración (funciona sin internet y sin clave de IA)",
        "live_ai": "Usar IA en vivo (Groq) para personalizar mi plan",
        "get_plan": "Darme mi plan",
        "your_risk": "Su riesgo",
        "hours72": "72 horas antes",
        "hours24": "24 horas antes",
        "meds": "Medicamentos y equipo",
        "evacuate": "Si evacúa (qué llevar)",
        "who": "A quién llamar",
        "county_tips": "Ayuda del Condado Miami-Dade para USTED",
        "sample_note": "DATOS DE MUESTRA - no oficial",
        "zone_when": "Si amenaza un huracán, normalmente piden salir primero a las zonas A y B. Consulte miamidade.gov o llame al 311.",
        "error_zip": "Elija un código postal.",
        "ai_fallback": "La IA en vivo no estaba disponible, por eso este es el plan de demostración sin conexión.",
        "tab_plan": "Mi plan",
        "tab_alerts": "Alertas",
        "tab_chat": "Pregunte a StormReady",
        "check_alerts": "Ver alertas para mi área",
        "no_alerts": "No hay alertas de huracán en este momento.",
        "no_storms": "No hay tormentas activas en este momento.",
        "simulate": "Simular aviso de huracán",
        "simulated": "ALERTA SIMULADA — solo para demostración, no es un aviso real",
        "personalize": "Qué significa esto para USTED",
        "email_me": "Enviarme esta alerta por correo",
        "email_to": "Su correo electrónico",
        "email_sent": "¡Correo enviado!",
        "email_preview": "Vista previa del correo (sin credenciales SMTP — se muestra vista previa y enlace mailto)",
        "family_text": "Enviar este texto a mi familia",
        "family_copy": "Copie este texto y péguelo en un mensaje para su familia:",
        "chat_placeholder": "Haga cualquier pregunta sobre su plan…",
        "chat_fallback": "(Modo demo) No puedo conectar con la IA ahora. Llame al 311 para ayuda — Miami-Dade responde en inglés, español y criollo haitiano.",
    },
    "ht": {
        "title": "StormReady Miami",
        "subtitle": "Plan siklòn ou an annwen 60 segond — langaj senp, nan lang ou.",
        "zip": "Kòd postal ou (donn egzanp)",
        "needs": "Bez kay ou",
        "needs_labels": {
            "older_adult": "Granmoun (65+)",
            "young_kids": "Ti timoun",
            "pets": "Zannimo",
            "medications": "Medikaman chak jou",
            "medical_equipment": "Oksijèn, dyaliz oswa ekipman medikal elektrik",
            "mobility": "Bez deplase (mache, chèz woulan)",
            "no_car": "Pa gen machin / pa gen moun ki kondwi",
        },
        "demo_plan": "Sèvi ak plan demonstrasyon an (mache san entènèt, san kle IA)",
        "live_ai": "Sèvi ak IA dirèk (Groq) pou pèsonalize plan mwen",
        "get_plan": "Ban m plan mwen",
        "your_risk": "Risk ou",
        "hours72": "72 èdtan avan",
        "hours24": "24 èdtan avan",
        "meds": "Medikaman ak ekipman",
        "evacuate": "Si ou evakye (sa pou pote)",
        "who": "Ki moun pou rele",
        "county_tips": "Èd Konte Miami-Dade ki konsène OU",
        "sample_note": "DONN EGZANP - pa ofisyèl",
        "zone_when": "Si yon siklòn menase, yo mande zòn A ak B sitye anvan. Gade miamidade.gov oswa rele 311.",
        "error_zip": "Chwazi yon kòd postal.",
        "ai_fallback": "IA dirèk pa disponib, se poutèt sa se plan demonstrasyon an.",
        "tab_plan": "Plan mwen",
        "tab_alerts": "Alèt yo",
        "tab_chat": "Mande StormReady",
        "check_alerts": "Gade alèt pou zòn mwen",
        "no_alerts": "Pa gen alèt siklòn kounye a.",
        "no_storms": "Pa gen siklòn aktif kounye a.",
        "simulate": "Simile avètisman siklòn",
        "simulated": "ALÈT SIMILE — sèlman pou demonstrasyon, pa yon vrè avètisman",
        "personalize": "Sa sa vle di pou OU",
        "email_me": "Voye alèt sa a nan imèl mwen",
        "email_to": "Imèl ou",
        "email_sent": "Imèl voye!",
        "email_preview": "Aperçu imèl (pa gen enfòmasyon SMTP — nap monte aperèt ak lyen mailto)",
        "family_text": "Voye tèks sa a ba fanmi m",
        "family_copy": "Kopye tèks sa a epi kole l nan yon mesaj pou fanmi ou:",
        "chat_placeholder": "Mande nenpòt kesyon sou plan ou…",
        "chat_fallback": "(Mod demo) Mwen pa ka rive jwenn IA kounye a. Rele 311 pou èd — Miami-Dade reponn an angle, panyòl ak kreyòl ayisyen.",
    },
}

DEMO_PLANS = {
    "en": {
        "hours72": [
            "Fill water bottles and put car kits together.",
            "Charge phones, power banks, and any medical equipment batteries.",
            "Check your medications — refill anything you can now.",
            "If you may need county evacuation help, register for the Emergency and Evacuation Assistance Program today (305-513-7700).",
        ],
        "hours24": [
            "Put shutters or plywood on windows.",
            "Move loose items inside so they don't fly.",
            "Fill the car with gas if you have one.",
            "Put important papers, IDs, and medicine in one waterproof bag.",
        ],
        "meds": [
            "Pack all daily medications in their original bottles, plus a written list of doses.",
            "Evacuation centers can refrigerate prescription medications — tell staff when you arrive.",
            "For oxygen, dialysis or electric medical equipment: register for the Emergency and Evacuation Assistance Program now. Do not wait for the storm.",
        ],
        "evacuate": [
            "One bag per person with clothes for 3 days, water, snacks, and any needed items.",
            "Medications, medical equipment and chargers in a waterproof bag.",
            "Sleeping bag or blanket, pillow, small folding chair (space per person is limited, about 20 square feet).",
            "ID, insurance papers, cash, house keys.",
            "Phone chargers and battery packs — bring them charged.",
        ],
        "who": [
            "311 (or 305-468-5900) — Miami-Dade answers in English, Spanish and Haitian Creole.",
            "Emergency and Evacuation Assistance Program: 305-513-7700 (TTY 305-468-5402) — evacuation help for people with medical or mobility needs and no ride.",
            "In a life-threatening emergency: 911.",
        ],
    },
    "es": {
        "hours72": [
            "Llene botellas de agua y prepare kits para el carro.",
            "Cargue teléfonos, baterías portátiles y las baterías del equipo médico.",
            "Revise sus medicamentos — renueve ahora lo que pueda.",
            "Si necesita ayuda del condado para evacuar, regístrese hoy en el Programa de Emergencia y Asistencia de Evacuación (305-513-7700).",
        ],
        "hours24": [
            "Coloque contraventanas o madera contrachapada en las ventanas.",
            "Mueva adentro los objetos sueltos para que no vuelen.",
            "Llene el tanque de gasolina si tiene carro.",
            "Guarde papeles importantes, identificaciones y medicamentos en una bolsa impermeable.",
        ],
        "meds": [
            "Empaque todos los medicamentos diarios en sus frascos originales, con una lista escrita de las dosis.",
            "Los centros de evacuación pueden refrigerar medicamentos con receta — avise al personal cuando llegue.",
            "Oxígeno, diálisis o equipo médico eléctrico: regístrese ahora en el Programa de Emergencia y Asistencia de Evacuación. No espere a la tormenta.",
        ],
        "evacuate": [
            "Una bolsa por persona con ropa para 3 días, agua, snacks y lo necesario.",
            "Medicamentos, equipo médico y cargadores en bolsa impermeable.",
            "Saco de dormir o manta, almohada, silla plegible (el espacio por persona es limitado, unos 20 pies cuadrados).",
            "Identificación, papeles de seguro, efectivo, llaves de la casa.",
            "Cargadores y baterías portátiles — llévelos cargados.",
        ],
        "who": [
            "311 (o 305-468-5900) — Miami-Dade responde en inglés, español y criollo haitiano.",
            "Programa de Emergencia y Asistencia de Evacuación: 305-513-7700 (TTY 305-468-5402) — ayuda para evacuar con necesidades médicas o de movilidad y sin transporte.",
            "En una emergencia que amenaza la vida: 911.",
        ],
    },
    "ht": {
        "hours72": [
            "Anpil dlo nan boutèy, prepare kit pou machin ou.",
            "Chaje telefòn, batri pòtab, ak batri ekipman medikal.",
            "Verifye medikaman ou — renouvle sa ou ka renouvle kounye a.",
            "Si w bez èd konte a pou evakye, enskri jodi nan Pwogram Èd Evakuyasyon (305-513-7700).",
        ],
        "hours24": [
            "Mete blat ak bwa sou fenèt yo.",
            "Pote bagay ki pa fiks anndan pou yo pa vole.",
            "Mete gaz nan machin ou si w gen yon sèl.",
            "Mete papye enpòtan, idantite, ak medikaman nan yon sèkèt ki pa santi dlo.",
        ],
        "meds": [
            "Pakete tout medikaman chak jou nan boutèy orijinal yo, ak yon lis dòz ekri.",
            "Santr evakuyasyon ka kenbe medikaman ki bezwen frigedè — di staf a lè w rive.",
            "Oksijèn, dyaliz oswa ekipman medikal elektrik: enskri kounye a nan Pwogram Èd Evakuyasyon. Pa tann siklòn nan.",
        ],
        "evacuate": [
            "Yon sèkèt pa moun ak rad pou 3 jou, dlo, manje, ak sa w bezwen.",
            "Medikaman, ekipman medikal ak chajè nan yon sèkèt ki pa santi dlo.",
            "Kouvèti oswa blakèt, kousin, ti chèz pliyan (espas pa moun limite, apeprè 20 pye kare).",
            "Idantifikasyon, papye asirans, lajan kach, kle kay.",
            "Chajè ak batri pòtab — pote yo chaje.",
        ],
        "who": [
            "311 (oswa 305-468-5900) — Miami-Dade reponn an angle, panyòl ak kreyòl ayisyen.",
            "Pwogram Èd Evakuyasyon: 305-513-7700 (TTY 305-468-5402) — èd pou evakye si w gen bez medikal oswa mobilite epi pa gen transport.",
            "Nan yon ijans ki menase lavi: rele 911.",
        ],
    },
}

PERSONAS = {
    "en": {
        "maria": "Maria (demo persona): 68, Spanish-speaking, home oxygen, no car",
        "jean": "Jean (demo persona): Haitian Creole-speaking dad, two kids, a dog, evacuation zone",
    },
    "es": {
        "maria": "María (persona demo): 68, habla español, oxígeno en casa, sin carro",
        "jean": "Jean (persona demo): padre que habla kreyòl, dos hijos, un perro, zona de evacuación",
    },
    "ht": {
        "maria": "Maria (pèsona demo): 68, pale panyòl, oksijèn lakay, pa gen machin",
        "jean": "Jean (pèsona demo): papa ki pale kreyòl, de timoun, yon chen, zòn evakuyasyon",
    },
}

PERSONA_SETTINGS = {
    "maria": ("es", "33139", ["older_adult", "medications", "medical_equipment", "no_car"]),
    "jean": ("ht", "33141", ["young_kids", "pets"]),
}

SIMULATED_WARNING = {
    "simulated": True,
    "event": "Hurricane Warning",
    "headline": "Hurricane Warning issued for Miami-Dade County coastal areas as Hurricane Esperanza approaches",
    "severity": "Extreme",
    "urgency": "Immediate",
    "areaDesc": "Miami-Dade County, FL",
    "description": "A Hurricane Warning means hurricane conditions are expected within 36 hours. Sustained winds of 85 mph with higher gusts are forecast for Miami-Dade County. Life-threatening storm surge of 4 to 7 feet is expected in Zones A and B. Complete all preparations now.",
    "instruction": "If you are in an evacuation zone, leave now if it is safe. Do not wait. Emergency services may not be able to reach you during the storm.",
    "senderName": "National Weather Service Miami FL (SIMULATED)",
}


def county_tips(needs, lang):
    """Deterministic, verified Miami-Dade tips. Always shown when triggered,
    regardless of AI availability (see PRD.md section P0.3)."""
    t = {
        "en": {
            "eeap": "You may qualify for the **Emergency & Evacuation Assistance Program (EEAP)** — evacuation and shelter help for people with medical, mobility or transportation needs. Register BEFORE the storm: **305-513-7700** (TTY 305-468-5402), or call **311** (English / Spanish / Haitian Creole).",
            "pets": "You can bring pets to a **pet-friendly evacuation center** (for residents of evacuation areas, unsafe structures or mobile homes). Bring **proof of residency** and **pet vaccination records (rabies)**. Max 4 pets, no pre-registration.",
            "meds": "Bring your medications. Evacuation centers **can refrigerate prescription medications** — tell staff when you arrive.",
            "always": "Evacuation orders are issued **by zone**. Open centers are announced on miamidade.gov and 311. Centers are a **last resort** — stay with family or friends if you can. Bring charged phones and battery packs.",
        },
        "es": {
            "eeap": "Usted puede calificar para el **Programa de Emergencia y Asistencia de Evacuación (EEAP)** — ayuda para evacuar y albergue para personas con necesidades médicas, de movilidad o transporte. Regístrese ANTES de la tormenta: **305-513-7700** (TTY 305-468-5402), o llame al **311** (inglés / español / criollo haitiano).",
            "pets": "Puede llevar mascotas a un **centro de evacuación que acepta mascotas** (para residentes de zonas de evacuación, estructuras inseguras o viviendas móviles). Traiga **prueba de residencia** y **registros de vacunación de la mascota (rabia)**. Máximo 4 mascotas, sin registro previo.",
            "meds": "Lleve sus medicamentos. Los centros de evacuación **pueden refrigerar medicamentos con receta** — avise al personal al llegar.",
            "always": "Las órdenes de evacuación se emiten **por zona**. Los centros abiertos se anuncian en miamidade.gov y 311. Los centros son un **último recurso** — quédese con familia o amigos si puede. Lleve teléfonos cargados y baterías portátiles.",
        },
        "ht": {
            "eeap": "Ou ka kalifye pou **Pwogram Èd Evakuyasyon (EEAP)** — èd pou evakye ak abri pou moun ki gen bez medikal, mobilite oswa transport. Enskri AVAN siklòn nan: **305-513-7700** (TTY 305-468-5402), oswa rele **311** (angle / panyòl / kreyòl).",
            "pets": "Ou ka pote zannimo nan yon **santr evakuyasyon ki aksepte zannimo** (pou rezidan zòn evakuyasyon, estrikti ki pa sir, oswa kay mobil). Pote **pwov rezidans** ak **dosye vaksen zannimo a (rabi)**. Maks 4 zannimo, pa gen enskripsyon davans.",
            "meds": "Pote medikaman ou. Santr evakuyasyon **ka kenbe medikaman ak rèse nan frigedè** — di staf a lè w rive.",
            "always": "Lòd evakuyasyon yo bay **pa zòn**. Santr ki louvri yo anonse sou miamidade.gov ak 311. Santr se **dènye opsyon** — rete ak fanmi oswa zanmi si ou ka. Pote telefòn chaje ak batri pòtab.",
        },
    }
    tips = [t[lang]["always"]]
    if {"medical_equipment", "mobility", "no_car"} & set(needs):
        tips.append(t[lang]["eeap"])
    if "pets" in needs:
        tips.append(t[lang]["pets"])
    if "medications" in needs:
        tips.append(t[lang]["meds"])
    return tips


def risk_text(zip_code, lang):
    z = DATA["zips"][zip_code]
    risk = {
        "en": f"{z['city']} — Zone {z['zone']}. {UI['en']['zone_when']}",
        "es": f"{z['city']} — Zona {z['zone']}. {UI['es']['zone_when']}",
        "ht": f"{z['city']} — Zòn {z['zone']}. {UI['ht']['zone_when']}",
    }
    return risk[lang], "; ".join(z["shelters"])


def build_demo_plan(zip_code, needs, lang):
    """Offline, deterministic plan used in Demo mode and as the AI fallback."""
    risk, shelters = risk_text(zip_code, lang)
    plan = DEMO_PLANS[lang]
    shelter_label = {
        "en": f"Example shelters ({UI['en']['sample_note']}): {shelters}",
        "es": f"Refugios de ejemplo ({UI['es']['sample_note']}): {shelters}",
        "ht": f"Abri egzanp ({UI['ht']['sample_note']}): {shelters}",
    }[lang]
    hours72 = list(plan["hours72"])
    evacuate = list(plan["evacuate"])
    if "pets" in needs:
        evacuate.append({
            "en": "For pets: carrier or leash, 3 days of food and water, proof of residency, and current rabies vaccination records.",
            "es": "Para mascotas: transportadora o correa, comida y agua para 3 días, prueba de residencia y registros de vacuna contra la rabia.",
            "ht": "Pou zannimo: kaj oswa kòd, manje ak dlo pou 3 jou, prèv rezidans, ak dosye vaksen rabi ki ajou.",
        }[lang])
    if "young_kids" in needs:
        evacuate.append({
            "en": "For young kids: diapers, formula, snacks, comfort toy, and copies of medical/school records.",
            "es": "Para niños pequeños: pañales, fórmula, meriendas, un juguete favorito y copias de registros médicos.",
            "ht": "Pou ti timoun: kouchèt, lèt, ti manje, yon jwèt yo renmen, ak kopi dosye medikal.",
        }[lang])
    if "older_adult" in needs:
        hours72.append({
            "en": "Share your plan and backup phone numbers with a family member, neighbor, or caregiver.",
            "es": "Comparta su plan y números de contacto con un familiar, vecino o cuidador.",
            "ht": "Pataje plan ou ak nimewo kontak ak yon manm fanmi, vwazen, oswa moun k ap ede ou.",
        }[lang])
    return {
        "your_risk": [risk, shelter_label],
        "hours72": hours72,
        "hours24": list(plan["hours24"]),
        "meds": list(plan["meds"]) if ({"medications", "medical_equipment"} & set(needs)) else [],
        "evacuate": evacuate,
        "who": list(plan["who"]),
    }


LANG_NAMES = {"en": "English", "es": "Spanish", "ht": "Haitian Creole"}


def ai_available():
    return bool(AI_API_KEY and AI_BASE_URL and AI_MODEL)


def ai_chat(messages):
    """One OpenAI-compatible chat call (Groq by default). Raises on any error."""
    from openai import OpenAI

    client = OpenAI(base_url=AI_BASE_URL, api_key=AI_API_KEY, timeout=20.0, max_retries=0)
    resp = client.chat.completions.create(model=AI_MODEL, messages=messages, temperature=0.3)
    return resp.choices[0].message.content.strip()


def household_context(zip_code, needs, lang):
    z = DATA["zips"][zip_code]
    labels = UI["en"]["needs_labels"]
    return (f"Household: ZIP {zip_code} ({z['city']}), sample storm surge zone {z['zone']}. "
            f"Needs: {', '.join(labels[n] for n in needs) or 'none'}. "
            f"Write ONLY in {LANG_NAMES[lang]}.")


def generate_plan_with_ai(zip_code, needs, lang):
    """Personalized plan from live AI. Returns None on ANY failure (missing key,
    429, timeout, error) so callers can fall back to Demo mode."""
    if not ai_available():
        return None
    sections = ["your_risk", "hours72", "hours24", "meds", "evacuate", "who"]
    prompt = (
        "You write hurricane readiness plans for Miami-Dade County households at a "
        "6th-grade reading level: short sentences, simple words, active voice, bullets. "
        + household_context(zip_code, needs, lang) +
        " Return ONLY a JSON object with keys your_risk, hours72, hours24, meds, "
        "evacuate, who — each an array of 3-5 short plain-language bullet strings "
        "(empty array for meds if no medication or medical-equipment need). "
        "Do not invent evacuation orders or open shelters. ZIP zone is SAMPLE, not official. "
        "Verified county guidance: " + json.dumps(county_tips(needs, lang)) +
        " Include 305-513-7700 (EEAP) and 311 in the who section."
    )
    try:
        text = ai_chat([{"role": "user", "content": prompt}])
        plan = json.loads(text[text.index("{"):text.rindex("}") + 1])
        if not all(k in plan for k in sections):
            return None
        for k in sections:
            if not isinstance(plan[k], list) or not all(isinstance(x, str) for x in plan[k]):
                return None
        if not ({"medications", "medical_equipment"} & set(needs)):
            plan["meds"] = plan.get("meds") or []
        return plan
    except Exception:
        return None


# --- Alerts (M3) ---

def fetch_nws_alerts(lat, lon):
    """Active NWS alerts for a point, filtered to hurricane-related events.
    Returns (list, error); instruction may be None — kept null-safe."""
    url = f"https://api.weather.gov/alerts/active?point={lat},{lon}"
    try:
        r = requests.get(url, headers={
            "User-Agent": NWS_USER_AGENT, "Accept": "application/geo+json",
        }, timeout=10)
        r.raise_for_status()
        props = [f.get("properties", {}) for f in r.json().get("features", [])]
        return [p for p in props if p.get("event") in HURRICANE_EVENTS], None
    except Exception as e:
        return [], str(e)


def fetch_nhc_storms():
    """Active Atlantic tropical cyclones from NHC. Defensive parsing."""
    try:
        r = requests.get("https://www.nhc.noaa.gov/CurrentStorms.json", timeout=10)
        r.raise_for_status()
        storms = r.json().get("activeStorms", [])
        atlantic = [s for s in storms
                    if str(s.get("id", "")).startswith("al")
                    or str(s.get("binNumber", "")).startswith("AT")]
        return atlantic, None
    except Exception as e:
        return [], str(e)


DEMO_ALERT_MSG = {
    "en": ("Hurricane Warning for your area. If you are in an evacuation zone, leave now if "
           "it is safe. Bring medications, IDs, water and chargers. If you need evacuation "
           "help, call the county now: 305-513-7700, or 311. In an emergency, call 911."),
    "es": ("Aviso de huracán para su zona. Si está en una zona de evacuación, salga ahora si "
           "es seguro. Lleve medicamentos, identificaciones, agua y cargadores. Si necesita "
           "ayuda para evacuar, llame al condado ahora: 305-513-7700 o 311. En una "
           "emergencia, llame al 911."),
    "ht": ("Avètisman siklòn pou zòn ou. Si ou nan yon zòn evakuyasyon, sitye kounye a si li "
           "sir. Pote medikaman, idantite, dlo ak chajè. Si w bez èd pou evakye, rele konte a "
           "kounye a: 305-513-7700 oswa 311. Nan yon ijans, rele 911."),
}


def personalize_alert(alert, needs, lang, zip_code, use_ai=False):
    """Turn an NWS alert into a personalized plain-language message.
    Falls back to a Demo template whenever AI is disabled, unavailable, or fails."""
    if use_ai and ai_available():
        try:
            text = ai_chat([
                {"role": "system", "content":
                    "You turn National Weather Service alerts into short, urgent, "
                    "plain-language, 6th-grade reading-level messages for one household. "
                    "Most important action first. Never invent facts beyond the alert."},
                {"role": "user", "content":
                    f"{household_context(zip_code, needs, lang)}\nAlert:\n"
                    f"event: {alert.get('event')}\nheadline: {alert.get('headline')}\n"
                    f"severity: {alert.get('severity')}\n"
                    f"description: {alert.get('description')}\n"
                    f"instruction: {alert.get('instruction')}\n"
                    f"Write 4-6 short sentences, only in {LANG_NAMES[lang]}."},
            ])
            return text
        except Exception:
            pass
    contact = {"en": "Evacuation help: 305-513-7700 / 311.", "es": "Ayuda para evacuar: 305-513-7700 / 311.", "ht": "Èd pou evakye: 305-513-7700 / 311."}[lang]
    return f"{alert.get('event', '')} — {alert.get('headline') or ''}\n\n{contact}\n" + "\n".join(county_tips(needs, lang))


def send_email(to, subject, body):
    """Gmail SMTP with STARTTLS. Returns (ok, error)."""
    msg = EmailMessage()
    msg["Subject"] = subject
    msg["From"] = SMTP_USER
    msg["To"] = to
    msg.set_content(body)
    try:
        with smtplib.SMTP("smtp.gmail.com", 587, timeout=15) as server:
            server.ehlo()
            server.starttls(context=ssl.create_default_context())
            server.ehlo()
            server.login(SMTP_USER, SMTP_APP_PASSWORD)
            server.send_message(msg)
        return True, None
    except Exception as e:
        return False, str(e)


def smtp_configured():
    return bool(SMTP_USER and SMTP_APP_PASSWORD)


def mailto_link(to, subject, body):
    return f"mailto:{to}?{urllib.parse.urlencode({'subject': subject, 'body': body})}"


# --- P1 helpers (M4) ---

def family_summary(zip_code, lang, alert=None):
    """Under-300-character plan/alert summary for texting to family."""
    z = DATA["zips"][zip_code]
    t = {
        "en": (f"Storm plan ({z['city']}, Zone {z['zone']}): charge phones, pack meds/IDs, "
               f"water 3 days. If we must evacuate, county help: 305-513-7700 / 311. "
               f"Confirm zone at miamidade.gov."),
        "es": (f"Plan de tormenta ({z['city']}, Zona {z['zone']}): cargar teléfonos, "
               f"empacar medicamentos/IDs, agua 3 días. Si hay que evacuar: 305-513-7700 / 311. "
               f"Confirmar zona en miamidade.gov."),
        "ht": (f"Plan siklòn ({z['city']}, Zòn {z['zone']}): chaje telefòn, pake medikaman/ID, "
               f"dlo 3 jou. Si pou evakye: 305-513-7700 / 311. Verifye zòn sou miamidade.gov."),
    }
    s = t[lang]
    if alert:
        s = f"{alert.get('event')}: {alert.get('headline', '')[:120]} — {s}"
    return s[:299]


def render_plan(plan, t):
    sec = st.tabs([t["your_risk"], t["hours72"], t["hours24"], t["meds"], t["evacuate"], t["who"]])
    keys = ["your_risk", "hours72", "hours24", "meds", "evacuate", "who"]
    for tab, k in zip(sec, keys):
        with tab:
            if not plan[k]:
                st.info("—")
            for line in plan[k]:
                st.markdown(f"- {line}")


def render_alert(a, t, lang, needs, zip_code, use_ai=False):
    import hashlib
    alert_key = hashlib.sha256(json.dumps([a, lang, needs, zip_code, use_ai], sort_keys=True).encode()).hexdigest()[:16]
    st.markdown(f"### {a.get('event')}")
    st.markdown(f"**{a.get('headline')}**")
    st.caption(f"{a.get('areaDesc')} · severity: {a.get('severity')} · {a.get('senderName')}")
    if a.get("description"):
        with st.expander("Details"):
            st.write(a["description"])
    instruction = a.get("instruction")
    if instruction:
        st.info(instruction)
    if st.session_state.get(f"alert_msg_{alert_key}") is None:
        with st.spinner(t["personalize"]):
            st.session_state[f"alert_msg_{alert_key}"] = personalize_alert(
                a, needs, lang, zip_code, use_ai=use_ai
            )
    st.markdown(f"**{t['personalize']}:**")
    st.success(st.session_state[f"alert_msg_{alert_key}"])

    if st.button(t["email_me"], key=f"email_{alert_key}"):
        st.session_state[f"show_email_{alert_key}"] = True
    if st.session_state.get(f"show_email_{alert_key}"):
        to = st.text_input(t["email_to"], key=f"to_{alert_key}")
        subject = ("[SIMULATED DEMO] " if a.get("simulated") else "") + f"StormReady Miami: {a.get('event')} — {a.get('areaDesc')}"
        body = (f"{a.get('event')} — {a.get('headline')}\n\n"
                f"{st.session_state[f'alert_msg_{alert_key}']}\n\n"
                f"{FOOTER[lang]}")
        if to:
            if smtp_configured():
                st.code(body)
                if st.button("Confirm send email", key=f"send_{alert_key}"):
                    ok, err = send_email(to, subject, body)
                    if ok:
                        st.success(t["email_sent"])
                    else:
                        st.warning(t["email_preview"])
                        st.markdown(f"[✉️ {t['email_me']}]({mailto_link(to, subject, body)})")
                        st.caption("Email unavailable; use the preview instead.")
            else:
                st.caption(t["email_preview"])
                st.code(body)
                st.markdown(f"[✉️ {t['email_me']}]({mailto_link(to, subject, body)})")


def apply_persona_preset(persona_key):
    """Apply a demo persona's language, ZIP, and needs to Streamlit session state."""
    lang_code, zip_code, pneeds = PERSONA_SETTINGS[persona_key]
    lang_name = next(name for name, code in LANGS.items() if code == lang_code)
    st.session_state["lang_name"] = lang_name
    st.session_state["zip_code"] = zip_code
    for n in NEEDS:
        st.session_state[f"need_{n}"] = n in pneeds
    st.session_state["active_persona"] = persona_key
    st.session_state["generate"] = True


def main():
    st.set_page_config(page_title="StormReady Miami", page_icon="🌀", layout="centered")
    st.sidebar.caption("Demo personas")
    col_m, col_j = st.sidebar.columns(2)
    if col_m.button("Maria (ES)", key="preset_maria"):
        apply_persona_preset("maria")
    if col_j.button("Jean (HT)", key="preset_jean"):
        apply_persona_preset("jean")

    lang_name = st.sidebar.selectbox("Language / Idioma / Lang", list(LANGS), key="lang_name")
    lang = LANGS[lang_name]
    t = UI[lang]

    st.title("🌀 " + t["title"])
    st.caption(t["subtitle"])
    st.caption(f"⚠️ {t['sample_note']} — {FOOTER[lang]}")

    zips = list(DATA["zips"])
    zip_code = st.sidebar.selectbox(t["zip"], zips, key="zip_code",
        format_func=lambda z: f"{z} — {DATA['zips'][z]['city']} (Zone {DATA['zips'][z]['zone']})")

    st.sidebar.subheader(t["needs"])
    needs = [n for n in NEEDS if st.sidebar.checkbox(t["needs_labels"][n], key=f"need_{n}")]

    use_demo = st.sidebar.checkbox(t["demo_plan"], value=True, key="demo_mode")
    use_ai = not use_demo

    tab_plan, tab_alerts, tab_chat = st.tabs([t["tab_plan"], t["tab_alerts"], t["tab_chat"]])

    # --- Plan tab ---
    with tab_plan:
        if st.button(t["get_plan"], type="primary"):
            st.session_state["generate"] = True
        if st.session_state.get("generate"):
            st.subheader(t["county_tips"])
            for tip in county_tips(needs, lang):
                st.markdown(f"- {tip}")

            plan = None
            if use_ai:
                plan = generate_plan_with_ai(zip_code, needs, lang)
            if plan is None:
                if use_ai:
                    st.info(t["ai_fallback"])
                plan = build_demo_plan(zip_code, needs, lang)
            render_plan(plan, t)

            if st.button(t["family_text"]):
                st.caption(t["family_copy"])
                st.code(family_summary(zip_code, lang))

    # --- Alerts tab ---
    with tab_alerts:
        z = DATA["zips"][zip_code]
        if st.button(t["check_alerts"], key="check_alerts"):
            st.session_state["weather"] = (zip_code, fetch_nws_alerts(z["lat"], z["lon"]), fetch_nhc_storms())
        weather = st.session_state.get("weather")
        if weather and weather[0] == zip_code:
            _, (alerts, err), (storms, storm_err) = weather
            if err:
                st.warning("Weather service unavailable. Try again or call 311.")
            elif not alerts:
                st.info(t["no_alerts"])
            for a in alerts:
                render_alert(a, t, lang, needs, zip_code, use_ai=use_ai)
            if storm_err:
                st.warning("Storm data unavailable. Check nhc.noaa.gov.")
            elif not storms:
                st.info(t["no_storms"])
            for storm in storms:
                st.write(f"{storm.get('name', 'Storm')} — {storm.get('classification', '')} {storm.get('intensity', '')} kt")

        if st.button(t["simulate"], key="simulate"):
            st.session_state["simulated"] = True
        if st.session_state.get("simulated"):
            st.warning(t["simulated"])
            render_alert(SIMULATED_WARNING, t, lang, needs, zip_code, use_ai=use_ai)

    # --- Ask StormReady tab ---
    with tab_chat:
        st.caption(FOOTER[lang])
        if "messages" not in st.session_state:
            st.session_state["messages"] = []
        for m in st.session_state["messages"]:
            with st.chat_message(m["role"]):
                st.markdown(m["content"])
        q = st.chat_input(t["chat_placeholder"])
        if q:
            st.session_state["messages"].append({"role": "user", "content": q})
            with st.chat_message("user"):
                st.markdown(q)
            answer = None
            if use_ai and ai_available():
                try:
                    answer = ai_chat([
                        {"role": "system", "content":
                            "You are StormReady Miami, a hurricane readiness helper for "
                            "Miami-Dade County. Answer ONLY in the language of the user's "
                            "question, at a 6th-grade reading level, short and practical. "
                            "For county programs, give real numbers: EEAP 305-513-7700, "
                            "311 (EN/ES/HT), 911 for emergencies. Say you are not official "
                            "and to confirm with Miami-Dade Emergency Management."},
                        {"role": "user", "content":
                            household_context(zip_code, needs, lang) + "\nQuestion: " + q},
                    ])
                except Exception:
                    answer = None
            if answer is None:
                answer = t["chat_fallback"]
            st.session_state["messages"].append({"role": "assistant", "content": answer})
            with st.chat_message("assistant"):
                st.markdown(answer)

    st.divider()
    st.caption(FOOTER[lang])


if __name__ == "__main__":
    main()
