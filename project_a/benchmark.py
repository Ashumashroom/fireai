import csv,json,time,statistics,random
from pathlib import Path
from .model import Profile,YEARS
from .rules import calculate as rules
from .compiled import calculate as compiled
from .llm import audit,calculate as llm
from .parser import parse
ROOT=Path(__file__).resolve().parents[1]
def percentile(xs,q):
    return sorted(xs)[min(len(xs)-1,int(q*(len(xs)-1)))] if xs else None
def evaluate(name,fn,cases,client=None):
    output={}
    for year in YEARS:
        values=[];lat=[];correct=auditable=errors=silent=0;errors_list=[];start=len(client.calls) if client else 0
        for case in cases:
            p=Profile(**case["profile"])
            for regime,want in case["expected"][year].items():
                before=time.perf_counter()
                try:
                    got=fn(p,year,regime);ok=got["tax"]==want;traced=audit(got)
                    correct+=ok;auditable+=traced;silent+=not ok
                    if not ok:errors_list.append({"id":case["id"],"regime":regime,"expected":want,"actual":got["tax"],"silent":True})
                except Exception as exc:
                    errors+=1;errors_list.append({"id":case["id"],"regime":regime,"error":str(exc),"silent":False})
                lat.append((time.perf_counter()-before)*1000)
                if client and errors:break
            if client and errors:break
        attempted=len(lat)
        # Fixed 10 independent calls to same profile; no cache.
        repeat_case=cases[len(cases)//2]; repeats=[]
        if not (client and errors):
            for j in range(10):
                try:repeats.append(fn(Profile(**repeat_case["profile"]),year,"new")["tax"])
                except Exception:break
        calls=client.calls[start:] if client else []
        costs=[x.cost for x in calls]
        output[year]={"cases":len(cases),"planned":2*len(cases),"attempted":attempted,"exact":correct,"accuracy":correct/attempted if attempted else None,
                      "audit_consistent":auditable,"errors":errors,"silent_wrong":silent,"p50_ms":percentile(lat,.5),"p95_ms":percentile(lat,.95),
                      "repeat_10":repeats,"deterministic_10":len(repeats)==10 and len(set(repeats))==1,
                      "api_usd_per_1000_calls":0 if not client else (sum(costs)*1000/len(costs) if costs and all(x is not None for x in costs) else None),
                      "input_tokens":sum(x.input_tokens for x in calls),"output_tokens":sum(x.output_tokens for x in calls),"total_elapsed_ms":sum(lat),"failures":errors_list}
    return output

def official_sheet(cases,path):
    if path.exists():return
    # Spread 30 cases across the frozen suite and salary ranges.
    picks=[cases[round(i*(len(cases)-1)/29)] for i in range(30)]
    with path.open("w",newline="") as f:
        w=csv.DictWriter(f,fieldnames=["id","fy","profile_json","expected_old","expected_new","official_old","official_new","evidence","checked_date"])
        w.writeheader()
        for x in picks:w.writerow({"id":x["id"],"fy":"2024-25","profile_json":json.dumps(x["profile"]),"expected_old":x["expected"]["2024-25"]["old"],"expected_new":x["expected"]["2024-25"]["new"]})
def official_summary(path):
    with path.open(newline="") as stream:
        rows=list(csv.DictReader(stream))
    checked=[r for r in rows if r["official_old"] and r["official_new"] and r["evidence"] and r["checked_date"]]
    match=sum(int(r["official_old"])==int(r["expected_old"]) and int(r["official_new"])==int(r["expected_new"]) for r in checked)
    return {"planned":len(rows),"checked":len(checked),"matched":match}
def run(client=None,limit=12):
    cases=json.loads((ROOT/"data/tax_cases.json").read_text());fixture=json.loads((ROOT/"data/parser_cases.json").read_text())
    sheet=ROOT/"data/official_calculator_checks.csv";official_sheet(cases,sheet)
    report={"hand_coded":evaluate("rules",rules,cases),"compiled":evaluate("compiled",compiled,cases)}
    if client:
        sampled=cases if limit==0 else [cases[round(i*(len(cases)-1)/max(1,min(limit,len(cases))-1))] for i in range(min(limit,len(cases)))]
        report["llm_query"]=evaluate("llm",lambda p,y,r:llm(p,y,r,client),sampled,client)
    else:report["llm_query"]=None
    parser_rows=[{"id":x["id"],"expected":x["expected"],"actual":parse(x["description"])["status"]} for x in fixture]
    # Stale-law control: deliberately run FY24 rules on new FY fixtures; silent mismatches.
    stale={}
    for label,fn in [("hand_coded",rules),("compiled",compiled)]:
        count=0;elapsed=time.perf_counter()
        for x in cases:
            p=Profile(**x["profile"])
            count+=fn(p,"2024-25","new")["tax"]!=x["expected"]["2025-26"]["new"]
        stale[label]={"silent_wrong_if_stale_new_regime":count,"cases":len(cases),"regression_replay_seconds":time.perf_counter()-elapsed}
    return {"results":report,"parser":{"cases":len(fixture),"status_correct":sum(x["actual"]==x["expected"] for x in parser_rows),"rows":parser_rows},"official_calculator":official_summary(sheet),"stale_law_control":stale}
