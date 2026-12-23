"""Local-only web dashboard and JSON HTTP API using the standard library."""
import argparse
import copy
import json
import os
import time
from functools import lru_cache
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit

from app import compare, summarize
from gemini import Gemini
from project_a.model import Profile, YEARS, validate_year
from project_a.parser import parse, llm_extract
from project_a.llm import audit, calculate_text
from project_a import compiled
from project_a.benchmark import run as run_tax_benchmark
from project_b.benchmark import load_rows, split, hybrid
from project_b.checks import Baseline, KINDS

ROOT = Path(__file__).resolve().parent
STATIC = {
    "/": ("index.html", "text/html; charset=utf-8"),
    "/styles.css": ("styles.css", "text/css; charset=utf-8"),
    "/app.js": ("app.js", "text/javascript; charset=utf-8"),
    "/favicon.ico": ("favicon.svg", "image/svg+xml"),
    "/favicon.svg": ("favicon.svg", "image/svg+xml"),
}


@lru_cache(maxsize=1)
def quality_context():
    base = Baseline(split(load_rows())[0])
    report = ROOT / "artifacts/b_benchmark.json"
    policy = (json.loads(report.read_text())["policy"] if report.exists()
              else {k: "statistical" if k == "agency_null_spike" else "rule" for k in KINDS})
    return base, policy


def read_profile(data):
    if "text" in data:
        if not isinstance(data["text"], str) or len(data["text"]) > 12000:
            raise ValueError("Description must be text of up to 12,000 characters")
        result = parse(data["text"])
        if result["status"] != "ready":
            return None, result
        return Profile(**result["profile"]), None
    raw = data["profile"]
    if not isinstance(raw, dict) or raw.get("scope_confirmed") is not True:
        raise ValueError("Confirm eligibility and salary-only scope")
    return Profile(**raw), None


def require_consent(data):
    if data.get("allow_llm") is not True:
        raise ValueError("Explicitly consent to sending the description/profile to Gemini")

def text_value(data):
    text = data.get("text")
    if not isinstance(text, str) or not text.strip() or len(text) > 12000:
        raise ValueError("Enter a description of up to 12,000 characters")
    return text.strip()

def extract_response(data):
    text = text_value(data)
    require_consent(data)
    return llm_extract(text, Gemini())

def finish(result, start, client=None):
    result["elapsed_ms"] = round((time.perf_counter() - start) * 1000, 3)
    result["audit_consistent"] = {k: audit(v) for k, v in result["results"].items()}
    if result["method"] == "compiled":
        result["compiled_provenance"] = compiled.CONFIG.get("provenance", "Unknown provenance")
    if client:
        costs = [call.cost for call in client.calls]
        result["model_usage"] = {
            "calls": len(client.calls), "input_tokens": sum(c.input_tokens for c in client.calls),
            "output_tokens": sum(c.output_tokens for c in client.calls),
            "estimated_usd": sum(costs) if all(c is not None for c in costs) else None,
            "model": getattr(client, "model", "test-double"),
        }
    return result

def tax_response(data):
    fy = data["fy"]
    validate_year(fy)
    method = data.get("method", "rules")
    if method not in ("rules", "compiled", "llm", "all"):
        raise ValueError("Unknown calculation method")
    # The direct text engine sends the description and source digest straight to Gemini.
    # It never calls the hand-coded engine or compiled interpreter to produce its tax.
    if method == "llm" and "text" in data:
        require_consent(data)
        if data.get("scope_confirmed") is not True:
            raise ValueError("Confirm salary-only scope and claim eligibility")
        text = text_value(data)
        client = Gemini()
        start = time.perf_counter()
        profile, result = calculate_text(text, fy, client)
        if profile is None:
            return result
        output = finish(summarize(profile, fy, method, result), start, client)
        output["input_path"] = "direct_llm_text"
        return output
    if method in ("llm", "all"):
        require_consent(data)
    profile, clarification = read_profile(data)
    if clarification:
        return clarification
    if method != "all":
        client = Gemini() if method == "llm" else None
        start = time.perf_counter()
        return finish(compare(profile, fy, method, client), start, client)

    # Same confirmed profile and year for a fair three-engine experiment.
    # Record Gemini failure instead of substituting a local answer for Gemini.
    results = {}
    for name in ("rules", "compiled", "llm"):
        try:
            client = Gemini() if name == "llm" else None
            start = time.perf_counter()
            results[name] = finish(compare(profile, fy, name, client), start, client)
        except (RuntimeError, ValueError, TypeError, KeyError) as exc:
            results[name] = {"status":"error", "method":name, "error":str(exc)}
    if results["rules"]["status"] != "computed":
        raise RuntimeError("Hand-coded engine failed: " + results["rules"]["error"])
    output = dict(results["rules"])
    output["comparison"] = results
    output["comparison_mode"] = True
    return output

