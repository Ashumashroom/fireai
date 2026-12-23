"""Real HTTP integration tests for the local frontend API (no live model or browser)."""
from http.server import ThreadingHTTPServer
from threading import Thread
from urllib.error import HTTPError
from urllib.request import Request, urlopen
from unittest import TestCase
from unittest.mock import patch
from pathlib import Path
import json
import os

from gemini import Call
from project_a.model import Profile
from project_a.rules import calculate
from server import Handler

ROOT = Path(__file__).resolve().parents[1]
PROFILE = json.loads((ROOT / "data/example_profile.json").read_text())


class WebTests(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        cls.thread = Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()
        cls.url = f"http://127.0.0.1:{cls.server.server_port}"

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        cls.thread.join(timeout=3)

    def get(self, path):
        with urlopen(self.url + path, timeout=5) as r:
            return r.status, r.headers, r.read()

    def post(self, path, data, headers=None):
        req = Request(self.url + path, data=json.dumps(data).encode(), headers={
            "Content-Type": "application/json", **(headers or {})
        })
        try:
            with urlopen(req, timeout=10) as r:
                return r.status, json.load(r)
        except HTTPError as exc:
            return exc.code, json.load(exc)

    def test_frontend_assets(self):
        for path, mime in [("/", "text/html"), ("/styles.css", "text/css"),
                           ("/app.js", "text/javascript"), ("/favicon.svg", "image/svg+xml")]:
            status, headers, body = self.get(path)
            self.assertEqual(status, 200)
            self.assertTrue(headers["Content-Type"].startswith(mime))
            self.assertGreater(len(body), 40)
        _, headers, body = self.get("/")
        self.assertIn(b"TaxLab", body)
        self.assertIn(b"Financial profile", body)
        self.assertIn("default-src 'self'", headers["Content-Security-Policy"])

    def test_years_and_engines(self):
        for method in ("rules", "compiled"):
            for year, new_tax in [("2024-25", 71500), ("2025-26", 0)]:
                code, result = self.post("/tax", {"fy": year, "method": method, "profile": PROFILE})
                self.assertEqual(code, 200)
                self.assertEqual(result["results"]["old"]["tax"], 163800)
                self.assertEqual(result["results"]["new"]["tax"], new_tax)
                self.assertTrue(all(result["audit_consistent"].values()))

    def test_parser_clarification_and_completion(self):
        code, r = self.post("/tax", {"fy": "2024-25", "text": "My salary is 12 lakh"})
        self.assertEqual(code, 200)
        self.assertEqual(r["status"], "clarify")
        self.assertEqual(r["partial"]["gross"], 1200000)
        self.assertNotIn("results", r)
        code, r = self.post("/tax", {"fy": "2024-25", "text": "Annual gross salary 12 lakh, age 35, resident, salary only, no deductions"})
        self.assertEqual(code, 200)
        self.assertEqual(r["results"]["new"]["tax"], 71500)

    def test_validation_and_consent(self):
        for body in [{"fy": "2099-00", "profile": PROFILE},
                     {"fy": "2024-25", "profile": {**PROFILE, "gross": -1}},
                     {"fy": "2024-25", "profile": {**PROFILE, "scope_confirmed": False}},
                     {"fy": "2024-25", "profile": PROFILE, "method": "llm"}]:
            code, r = self.post("/tax", body)
            self.assertEqual(code, 400)
            self.assertIn("error", r)

    def test_unconfigured_gemini(self):
        with patch.dict(os.environ, {"GEMINI_API_KEY": ""}):
            code, r = self.post("/tax", {"fy": "2024-25", "profile": PROFILE, "method": "llm", "allow_llm": True})
            self.assertEqual(code, 503)
            self.assertIn("GEMINI_API_KEY", r["error"])

    def test_mocked_gemini_route(self):
        class Stub:
            def __init__(self): self.calls = []
            def ask(self, instruction, payload):
                call = Call(calculate(Profile(**payload["profile"]), payload["fy"], payload["regime"]), 0.01, 20, 10)
                self.calls.append(call)
                return call
        with patch("server.Gemini", Stub), patch.dict(os.environ, {"GEMINI_INPUT_USD_PER_M": "0.5", "GEMINI_OUTPUT_USD_PER_M":"1"}):
            code, r = self.post("/tax", {"fy":"2024-25", "profile": PROFILE, "method":"llm", "allow_llm":True})
        self.assertEqual(code, 200)
        self.assertTrue(r["experimental"])
        self.assertEqual(r["model_usage"]["calls"], 2)
        self.assertEqual(r["model_usage"]["input_tokens"], 40)
        self.assertEqual(r["results"]["new"]["tax"], 71500)


    def test_extraction_endpoint_handles_hinglish_and_requires_consent(self):
        from project_a.parser import llm_extract
        text = "Meri sailrh 12 lakh hai metro city mein"
        class Stub:
            def ask(self, instruction, payload):
                self.payload = payload
                return Call({"fields":{"gross":{"value":1200000,"evidence":"12 lakh"},
                                        "metro":{"value":True,"evidence":"metro city"}},
                             "salary_basis":"unspecified","questions":[]},0,0,0)
        with patch("server.Gemini", Stub):
            code, r = self.post("/api/extract", {"text":text})
            self.assertEqual(code,400)
            code, r = self.post("/api/extract", {"text":text,"allow_llm":True})
        self.assertEqual(code,200)
        self.assertEqual(r["status"],"confirm")
        self.assertEqual(r["proposed"]["gross"]["value"],1200000)
        self.assertTrue(r["profile"]["metro"])
        self.assertNotIn("gross",r["profile"])
        self.assertNotIn("age",r["profile"])
        self.assertFalse(r["profile"]["scope_confirmed"])
        self.assertNotIn("results",r)
        self.assertTrue(r["assumptions"])

    def test_direct_raw_text_bypasses_both_local_calculators(self):
        text="Annual gross salary 12 lakh, age 35, resident, salary only, no deductions"
        extraction={"fields":{"gross":{"value":1200000,"evidence":"Annual gross salary 12 lakh"},
                              "age":{"value":35,"evidence":"age 35"},
                              "resident":{"value":True,"evidence":"resident"}},
                    "salary_basis":"annual_gross","no_claims_evidence":"no deductions",
                    "questions":[],"unresolved_fields":[]}
        # Fabricated model outputs deliberately differ from the reference to prove no substitution.
        output={r:calculate(Profile(**PROFILE),"2024-25",r) for r in ("old","new")}
        output["new"]["tax"]=99990
        class Stub:
            def __init__(self): self.calls=[]
            def ask(self, instruction, payload):
                assert "rules" in payload and payload["text"]==text and "profile" not in payload
                call=Call({"extraction":extraction,"results":output},0.01,100,50)
                self.calls.append(call)
                return call
        with patch("server.Gemini",Stub), patch("app.rules.calculate", side_effect=AssertionError("local rules called")), patch("app.compiled.calculate",side_effect=AssertionError("local compiled called")):
            code,r=self.post("/tax",{"fy":"2024-25","method":"llm","text":text,"allow_llm":True,"scope_confirmed":True})
        self.assertEqual(code,200)
        self.assertEqual(r["input_path"],"direct_llm_text")
        self.assertEqual(r["model_usage"]["calls"],1)
        self.assertEqual(r["results"]["new"]["tax"],99990)
        self.assertFalse(r["audit_consistent"]["new"])

    def test_direct_raw_text_ambiguous_is_not_calculated(self):
        class Stub:
            def __init__(self): self.calls=[]
            def ask(self,instruction,payload):
                call=Call({"extraction":{"fields":{"gross":{"value":1200000,"evidence":"12 lakh"}},
                    "salary_basis":"ctc","questions":[]},"results":None},0,20,10)
                self.calls.append(call)
                return call
        with patch("server.Gemini",Stub):
            code,r=self.post("/tax",{"fy":"2025-26","method":"llm","text":"My CTC is 12 lakh","allow_llm":True,"scope_confirmed":True})
        self.assertEqual(code,200)
        self.assertEqual(r["status"],"confirm")
        self.assertNotIn("results",r)
        self.assertNotIn("gross",r["profile"])

    def test_compare_all_preserves_disagreement_and_errors(self):
        class Stub:
            def __init__(self): self.calls=[]
            def ask(self,instruction,payload):
                data=calculate(Profile(**payload["profile"]),payload["fy"],payload["regime"])
                data["tax"]+=10
                call=Call(data,0.01,20,10)
                self.calls.append(call)
                return call
        body={"fy":"2024-25","method":"all","profile":PROFILE,"allow_llm":True}
        with patch("server.Gemini",Stub):
            code,r=self.post("/tax",body)
        self.assertEqual(code,200)
        self.assertEqual(set(r["comparison"]),{"rules","compiled","llm"})
        self.assertEqual(r["comparison"]["llm"]["results"]["new"]["tax"],71510)
        self.assertFalse(r["comparison"]["llm"]["audit_consistent"]["new"])
        self.assertEqual(r["comparison"]["rules"]["results"]["new"]["tax"],71500)
        self.assertIsNotNone(r["comparison"]["compiled"]["compiled_provenance"])
        with patch("server.Gemini",side_effect=RuntimeError("test provider unavailable")):
            code,r=self.post("/tax",body)
        self.assertEqual(code,200)
        self.assertEqual(r["comparison"]["llm"]["status"],"error")
        self.assertNotIn("results",r["comparison"]["llm"])
        self.assertEqual(r["comparison"]["compiled"]["status"],"computed")

    def test_direct_text_requires_explicit_scope_and_consent(self):
        for body in ({"scope_confirmed":True}, {"allow_llm":True}):
            code,r=self.post("/tax",{"fy":"2024-25","method":"llm","text":"gross salary 12 lakh",**body})
            self.assertEqual(code,400)
            self.assertIn("error",r)

    def test_sandbox_never_mutates_rules(self):
        path = ROOT / "project_a/compiled_rules.json"
        before = path.read_bytes()
        profile = {**PROFILE, "gross": 1500000}
        code, r = self.post("/api/scenario", {"fy": "2025-26", "profile": profile, "standard": 80000})
        self.assertEqual(code, 200)
        self.assertEqual(r["status"], "hypothetical")
        self.assertEqual(r["baseline"]["tax"], 97500)
        self.assertEqual(r["scenario"]["tax"], 96720)
        self.assertEqual(r["difference"], 780)
        self.assertFalse(r["persisted"])
        self.assertEqual(path.read_bytes(), before)

    def test_benchmark_and_options(self):
        _, _, raw = self.get("/api/options")
        self.assertIn("2024-25", json.loads(raw)["years"])
        _, _, raw = self.get("/api/benchmark")
        self.assertEqual(json.loads(raw)["parser"]["cases"], 50)
        code, r = self.post("/api/benchmark/run", {})
        self.assertEqual(code, 200)
        self.assertEqual(r["results"]["hand_coded"]["2024-25"]["exact"], 748)
        self.assertIsNone(r["results"]["llm_query"])

    def test_cross_origin_blocked(self):
        code, _ = self.post("/tax", {"fy": "2024-25", "profile": PROFILE},
                            {"Origin": "http://example.invalid"})
        self.assertEqual(code, 403)
        code, _ = self.post("/tax", {"fy": "2024-25", "profile": PROFILE},
                            {"Host": "malicious.example"})
        self.assertEqual(code, 403)
