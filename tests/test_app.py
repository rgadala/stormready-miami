import json
import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).parent.parent))

import app  # noqa: E402


class TestDemoPlan(unittest.TestCase):
    def test_sample_data_has_5_zips(self):
        zips = app.DATA["zips"]
        self.assertEqual(len(zips), 5)
        for z, info in zips.items():
            self.assertIn("zone", info)
            self.assertIn("lat", info)
            self.assertIn("shelters", info)

    def test_all_languages_render(self):
        for lang in ("en", "es", "ht"):
            plan = app.build_demo_plan("33139", ["medications"], lang)
            for key in ("your_risk", "hours72", "hours24", "evacuate", "who"):
                self.assertTrue(plan[key], f"{lang}/{key} empty")

    def test_eeap_tip_for_medical_equipment(self):
        tips = app.county_tips(["medical_equipment"], "en")
        self.assertTrue(any("305-513-7700" in tip for tip in tips))

    def test_eeap_tip_for_no_car_and_mobility(self):
        for need in ("no_car", "mobility"):
            tips = app.county_tips([need], "en")
            self.assertTrue(any("EEAP" in tip for tip in tips))

    def test_pet_tip(self):
        tips = app.county_tips(["pets"], "en")
        self.assertTrue(any("pet-friendly" in tip for tip in tips))
        self.assertTrue(any("mascotas" in tip for tip in app.county_tips(["pets"], "es")))
        self.assertTrue(any("zannimo" in tip for tip in app.county_tips(["pets"], "ht")))

    def test_medication_tip(self):
        tips = app.county_tips(["medications"], "en")
        self.assertTrue(any("refrigerate" in tip for tip in tips))

    def test_no_triggered_needs_still_shows_zone_tip(self):
        tips = app.county_tips([], "en")
        self.assertEqual(len(tips), 1)
        self.assertIn("zone", tips[0].lower())

    def test_meds_section_only_when_needed(self):
        plan_no = app.build_demo_plan("33125", [], "en")
        self.assertEqual(plan_no["meds"], [])
        plan_yes = app.build_demo_plan("33125", ["medications"], "en")
        self.assertTrue(plan_yes["meds"])

    def test_footer_all_langs(self):
        for lang in app.FOOTER:
            self.assertIn("311", app.FOOTER[lang])


class TestAIFallback(unittest.TestCase):
    def _cfg(self, key="k"):
        return {
            "base_url": "https://api.groq.com/openai/v1",
            "model": "openai/gpt-oss-120b",
            "api_key": key,
        }

    def test_missing_key_returns_none(self):
        with mock.patch.object(app, "get_ai_config", return_value=self._cfg("")):
            self.assertIsNone(app.generate_plan_with_ai("33139", ["pets"], "en"))

    def test_any_error_returns_none_not_raise(self):
        def boom(messages):
            raise RuntimeError("429 rate limit")
        with mock.patch.object(app, "get_ai_config", return_value=self._cfg("k")), \
             mock.patch.object(app, "ai_chat", boom):
            self.assertIsNone(app.generate_plan_with_ai("33139", [], "en"))

    def test_bad_json_returns_none(self):
        with mock.patch.object(app, "get_ai_config", return_value=self._cfg("k")), \
             mock.patch.object(app, "ai_chat", lambda m: "not json"):
            self.assertIsNone(app.generate_plan_with_ai("33139", [], "en"))

    def test_valid_ai_json_accepted(self):
        plan = {"your_risk": ["a"], "hours72": ["b"], "hours24": ["c"],
                "meds": [], "evacuate": ["d"], "who": ["e"]}
        with mock.patch.object(app, "get_ai_config", return_value=self._cfg("k")), \
             mock.patch.object(app, "ai_chat", lambda m: json.dumps(plan)):
            self.assertEqual(app.generate_plan_with_ai("33139", [], "en"), plan)

    def test_personalize_alert_falls_back_to_demo(self):
        def boom(messages):
            raise RuntimeError("timeout")
        with mock.patch.object(app, "get_ai_config", return_value=self._cfg("k")), \
             mock.patch.object(app, "ai_chat", boom):
            msg = app.personalize_alert(app.SIMULATED_WARNING, ["pets"], "es", "33139", use_ai=True)
        self.assertIn("305-513-7700", msg)

    def test_personalize_alert_respects_demo_mode(self):
        with mock.patch.object(app, "get_ai_config", return_value=self._cfg("k")), \
             mock.patch.object(app, "ai_chat", side_effect=AssertionError("should not call AI")):
            msg = app.personalize_alert(app.SIMULATED_WARNING, ["pets"], "en", "33139", use_ai=False)
        self.assertIn("Hurricane Warning", msg)
        self.assertIn("pet-friendly", msg)

    def test_demo_plan_tailors_to_pets_and_kids(self):
        plan_jean = app.build_demo_plan("33141", ["young_kids", "pets"], "ht")
        evac_text = " ".join(plan_jean["evacuate"])
        self.assertIn("rabi", evac_text)
        self.assertIn("kouchèt", evac_text)