def scenario_response(data):
    """Hypothetical new-regime standard deduction, never saved or used as law."""
    fy = data["fy"]
    validate_year(fy)
    value = data["standard"]
    if type(value) is not int or not 0 <= value <= 10_000_000:
        raise ValueError("Hypothetical deduction must be an integer between 0 and 10,000,000")
    profile, clarification = read_profile(data)
    if clarification:
        return clarification
    baseline = compiled.calculate(profile, fy, "new")
    cfg = copy.deepcopy(compiled.CONFIG)
    before = cfg[fy]["standard"]
    cfg[fy]["standard"] = value
    changed = compiled.calculate(profile, fy, "new", config=cfg)
    return {"status": "hypothetical", "fy": fy, "standard_before": before,
            "standard_after": value, "baseline": baseline, "scenario": changed,
            "difference": baseline["tax"] - changed["tax"],
            "persisted": False}


class Handler(BaseHTTPRequestHandler):
    def send_bytes(self, code, body, content_type):
        self.send_response(code)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Security-Policy",
                         "default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; "
                         "img-src 'self' data:; connect-src 'self'; frame-ancestors 'none'; base-uri 'none'")
        self.end_headers()
        self.wfile.write(body)

    def send_json(self, code, obj):
        self.send_bytes(code, json.dumps(obj, ensure_ascii=False).encode(), "application/json; charset=utf-8")

    def local_host(self):
        return self.headers.get("Host", "").split(":")[0] in ("127.0.0.1", "localhost")

    def do_GET(self):
        if not self.local_host():
            self.send_json(403, {"error": "Localhost requests only"})
            return
        path = urlsplit(self.path).path
        if path in STATIC:
            name, mime = STATIC[path]
            try:
                self.send_bytes(200, (ROOT / "frontend" / name).read_bytes(), mime)
            except FileNotFoundError:
                self.send_json(404, {"error": "Frontend asset not found"})
        elif path == "/health":
            self.send_json(200, {"status": "ok"})
        elif path == "/api/options":
            self.send_json(200, {"years": list(YEARS), "gemini_configured": bool(os.getenv("GEMINI_API_KEY")),
                                 "standard_deductions": {y: compiled.CONFIG[y]["standard"] for y in YEARS},
                                 "scope": "salary-only", "compiled_provenance": compiled.CONFIG.get("provenance"),
                                 "gemini_model": os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite")})
        elif path == "/api/benchmark":
            report = ROOT / "artifacts/a_benchmark.json"
            if not report.exists():
                self.send_json(404, {"error": "No saved benchmark; run the offline benchmark."})
            else:
                self.send_json(200, json.loads(report.read_text()))
        else:
            self.send_json(404, {"error": "Unknown endpoint"})

    def do_POST(self):
        try:
            if not self.local_host():
                self.send_json(403, {"error": "Localhost requests only"})
                return
            origin = self.headers.get("Origin")
            if origin and (urlsplit(origin).scheme != "http" or urlsplit(origin).netloc != self.headers.get("Host")):
                self.send_json(403, {"error": "Cross-origin requests are not permitted"})
                return
            if self.headers.get_content_type() != "application/json":
                self.send_json(415, {"error": "Content-Type application/json required"})
                return
            length = int(self.headers.get("Content-Length", 0))
            if not 0 < length <= 2_000_000:
                self.send_json(413, {"error": "Invalid or excessive body"})
                return
            data = json.loads(self.rfile.read(length))
            if not isinstance(data, dict):
                raise ValueError("JSON object required")
            path = urlsplit(self.path).path
            if path == "/tax":
                self.send_json(200, tax_response(data))
            elif path == "/api/extract":
                self.send_json(200, extract_response(data))
            elif path == "/api/scenario":
                self.send_json(200, scenario_response(data))
            elif path == "/api/benchmark/run":
                self.send_json(200, run_tax_benchmark())
            elif path == "/quality":
                rows = data["rows"]
                if (not isinstance(rows, list) or len(rows) > 10000 or
                        not all(isinstance(x, dict) and all(v is None or type(v) in (str,int,float,bool)
                                for v in x.values()) for x in rows)):
                    raise ValueError("Expected up to 10000 JSON objects with scalar fields")
                base, policy = quality_context()
                alerts = hybrid(rows, base, policy)
                self.send_json(200, {"row_count": len(rows), "alerts": [a.json() for a in alerts]})
            else:
                self.send_json(404, {"error": "Unknown endpoint"})
        except (ValueError, KeyError, TypeError, AttributeError) as exc:
            self.send_json(400, {"error": str(exc)})
        except RuntimeError as exc:
            self.send_json(503, {"error": str(exc)})
        except Exception:
            self.send_json(500, {"error": "Request could not be completed. Check the local server."})

    def log_message(self, *args):
        pass


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--port", type=int, default=8080)
    args = p.parse_args()
    print(f"TaxLab: http://127.0.0.1:{args.port}", flush=True)
    ThreadingHTTPServer(("127.0.0.1", args.port), Handler).serve_forever()
