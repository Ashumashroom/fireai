"""Optional real-browser smoke test: requires Playwright and Chromium.
Provider outputs are fakes for routing/UI checks, not measured LLM results.
Run: python -m tests.browser_smoke
"""
import os
from http.server import ThreadingHTTPServer
from threading import Thread
from unittest.mock import patch
from playwright.sync_api import sync_playwright, expect
from gemini import Call
from project_a.model import Profile
from project_a.rules import calculate
from server import Handler

DESCRIPTION = "Annual gross salary 12 lakh, age 35, resident, salary only, no deductions"
EXTRACTION = {
    "fields": {"gross": {"value":1200000,"evidence":"Annual gross salary 12 lakh"},
               "age":{"value":35,"evidence":"age 35"},
               "resident":{"value":True,"evidence":"resident"}},
    "salary_basis":"annual_gross","no_claims_evidence":"no deductions",
    "questions":[],"unresolved_fields":[]
}

class FakeGemini:
    model = "browser-test-fake"
    def __init__(self): self.calls=[]
    def ask(self, instruction, payload):
        if "rules" in payload and "text" in payload:
            value={"extraction":EXTRACTION,"results":{r:calculate(Profile(1200000,35,True),payload["fy"],r) for r in ("old","new")}}
        elif "rules" in payload:
            value=calculate(Profile(**payload["profile"]),payload["fy"],payload["regime"])
        else:
            value=EXTRACTION
        call=Call(value,0.01,20,10)
        self.calls.append(call)
        return call

def run():
    server=ThreadingHTTPServer(("127.0.0.1",0),Handler)
    thread=Thread(target=server.serve_forever,daemon=True);thread.start()
    try:
        with patch("server.Gemini",FakeGemini), patch.dict(os.environ,{"GEMINI_API_KEY":"fake-browser-test-only"}), sync_playwright() as pw:
            launch={"headless":True,"args":["--no-sandbox"]}
            if os.path.exists("/usr/bin/chromium"):launch["executable_path"]="/usr/bin/chromium"
            browser=pw.chromium.launch(**launch)
            page=browser.new_page(viewport={"width":1440,"height":1000})
            errors=[];page.on("pageerror",lambda e:errors.append(str(e)))
            page.goto(f"http://127.0.0.1:{server.server_port}/")
            expect(page.locator("#new-tax")).to_have_text("₹71,500")
            expect(page.locator("#answer-title")).to_contain_text("New regime")
            # Same confirmed profile, all engines. Detail button changes displayed engine.
            page.select_option("#method","all")
            page.check("#llm-consent")
            page.click("#calculate")
            expect(page.locator("#engine-rows tr")).to_have_count(3)
            expect(page.locator("#engine-rows")).to_contain_text("Direct Gemini")
            page.locator("#engine-rows tr").nth(2).get_by_role("button",name="View").click()
            expect(page.locator("#result-meta")).to_contain_text("Direct Gemini")
            # Direct raw text: no intermediate form needed.
            page.select_option("#method","llm")
            page.click("#text-tab")
            page.fill("#description",DESCRIPTION)
            page.click("#calculate")
            expect(page.locator("#new-tax")).to_have_text("₹71,500")
            expect(page.locator("#result-meta")).to_contain_text("Direct Gemini")
            expect(page.locator("#engine-comparison")).to_be_hidden()
            # LLM extraction, human review, deterministic arithmetic.
            page.select_option("#method","rules")
            page.click("#calculate")
            expect(page.locator("#clarification")).to_be_visible()
            page.click("#review-partial")
            expect(page.locator("#gross")).to_have_value("12,00,000")
            expect(page.locator("#scope")).not_to_be_checked()
            page.check("#scope")
            page.click("#calculate")
            expect(page.locator("#new-tax")).to_have_text("₹71,500")
            expect(page.locator("#result-meta")).to_contain_text("Hand-coded")
            # Responsive width should not create horizontal page overflow.
            page.set_viewport_size({"width":390,"height":844})
            assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth + 1")
            assert not errors, errors
            browser.close()
        print("Browser smoke passed: compare, direct raw LLM, extraction/review, local calculation, responsive layout")
    finally:
        server.shutdown();server.server_close();thread.join(timeout=3)
if __name__=="__main__":run()
