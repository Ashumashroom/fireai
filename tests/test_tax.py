import unittest,json
from pathlib import Path
from project_a.model import Profile
from project_a.rules import calculate as rules
from project_a.compiled import calculate as compiled
from project_a.oracle import expected
from project_a.llm import audit
from project_a.parser import parse
ROOT=Path(__file__).resolve().parents[1]
class TaxTests(unittest.TestCase):
    def test_frozen_suite(self):
        cases=json.loads((ROOT/"data/tax_cases.json").read_text())
        self.assertGreaterEqual(len(cases),200)
        for x in cases:
            p=Profile(**x["profile"])
            for y,regimes in x["expected"].items():
                for r,want in regimes.items():
                    with self.subTest(id=x["id"],year=y,regime=r):
                        self.assertEqual(expected(p,y,r=="new"),want)
                        for f in (rules,compiled):
                            answer=f(p,y,r)
                            self.assertEqual(answer["tax"],want)
                            self.assertTrue(audit(answer))
    def test_known_example(self):
        p=Profile(1200000,35,True)
        self.assertEqual(rules(p,"2024-25","new")["tax"],71500)
        self.assertEqual(rules(p,"2025-26","new")["tax"],0)
        self.assertEqual(rules(Profile(775000,35,True),"2024-25","new")["tax"],0)
        self.assertEqual(rules(Profile(1275000,35,True),"2025-26","new")["tax"],0)
    def test_hra_and_caps(self):
        p=Profile(gross=1500000,age=35,resident=True,hra_received=300000,hra_salary=600000,rent=240000,metro=True,c80=200000,nps=80000,medical_self=45000,medical_parents=70000,senior_parents=True,home_interest=350000,home_large_cap=True)
        t=rules(p,"2024-25","old")
        self.assertEqual(t["deductions"]["10(13A)/Rule 2A"],"180000.00")
        self.assertEqual(t["deductions"]["80C"],"150000.00")
        self.assertEqual(t["deductions"]["80CCD(1B)"],"50000.00")
        self.assertEqual(t["deductions"]["80D self/family"],"25000.00")
        self.assertEqual(t["deductions"]["80D parents"],"50000.00")
        self.assertEqual(t["deductions"]["24(b)/71(3A)"],"200000.00")
    def test_preventive_cap_and_nonresident_senior(self):
        p=Profile(1000000,65,False,medical_self=20000,medical_parents=25000,preventive_self=5000,preventive_parents=5000,senior_parents=True)
        d=rules(p,"2024-25","old")["deductions"]
        self.assertEqual(d["80D self/family"],"25000.00")
        self.assertEqual(d["80D parents"],"25000.00")
    def test_invalid(self):
        for arg in [{"gross":-1,"age":35,"resident":True},{"gross":100,"age":35,"resident":"yes"},{"gross":100000,"age":35,"resident":True,"hra_received":200000},{"gross":100,"age":35,"resident":True,"scope_confirmed":False}]:
            with self.assertRaises(ValueError):Profile(**arg)
        with self.assertRaises(ValueError):rules(Profile(1000000,35,True),"2026-27","new")
    def test_repeat(self):
        for fn in (rules,compiled):
            p=Profile(5075001,42,True)
            outputs=[fn(p,"2025-26","new") for _ in range(10)]
            self.assertTrue(all(x==outputs[0] for x in outputs))
    def test_parser_cases(self):
        rows=json.loads((ROOT/"data/parser_cases.json").read_text())
        self.assertEqual(len(rows),50)
        for x in rows:
            with self.subTest(id=x["id"]):
                self.assertEqual(parse(x["description"])["status"],x["expected"])
    def test_parser_amounts_and_questions(self):
        result=parse("Salary 80k per month; age 27; resident; salary only; no deductions")
        self.assertEqual(result["profile"]["gross"],960000)
        self.assertEqual(result["profile"]["age"],27)
        for text,want in [("Salary 12 lakh",1200000),("Gross salary 18 LPA",1800000),("Meri salary 8 lakh hai",800000),("Gross 2 crore",20000000),("Salary 9.5 lakh",950000),("Gross ₹12,00,000",1200000)]:
            x=parse(text+", age 35, resident, salary only, no deductions")
            self.assertEqual(x["profile"]["gross"],want)
        x=parse("Salary 9 lakh, age 35, resident, salary only, 80C 1.5 lakh, no other deductions")
        self.assertEqual(x["profile"]["c80"],150000)
        self.assertEqual(rules(Profile(**x["profile"]),"2024-25","new")["tax"],33800)
        self.assertEqual(parse("I earn 10 lakh")["status"],"clarify")
        self.assertEqual(parse("Gross 12 lakh, age 30, resident, salary only, parents insurance 30k, no deductions")["status"],"clarify")
