"""Provider interface contract tests using explicit fakes; never treated as live metrics."""
import unittest,json,tempfile
from pathlib import Path
from gemini import Call
from project_a.model import Profile
from project_a.rules import calculate
from project_a import llm
from project_a.parser import llm_extract
from project_b.checks import llm_review,Baseline
from project_b.benchmark import load_rows
class Stub:
    def __init__(self,value):self.value=value;self.requests=[]
    def ask(self,instruction,payload):
        self.requests.append((instruction,payload))
        return Call(self.value,0,0,0)
class LlmTests(unittest.TestCase):
    def test_tax_contract(self):
        p=Profile(1200000,35,True)
        expected=calculate(p,"2024-25","new")
        fake=Stub(expected)
        self.assertEqual(llm.calculate(p,"2024-25","new",fake)["tax"],71500)
        self.assertEqual(len(fake.requests),1)
        self.assertIn("rules",fake.requests[0][1])
        with self.assertRaises(ValueError):llm.calculate(p,"2025-26","new",fake)
    def test_candidate_gate(self):
        from app import gate_candidate
        config=json.loads(llm.PATH.read_text())
        with tempfile.TemporaryDirectory() as folder:
            path=llm.compile_candidate(Path(folder)/"candidate.json",Stub(config))
            self.assertEqual(gate_candidate(path)["failures"],[])
    def test_extraction_requires_confirmation(self):
        fake=Stub({"fields":{"gross":{"value":900000,"evidence":"9 lakh"},"age":{"value":35,"evidence":"not provided"}}})
        x=llm_extract("Salary 9 lakh",fake)
        self.assertEqual(x["status"],"confirm")
        self.assertEqual(list(x["proposed"]),["gross"])
    def test_quality_review_validation(self):
        rows=load_rows()[:50]
        fake=Stub({"alerts":[{"kind":"pii","index":0},{"kind":"blah","index":1},{"kind":"schema","index":100}]})
        out=llm_review(rows[:5],Baseline(rows[5:]),fake)
        self.assertEqual(len(out),1)
        self.assertEqual(out[0].kind,"pii")
        self.assertNotIn("incident_address",fake.requests[0][1]["rows"][0]["row"])