class TestAlerts(unittest.TestCase):
    def test_hurricane_event_filter(self):
        self.assertIn("Hurricane Warning", app.HURRICANE_EVENTS)
        self.assertNotIn("Flood Warning", app.HURRICANE_EVENTS)

    def test_nws_alerts_filter_and_null_instruction(self):
        payload = {"features": [
            {"properties": {"event": "Flood Warning", "headline": "x"}},
            {"properties": {"event": "Hurricane Warning", "headline": "y",
                            "instruction": None}},
        ]}
        with mock.patch.object(app.requests, "get") as g:
            g.return_value.json.return_value = payload
            g.return_value.raise_for_status = lambda: None
            alerts, err = app.fetch_nws_alerts(25.7, -80.1)
        self.assertIsNone(err)
        self.assertEqual([a["event"] for a in alerts], ["Hurricane Warning"])

    def test_nws_error_returns_empty_not_raise(self):
        with mock.patch.object(app.requests, "get", side_effect=RuntimeError("down")):
            alerts, err = app.fetch_nws_alerts(25.7, -80.1)
        self.assertEqual(alerts, [])
        self.assertTrue(err)

    def test_nhc_atlantic_filter_and_empty(self):
        with mock.patch.object(app.requests, "get") as g:
            g.return_value.json.return_value = {"activeStorms": [
                {"id": "al052026", "name": "Esperanza", "classification": "HU"},
                {"id": "ep032026", "name": "Pacific Storm", "classification": "TS"},
            ]}
            g.return_value.raise_for_status = lambda: None
            storms, err = app.fetch_nhc_storms()
        self.assertEqual([s["name"] for s in storms], ["Esperanza"])

        with mock.patch.object(app.requests, "get") as g:
            g.return_value.json.return_value = {"activeStorms": []}
            g.return_value.raise_for_status = lambda: None
            storms, err = app.fetch_nhc_storms()
        self.assertEqual(storms, [])
        self.assertIsNone(err)

    def test_simulated_warning_shape(self):
        for k in ("event", "headline", "severity", "description", "instruction", "areaDesc"):
            self.assertIn(k, app.SIMULATED_WARNING)
        self.assertIn("36", app.SIMULATED_WARNING["description"])


class TestEmail(unittest.TestCase):
    def test_mailto_link_encodes(self):
        link = app.mailto_link("a@b.com", "Hurricane! Warning", "line1\nline2")
        self.assertTrue(link.startswith("mailto:a@b.com?"))
        self.assertIn("Hurricane%21", link)

    def test_smtp_unconfigured_falls_back(self):
        with mock.patch.object(app, "SMTP_USER", ""), mock.patch.object(app, "SMTP_APP_PASSWORD", ""):
            self.assertFalse(app.smtp_configured())


class TestFamilySummary(unittest.TestCase):
    def test_under_300_chars_all_langs(self):
        for lang in ("en", "es", "ht"):
            s = app.family_summary("33139", lang, alert=app.SIMULATED_WARNING)
            self.assertLessEqual(len(s), 300)
            self.assertIn("311", s)


