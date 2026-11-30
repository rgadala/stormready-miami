"""StormReady Miami — personalized, plain-language multilingual hurricane plans.

Demo mode works fully offline; live AI (Groq via the OpenAI SDK) is optional
and every failure falls back to Demo content. See PRD.md.
"""
import json
import os
import smtplib
import ssl
import time
import urllib.parse
from datetime import datetime
from email.message import EmailMessage
from pathlib import Path
from zoneinfo import ZoneInfo

import requests
import streamlit as st
from dotenv import dotenv_values, load_dotenv

load_dotenv()

HERE = Path(__file__).parent
DATA = json.loads((HERE / "sample_data.json").read_text(encoding="utf-8"))

LANGS = {"English": "en", "Español": "es", "Kreyòl Ayisyen": "ht"}
NEEDS = [
    "older_adult", "young_kids", "pets", "medications", "medical_equipment",
    "mobility", "no_car",
]

DEFAULT_AI_BASE_URL = "https://api.groq.com/openai/v1"
DEFAULT_AI_MODEL = "openai/gpt-oss-120b"
FALLBACK_AI_MODEL = "llama-3.3-70b-versatile"


def _clean_config_value(val):
    """Strip surrounding whitespace and stray single/double quotes."""
    if val is None or isinstance(val, (dict, list, tuple, set)):
        return ""
    s = str(val).strip()
    while len(s) >= 2 and s[0] == s[-1] and s[0] in ("'", '"'):
        s = s[1:-1].strip()
    return s.strip("\"'").strip()


def _read_from_secrets(name):
    """Read a config key from st.secrets at root level or inside any [section]."""
    try:
        secrets = st.secrets
        if hasattr(secrets, "get"):
            root_val = secrets.get(name)
            cleaned = _clean_config_value(root_val)
            if cleaned:
                return cleaned
        if hasattr(secrets, "items"):
            for _, section in secrets.items():
                if hasattr(section, "get"):
                    sec_val = section.get(name)
                    cleaned = _clean_config_value(sec_val)
                    if cleaned:
                        return cleaned
    except Exception:
        pass
    return ""


def _read_from_dotenv(name):
    """Read a config key from local .env file as final fallback."""
    try:
        env_path = HERE / ".env"
        if env_path.exists():
            vals = dotenv_values(env_path)
            return _clean_config_value(vals.get(name))
    except Exception:
        pass
    return ""


def _get_config(name, default=""):
    """Read config at runtime: st.secrets (root & sections) -> os.environ -> .env."""
    val = _read_from_secrets(name)
    if val:
        return val
    val = _clean_config_value(os.environ.get(name))
    if val:
        return val
    val = _read_from_dotenv(name)
    if val:
        return val
    return default


def get_ai_config():
    """Return runtime AI config dict (base_url, model, api_key)."""
    return {
        "base_url": _get_config("AI_BASE_URL", DEFAULT_AI_BASE_URL) or DEFAULT_AI_BASE_URL,
        "model": _get_config("AI_MODEL", DEFAULT_AI_MODEL) or DEFAULT_AI_MODEL,
        "api_key": _get_config("AI_API_KEY", ""),
    }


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
        "banner_clear": "No active storms or warnings for {zip}",
        "banner_storm_title": "Active Atlantic storm",
        "banner_warning_title": "Warning for {zip}",
        "banner_sim_badge": "SIMULATED — demo warning, not real",
        "banner_unavailable": "Live status unavailable, check weather.gov",
        "banner_last_checked": "Last checked {time} ET",
        "banner_source": "Source",
        "banner_refresh": "Refresh",
        "banner_wind": "Max winds",
        "banner_updated": "Updated",
        "banner_what_to_do": "What to do",
        "banner_default_action": "Follow Miami-Dade Emergency Management instructions or call 311.",
        "banner_stop_sim": "Exit simulation",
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
        "banner_clear": "No hay tormentas ni avisos activos para {zip}",
        "banner_storm_title": "Tormenta activa en el Atlántico",
        "banner_warning_title": "Aviso para {zip}",
        "banner_sim_badge": "SIMULADO — aviso de demostración, no es real",
        "banner_unavailable": "Estado en vivo no disponible, consulte weather.gov",
        "banner_last_checked": "Última revisión {time} ET",
        "banner_source": "Fuente",
        "banner_refresh": "Actualizar",
        "banner_wind": "Vientos máx.",
        "banner_updated": "Actualizado",
        "banner_what_to_do": "Qué hacer",
        "banner_default_action": "Siga las indicaciones de Emergencias de Miami-Dade o llame al 311.",
        "banner_stop_sim": "Salir de simulación",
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
        "banner_clear": "Pa gen siklòn ni avètisman aktif pou {zip}",
        "banner_storm_title": "Siklòn aktif nan Atlantik la",
        "banner_warning_title": "Avètisman pou {zip}",
        "banner_sim_badge": "SIMILE — avètisman demonstrasyon, pa reyèl",
        "banner_unavailable": "Estati dirèk pa disponib, verifye weather.gov",
        "banner_last_checked": "Dènye verifikasyon {time} ET",
        "banner_source": "Sous",
        "banner_refresh": "Rafrechi",
        "banner_wind": "Van maksimòm",
        "banner_updated": "Mizajou",
        "banner_what_to_do": "Sa pou fè",
        "banner_default_action": "Swiv enstriksyon Manadjman Ijans Miami-Dade oswa rele 311.",
        "banner_stop_sim": "Sispann similasyon",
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
    cfg = get_ai_config()
    return bool(cfg["api_key"] and cfg["base_url"] and cfg["model"])


