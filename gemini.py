"""Opt-in Google Gemini REST adapter; no silent offline substitute."""
import json, os, time
from dataclasses import dataclass
from urllib.request import Request,urlopen
from urllib.error import HTTPError
@dataclass
class Call:
    value: object
    seconds: float
    input_tokens: int
    output_tokens: int
    @property
    def cost(self):
        # Explicit user-provided paid tier rates. Free tier is not a scaling assumption.
        a=os.getenv("GEMINI_INPUT_USD_PER_M"); b=os.getenv("GEMINI_OUTPUT_USD_PER_M")
        return None if a is None or b is None else (self.input_tokens*float(a)+self.output_tokens*float(b))/1e6

class Gemini:
    def __init__(self):
        self.key=os.getenv("GEMINI_API_KEY")
        self.model=os.getenv("GEMINI_MODEL","gemini-3.5-flash-lite")
        self.calls=[]
        self.attempts=0
        self.failed=0
        if not self.key:raise RuntimeError("GEMINI_API_KEY is not configured; live run unavailable")
    def ask(self,system,payload):
        req=Request(f"https://generativelanguage.googleapis.com/v1beta/models/{self.model}:generateContent",
            data=json.dumps({"systemInstruction":{"parts":[{"text":system}]},"contents":[{"parts":[{"text":json.dumps(payload,ensure_ascii=False)}]}],"generationConfig":{"temperature":0,"responseMimeType":"application/json"}}).encode(),
            headers={"Content-Type":"application/json","x-goog-api-key":self.key},method="POST")
        start=time.perf_counter(); self.attempts+=1
        try:
            with urlopen(req,timeout=120) as f:r=json.load(f)
            usage=r.get("usageMetadata",{})
            if not r.get("candidates"):
                raise ValueError("No Gemini candidates: " + str(r.get("promptFeedback",{}).get("blockReason","unknown")))
            if not r["candidates"][0].get("content",{}).get("parts"):
                raise ValueError("No response content: " + str(r["candidates"][0].get("finishReason","unknown")))
            text="".join(z.get("text","") for z in r["candidates"][0]["content"]["parts"] if not z.get("thought"))
            call=Call(json.loads(text),time.perf_counter()-start,usage.get("promptTokenCount",0),usage.get("candidatesTokenCount",0)+usage.get("thoughtsTokenCount",0))
            self.calls.append(call)
            return call
        except HTTPError as e:
            self.failed+=1
            try:
                message=str(json.loads(e.read()).get("error",{}).get("message","Unknown provider error"))
            except (ValueError, AttributeError, TypeError):
                message="Unable to decode provider error"
            raise RuntimeError(f"Gemini HTTP {e.code}: {message.replace(self.key,'[REDACTED]')[:500]}") from None
        except Exception as e:
            self.failed+=1
            message=str(e).replace(self.key,"[REDACTED]")[:500]
            raise RuntimeError(f"Gemini error: {type(e).__name__}: {message}") from None