class TestLiveStatusBanner(unittest.TestCase):
    def _mock_responses(self, nws_payload=None, nhc_payload=None,
                        nws_err=None, nhc_err=None):
        def fake_get(url, **kwargs):
            if "api.weather.gov" in url:
                if nws_err:
                    raise nws_err
                resp = mock.MagicMock()
                resp.raise_for_status = lambda: None
                resp.json.return_value = nws_payload
                return resp
            if "nhc.noaa.gov" in url:
                if nhc_err:
                    raise nhc_err
                resp = mock.MagicMock()
                resp.raise_for_status = lambda: None
                resp.json.return_value = nhc_payload
                return resp
            raise AssertionError(f"Unexpected URL: {url}")
        return fake_get

    def test_green_state_all_languages(self):
        fake = self._mock_responses(
            nws_payload={"features": []},
            nhc_payload={"activeStorms": []},
        )
        with mock.patch.object(app.requests, "get", side_effect=fake):
            status = app.fetch_live_status(25.7907, -80.1300)
        for lang, expected_phrase in (
            ("en", "No active storms or warnings for 33139"),
            ("es", "No hay tormentas ni avisos activos para 33139"),
            ("ht", "Pa gen siklòn ni avètisman aktif pou 33139"),
        ):
            b = app.build_banner_state(
                "33139", lang, status["alerts"], status["alert_err"],
                status["storms"], status["storm_err"], "4:15 PM",
            )
            self.assertEqual(b["level"], "green")
            self.assertEqual(b["title"], expected_phrase)
            self.assertIn("4:15 PM ET", b["meta"])
            self.assertIn("api.weather.gov", b["meta"])

    def test_yellow_state_active_atlantic_storm_only(self):
        fake = self._mock_responses(
            nws_payload={"features": []},
            nhc_payload={"activeStorms": [
                {
                    "id": "ep042026",
                    "binNumber": "EP4",
                    "name": "PacificOnly",
                    "classification": "HU",
                    "intensity": "90",
                    "lastUpdate": "2026-09-14T15:00:00.000Z",
                },
                {
                    "id": "al052026",
                    "binNumber": "AT5",
                    "name": "Esperanza",
                    "classification": "HU",
                    "intensity": "85",
                    "lastUpdate": "2026-09-14T15:00:00.000Z",
                },
            ]},
        )
        with mock.patch.object(app.requests, "get", side_effect=fake):
            status = app.fetch_live_status(25.7907, -80.1300)
        b_en = app.build_banner_state(
            "33139", "en", status["alerts"], status["alert_err"],
            status["storms"], status["storm_err"], "4:15 PM",
        )
        self.assertEqual(b_en["level"], "yellow")
        self.assertIn("Hurricane", b_en["body"])
        self.assertIn("Esperanza", b_en["body"])
        self.assertNotIn("PacificOnly", b_en["body"])
        self.assertIn("85 kt", b_en["body"])
        self.assertIn("ET", b_en["body"])
        self.assertIn("nhc.noaa.gov", b_en["meta"])

        b_es = app.build_banner_state(
            "33139", "es", status["alerts"], status["alert_err"],
            status["storms"], status["storm_err"], "4:15 PM",
        )
        self.assertIn("Huracán", b_es["body"])

        b_ht = app.build_banner_state(
            "33139", "ht", status["alerts"], status["alert_err"],
            status["storms"], status["storm_err"], "4:15 PM",
        )
        self.assertIn("Siklòn", b_ht["body"])

    def test_red_state_nws_warning_headline_and_instruction(self):
        fake = self._mock_responses(
            nws_payload={"features": [
                {"properties": {
                    "event": "Storm Surge Warning",
                    "headline": "Storm Surge Warning issued for Miami-Dade Coastal Zones",
                    "instruction": "Move to higher ground immediately.",
                }},
            ]},
            nhc_payload={"activeStorms": []},
        )
        with mock.patch.object(app.requests, "get", side_effect=fake):
            status = app.fetch_live_status(25.7907, -80.1300)
        b = app.build_banner_state(
            "33139", "en", status["alerts"], status["alert_err"],
            status["storms"], status["storm_err"], "4:15 PM",
        )
        self.assertEqual(b["level"], "red")
        self.assertFalse(b["simulated"])
        self.assertIn("Storm Surge Warning", b["title"])
        self.assertIn("Storm Surge Warning issued for Miami-Dade Coastal Zones", b["body"])
        self.assertIn("Move to higher ground immediately.", b["body"])
        self.assertIn("api.weather.gov", b["meta"])

    def test_red_state_null_instruction_falls_back_safely(self):
        b = app.build_banner_state(
            "33139", "en",
            [{"event": "Tropical Storm Warning", "headline": "TS Warning", "instruction": None}],
            None, [], None, "4:15 PM",
        )
        self.assertEqual(b["level"], "red")
        self.assertIn("311", b["body"])

    def test_gray_state_on_fetch_failure_never_crashes(self):
        fake = self._mock_responses(
            nws_err=RuntimeError("NWS timeout"),
            nhc_err=RuntimeError("NHC timeout"),
        )
        with mock.patch.object(app.requests, "get", side_effect=fake):
            status = app.fetch_live_status(25.7907, -80.1300)
        for lang in ("en", "es", "ht"):
            b = app.build_banner_state(
                "33139", lang, status["alerts"], status["alert_err"],
                status["storms"], status["storm_err"], "4:15 PM",
            )
            self.assertEqual(b["level"], "gray")
            self.assertIn("weather.gov", b["title"])
            self.assertIn("4:15 PM ET", b["meta"])

    def test_simulated_override_forces_red_and_simulated_label(self):
        for lang, marker in (("en", "SIMULATED"), ("es", "SIMULADO"), ("ht", "SIMILE")):
            b = app.build_banner_state(
                "33139", lang, [], None, [], None, "4:15 PM", simulated=True,
            )
            self.assertEqual(b["level"], "red")
            self.assertTrue(b["simulated"])
            self.assertIn(marker, b["title"])
            self.assertIn("SIMULATED", b["meta"])
            self.assertIn("4:15 PM ET", b["meta"])

    def test_streamlit_ui_renders_banner_and_simulation_override(self):
        from streamlit.testing.v1 import AppTest

        fake = self._mock_responses(
            nws_payload={"features": []},
            nhc_payload={"activeStorms": []},
        )
        with mock.patch.object(app.requests, "get", side_effect=fake):
            at = AppTest.from_file(str(Path(__file__).parent.parent / "app.py"))
            at.run(timeout=15)
            self.assertFalse(at.exception)
            md_text = "\n".join(m.value for m in at.markdown)
            cap_text = "\n".join(c.value for c in at.caption)
            self.assertIn("No active storms or warnings for 33139", md_text)
            self.assertIn("Last checked", cap_text)
            self.assertIn("ET", cap_text)

            # Turn on Simulate hurricane warning -> top banner turns red & SIMULATED
            at.button(key="simulate").click().run(timeout=15)
            self.assertFalse(at.exception)
            md_sim = "\n".join(m.value for m in at.markdown)
            self.assertIn("SIMULATED", md_sim)
            self.assertIn("#fdeded", md_sim)