def _is_model_not_found_error(exc):
    """Return True if an exception indicates the requested model was not found."""
    status = getattr(exc, "status_code", None)
    msg = str(exc).lower()
    if status == 404:
        return True
    if "model_not_found" in msg:
        return True
    if "model" in msg and ("not found" in msg or "does not exist" in msg or "decommissioned" in msg):
        return True
    return False


def format_ai_error(exc):
    """Return a short, safe error reason without ever exposing API keys."""
    status = getattr(exc, "status_code", None)
    msg = str(exc).lower()
    if status == 401 or "401" in msg or "invalid api key" in msg or "authentication" in msg:
        return "401 invalid key"
    if status == 429 or "429" in msg or "rate limit" in msg:
        return "429 rate limit"
    if "timeout" in msg or "timed out" in msg:
        return "timeout"
    if _is_model_not_found_error(exc):
        return "model not found"
    if status == 403 or "403" in msg:
        return "403 forbidden"
    if "connection" in msg or "network" in msg or "dns" in msg:
        return "connection error"
    return f"HTTP {status}" if status else "request failed"


def ai_chat(messages, max_tokens=None):
    """One OpenAI-compatible chat call (Groq by default).
    Retries once with FALLBACK_AI_MODEL if Groq reports model not found."""
    from openai import OpenAI

    cfg = get_ai_config()
    client = OpenAI(base_url=cfg["base_url"], api_key=cfg["api_key"], timeout=20.0, max_retries=0)
    kwargs = {"messages": messages, "temperature": 0.3}
    if max_tokens is not None:
        kwargs["max_tokens"] = max_tokens
    try:
        resp = client.chat.completions.create(model=cfg["model"], **kwargs)
        return resp.choices[0].message.content.strip()
    except Exception as exc:
        if _is_model_not_found_error(exc) and cfg["model"] != FALLBACK_AI_MODEL:
            resp = client.chat.completions.create(model=FALLBACK_AI_MODEL, **kwargs)
            return resp.choices[0].message.content.strip()
        raise


def test_ai_connection():
    """Make one tiny Groq call and return a safe status string."""
    cfg = get_ai_config()
    if not cfg["api_key"]:
        return "No key found"
    from openai import OpenAI

    client = OpenAI(base_url=cfg["base_url"], api_key=cfg["api_key"], timeout=15.0, max_retries=0)
    used_model = cfg["model"]
    try:
        client.chat.completions.create(
            model=used_model,
            messages=[{"role": "user", "content": "Reply with OK"}],
            temperature=0,
            max_tokens=5,
        )
        return f"Connected: Groq · {used_model}"
    except Exception as exc:
        if _is_model_not_found_error(exc) and used_model != FALLBACK_AI_MODEL:
            try:
                client.chat.completions.create(
                    model=FALLBACK_AI_MODEL,
                    messages=[{"role": "user", "content": "Reply with OK"}],
                    temperature=0,
                    max_tokens=5,
                )
                return f"Connected: Groq · {FALLBACK_AI_MODEL}"
            except Exception as exc2:
                return f"Error: {format_ai_error(exc2)}"
        return f"Error: {format_ai_error(exc)}"


def default_ai_status():
    """Initial sidebar Live AI status before a manual test is clicked."""
    cfg = get_ai_config()
    if not cfg["api_key"]:
        return "No key found"
    return f"Connected: Groq · {cfg['model']}"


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
                    if str(s.get("id", "")).lower().startswith("al")
                    or str(s.get("binNumber", "")).upper().startswith("AT")]
        return atlantic, None
    except Exception as e:
        return [], str(e)