class TestConfigSecrets(unittest.TestCase):
    def test_secrets_at_root_takes_precedence_and_strips_quotes(self):
        with mock.patch.dict(app.os.environ, {"AI_API_KEY": "from-env"}, clear=False), \
             mock.patch.object(app.st, "secrets", {
                 "AI_BASE_URL": ' "https://api.groq.com/openai/v1" ',
                 "AI_MODEL": " 'openai/gpt-oss-120b' ",
                 "AI_API_KEY": ' "root-secret-key" ',
             }), \
             mock.patch.object(app, "_read_from_dotenv", return_value=""):
            cfg = app.get_ai_config()
            self.assertEqual(cfg["base_url"], "https://api.groq.com/openai/v1")
            self.assertEqual(cfg["model"], "openai/gpt-oss-120b")
            self.assertEqual(cfg["api_key"], "root-secret-key")

    def test_secrets_in_section(self):
        with mock.patch.dict(app.os.environ, {}, clear=True), \
             mock.patch.object(app.st, "secrets", {
                 "groq": {
                     "AI_BASE_URL": "https://api.groq.com/openai/v1",
                     "AI_MODEL": "openai/gpt-oss-120b",
                     "AI_API_KEY": "section-secret-key",
                 }
             }), \
             mock.patch.object(app, "_read_from_dotenv", return_value=""):
            cfg = app.get_ai_config()
            self.assertEqual(cfg["api_key"], "section-secret-key")
            self.assertEqual(cfg["model"], "openai/gpt-oss-120b")

    def test_env_only_when_secrets_missing_does_not_crash(self):
        class BrokenSecrets:
            def get(self, key, default=None):
                raise FileNotFoundError("No secrets.toml found")

            def items(self):
                raise FileNotFoundError("No secrets.toml found")

        with mock.patch.dict(app.os.environ, {"AI_API_KEY": "env-only-key"}, clear=True), \
             mock.patch.object(app.st, "secrets", BrokenSecrets()), \
             mock.patch.object(app, "_read_from_dotenv", return_value=""):
            cfg = app.get_ai_config()
            self.assertEqual(cfg["base_url"], "https://api.groq.com/openai/v1")
            self.assertEqual(cfg["model"], "openai/gpt-oss-120b")
            self.assertEqual(cfg["api_key"], "env-only-key")

    def test_no_key_status_and_unavailable(self):
        with mock.patch.dict(app.os.environ, {}, clear=True), \
             mock.patch.object(app.st, "secrets", {}), \
             mock.patch.object(app, "_read_from_dotenv", return_value=""):
            self.assertFalse(app.ai_available())
            self.assertEqual(app.default_ai_status(), "No key found")
            self.assertEqual(app.test_ai_connection(), "No key found")

    def test_401_error_status_never_leaks_key(self):
        class FakeAuthError(Exception):
            status_code = 401

        fake_client = mock.MagicMock()
        fake_client.chat.completions.create.side_effect = FakeAuthError("401 Invalid API key gsk_secret123")
        with mock.patch.object(app, "get_ai_config", return_value={
            "base_url": "https://api.groq.com/openai/v1",
            "model": "openai/gpt-oss-120b",
            "api_key": "gsk_secret123",
        }), mock.patch("openai.OpenAI", return_value=fake_client):
            status = app.test_ai_connection()
        self.assertEqual(status, "Error: 401 invalid key")
        self.assertNotIn("gsk_secret123", status)

    def test_model_not_found_retries_with_fallback_model(self):
        class ModelNotFoundError(Exception):
            status_code = 404

        ok_resp = mock.MagicMock()
        ok_resp.choices = [mock.MagicMock(message=mock.MagicMock(content="OK"))]

        calls = []

        def fake_create(**kwargs):
            calls.append(kwargs["model"])
            if kwargs["model"] == "openai/gpt-oss-120b":
                raise ModelNotFoundError("model_not_found: openai/gpt-oss-120b")
            return ok_resp

        fake_client = mock.MagicMock()
        fake_client.chat.completions.create.side_effect = fake_create

        with mock.patch.object(app, "get_ai_config", return_value={
            "base_url": "https://api.groq.com/openai/v1",
            "model": "openai/gpt-oss-120b",
            "api_key": "test-key",
        }), mock.patch("openai.OpenAI", return_value=fake_client):
            out = app.ai_chat([{"role": "user", "content": "hi"}])
            status = app.test_ai_connection()

        self.assertEqual(out, "OK")
        self.assertEqual(status, "Connected: Groq · llama-3.3-70b-versatile")
        self.assertEqual(calls, [
            "openai/gpt-oss-120b", "llama-3.3-70b-versatile",
            "openai/gpt-oss-120b", "llama-3.3-70b-versatile",
        ])


if __name__ == "__main__":
    unittest.main()