STORM_TYPES = {
    "en": {
        "HU": "Hurricane",
        "TS": "Tropical Storm",
        "TD": "Tropical Depression",
        "PTC": "Potential Tropical Cyclone",
        "SS": "Subtropical Storm",
        "SD": "Subtropical Depression",
        "STD": "Subtropical Depression",
        "STS": "Subtropical Storm",
    },
    "es": {
        "HU": "Huracán",
        "TS": "Tormenta Tropical",
        "TD": "Depresión Tropical",
        "PTC": "Posible Ciclón Tropical",
        "SS": "Tormenta Subtropical",
        "SD": "Depresión Subtropical",
        "STD": "Depresión Subtropical",
        "STS": "Tormenta Subtropical",
    },
    "ht": {
        "HU": "Siklòn",
        "TS": "Tanpèt Twopikal",
        "TD": "Depresyon Twopikal",
        "PTC": "Posib Siklòn Twopikal",
        "SS": "Tanpèt Sibtwopikal",
        "SD": "Depresyon Sibtwopikal",
        "STD": "Depresyon Sibtwopikal",
        "STS": "Tanpèt Sibtwopikal",
    },
}

BANNER_TTL_SECONDS = 300


def format_et_time(dt=None):
    """Format a datetime (default now) as 'H:MM AM/PM' in America/New_York."""
    et_tz = ZoneInfo("America/New_York")
    if dt is None:
        et_dt = datetime.now(et_tz)
    elif dt.tzinfo is None:
        et_dt = dt.replace(tzinfo=et_tz)
    else:
        et_dt = dt.astimezone(et_tz)
    hour = et_dt.hour % 12 or 12
    ampm = "AM" if et_dt.hour < 12 else "PM"
    return f"{hour}:{et_dt.minute:02d} {ampm}"


def format_storm_update(raw_ts):
    """Convert an ISO UTC NHC timestamp into readable ET, or return raw string."""
    if not raw_ts:
        return ""
    s = str(raw_ts).strip()
    try:
        dt = datetime.fromisoformat(s.replace("Z", "+00:00"))
        et_dt = dt.astimezone(ZoneInfo("America/New_York"))
        return f"{et_dt.strftime('%b %d')}, {format_et_time(et_dt)} ET"
    except Exception:
        return s


def format_storm_wind(intensity):
    """Format NHC intensity (knots) as 'X kt (Y mph)' when numeric."""
    if intensity is None or str(intensity).strip() == "":
        return ""
    raw = str(intensity).strip()
    try:
        kt = int(round(float(raw)))
        mph = int(round(kt * 1.15078))
        return f"{kt} kt ({mph} mph)"
    except ValueError:
        return raw


def fetch_live_status(lat, lon):
    """Fetch live NWS alerts and NHC Atlantic storms, reusing existing fetchers."""
    alerts, alert_err = fetch_nws_alerts(lat, lon)
    storms, storm_err = fetch_nhc_storms()
    return {
        "alerts": alerts,
        "alert_err": alert_err,
        "storms": storms,
        "storm_err": storm_err,
        "checked_at_et": format_et_time(),
        "fetched_at": time.time(),
    }


def build_banner_state(zip_code, lang, alerts, alert_err, storms, storm_err,
                       checked_at_et, simulated=False):
    """Compute the top-of-page live hurricane status banner state.

    Returns dict with keys: level ('green'|'yellow'|'red'|'gray'), title, body,
    meta, source, simulated. Never raises on missing/null API fields.
    """
    t = UI[lang]
    checked_str = t["banner_last_checked"].format(time=checked_at_et or format_et_time())

    if simulated:
        a = SIMULATED_WARNING
        action = a.get("instruction") or t["banner_default_action"]
        source = "NWS / NHC — SIMULATED"
        return {
            "level": "red",
            "title": f"{t['banner_sim_badge']} · {a.get('event', 'Hurricane Warning')}",
            "body": f"{a.get('headline') or ''}\n\n**{t['banner_what_to_do']}:** {action}",
            "source": source,
            "meta": f"{checked_str} · {t['banner_source']}: {source}",
            "simulated": True,
        }

    if alerts:
        a = alerts[0]
        headline = a.get("headline") or a.get("event") or t["banner_warning_title"].format(zip=zip_code)
        action = a.get("instruction") or t["banner_default_action"]
        source = "National Weather Service (api.weather.gov)"
        return {
            "level": "red",
            "title": f"{t['banner_warning_title'].format(zip=zip_code)} — {a.get('event') or 'Alert'}",
            "body": f"{headline}\n\n**{t['banner_what_to_do']}:** {action}",
            "source": source,
            "meta": f"{checked_str} · {t['banner_source']}: {source}",
            "simulated": False,
        }

    if storms:
        lines = []
        for s in storms:
            code = str(s.get("classification") or "").upper()
            stype = STORM_TYPES[lang].get(code, code or "Storm")
            name = s.get("name") or "Unnamed"
            parts = [f"**{stype} {name}**"]
            wind = format_storm_wind(s.get("intensity"))
            if wind:
                parts.append(f"{t['banner_wind']}: {wind}")
            upd = format_storm_update(s.get("lastUpdate"))
            if upd:
                parts.append(f"{t['banner_updated']}: {upd}")
            lines.append(" · ".join(parts))
        source = "National Hurricane Center (nhc.noaa.gov)"
        return {
            "level": "yellow",
            "title": t["banner_storm_title"],
            "body": "\n\n".join(lines),
            "source": source,
            "meta": f"{checked_str} · {t['banner_source']}: {source}",
            "simulated": False,
        }

    if alert_err or storm_err:
        source = "NWS (api.weather.gov) & NHC (nhc.noaa.gov)"
        return {
            "level": "gray",
            "title": t["banner_unavailable"],
            "body": "",
            "source": source,
            "meta": f"{checked_str} · {t['banner_source']}: {source}",
            "simulated": False,
        }

    source = "NWS (api.weather.gov) & NHC (nhc.noaa.gov)"
    return {
        "level": "green",
        "title": t["banner_clear"].format(zip=zip_code),
        "body": "",
        "source": source,
        "meta": f"{checked_str} · {t['banner_source']}: {source}",
        "simulated": False,
    }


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


BANNER_STYLES = {
    "green": ("#edf7ed", "#2e7d32", "#1b5e20", "🟢"),
    "yellow": ("#fff8e1", "#ed6c02", "#7a4100", "🟡"),
    "red": ("#fdeded", "#d32f2f", "#7f0000", "🔴"),
    "gray": ("#f3f4f6", "#6b7280", "#374151", "⚪"),
}


def get_or_refresh_live_status(zip_code, force=False):
    """Return cached live NWS/NHC status for zip_code, refreshing every 5 minutes or on demand."""
    cache = st.session_state.get("live_status")
    stale = (
        not cache
        or cache.get("zip_code") != zip_code
        or (time.time() - cache.get("fetched_at", 0)) >= BANNER_TTL_SECONDS
    )
    if force or stale:
        z = DATA["zips"][zip_code]
        status = fetch_live_status(z["lat"], z["lon"])
        status["zip_code"] = zip_code
        st.session_state["live_status"] = status
        st.session_state["weather"] = (
            zip_code,
            (status["alerts"], status["alert_err"]),
            (status["storms"], status["storm_err"]),
        )
    return st.session_state["live_status"]


@st.fragment(run_every=BANNER_TTL_SECONDS)
def render_live_status_banner(zip_code, lang):
    """Auto-refreshing (every 5 min) live hurricane status banner rendered above the tabs."""
    t = UI[lang]
    col_banner, col_actions = st.columns([5, 1])
    with col_actions:
        refresh_clicked = st.button(f"🔄 {t['banner_refresh']}", key="banner_refresh_btn")
        if st.session_state.get("simulated"):
            if st.button(t["banner_stop_sim"], key="banner_stop_sim_btn"):
                st.session_state["simulated"] = False
                st.rerun()

    status = get_or_refresh_live_status(zip_code, force=refresh_clicked)
    banner = build_banner_state(
        zip_code,
        lang,
        status["alerts"],
        status["alert_err"],
        status["storms"],
        status["storm_err"],
        status["checked_at_et"],
        simulated=bool(st.session_state.get("simulated")),
    )
    bg, border, fg, icon = BANNER_STYLES[banner["level"]]
    with col_banner:
        st.markdown(
            f"<div style='background:{bg};border-left:6px solid {border};"
            f"border-radius:6px;padding:12px 16px;color:{fg};'>"
            f"<div style='font-weight:700;font-size:1.05rem;'>{icon} {banner['title']}</div>"
            f"</div>",
            unsafe_allow_html=True,
        )
        if banner["body"]:
            if banner["level"] == "red":
                st.error(banner["body"])
            elif banner["level"] == "yellow":
                st.warning(banner["body"])
            else:
                st.info(banner["body"])
        st.caption(banner["meta"])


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

    has_ai_key = ai_available()
    use_demo = st.sidebar.checkbox(t["demo_plan"], value=not has_ai_key, key="demo_mode")
    use_ai = not use_demo

    if "ai_status" not in st.session_state:
        st.session_state["ai_status"] = default_ai_status()
    if st.sidebar.button("Test AI connection", key="test_ai_btn"):
        with st.sidebar:
            with st.spinner("Testing Groq…"):
                st.session_state["ai_status"] = test_ai_connection()
    st.sidebar.caption(f"Live AI status: {st.session_state['ai_status']}")

    render_live_status_banner(zip_code, lang)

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
            get_or_refresh_live_status(zip_code, force=True)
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
            st.rerun()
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
