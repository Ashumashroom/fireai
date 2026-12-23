"""Local CLI for tax advice, corruption injection, quality checks and rule compilation."""
import argparse,json,sys
from pathlib import Path
from project_a.model import Profile,YEARS
from project_a import rules,compiled,llm,parser
from project_b.benchmark import load_rows,split,hybrid
from project_b.checks import KINDS,Baseline
from project_b.inject import inject
from gemini import Gemini
ROOT=Path(__file__).resolve().parent

def printjson(x):print(json.dumps(x,indent=2,ensure_ascii=False))
def summarize(p, year, method, results):
    a,b=results["old"]["tax"],results["new"]["tax"]
    return {"status":"computed","fy":year,"recommendation":"old" if a<b else "new" if b<a else "tie",
            "saving":abs(a-b),"method":method,"results":results,"experimental":method=="llm",
            "profile":p.json()}

def compare(p,year,method="rules",client=None):
    f={"rules":rules.calculate,"compiled":compiled.calculate,"llm":lambda p,y,r:llm.calculate(p,y,r,client)}[method]
    results={x:f(p,year,x) for x in ("old","new")}
    return summarize(p,year,method,results)
def gate_candidate(path):
    cfg=compiled.load(path)
    cases=json.loads((ROOT/"data/tax_cases.json").read_text());bad=[];n=0
    for x in cases:
        for y,regimes in x["expected"].items():
            for r,want in regimes.items():
                n+=1;got=compiled.calculate(Profile(**x["profile"]),y,r,cfg)["tax"]
                if got!=want:bad.append({"id":x["id"],"fy":y,"regime":r,"got":got,"expected":want})
    return {"checks":n,"failures":bad,"human_review_required":True}
def main():
    p=argparse.ArgumentParser(description=__doc__);sub=p.add_subparsers(dest="command",required=True)
    a=sub.add_parser("tax");g=a.add_mutually_exclusive_group(required=True);g.add_argument("--text");g.add_argument("--profile",type=Path)
    a.add_argument("--fy",choices=YEARS,required=True);a.add_argument("--method",choices=["rules","compiled","llm"],default="rules")
    a.add_argument("--confirm-scope",action="store_true",help="Explicitly confirm salary-only scope and eligibility for raw Gemini text")
    ex=sub.add_parser("extract");ex.add_argument("--text",required=True)
    b=sub.add_parser("quality");b.add_argument("--input",type=Path);b.add_argument("--kind",choices=KINDS);b.add_argument("--rate",type=float,default=.1);b.add_argument("--max-rows",type=int,default=100);b.add_argument("--live-advisory",action="store_true")
    c=sub.add_parser("compile");c.add_argument("--out",type=Path,default=ROOT/"artifacts/gemini_candidate.json")
    v=sub.add_parser("validate-candidate");v.add_argument("path",type=Path)
    approve=sub.add_parser("approve-candidate")
    approve.add_argument("path",type=Path)
    approve.add_argument("--reviewed",action="store_true",required=True,help="I manually reviewed the actual candidate against official rules")
    args=p.parse_args()
    if args.command=="tax":
        if args.text and args.method=="llm":
            if not args.confirm_scope:raise ValueError("Use --confirm-scope only after confirming salary-only scope and eligibility")
            profile, result=llm.calculate_text(args.text,args.fy,Gemini())
            printjson(summarize(profile,args.fy,"llm",result) if profile else result)
            return
        if args.text:
            parsed=parser.parse(args.text)
            if parsed["status"]!="ready":printjson(parsed);return
            profile=Profile(**parsed["profile"])
        else:profile=Profile(**json.loads(args.profile.read_text()))
        printjson(compare(profile,args.fy,args.method,Gemini() if args.method=="llm" else None))
    elif args.command=="extract":printjson(parser.llm_extract(args.text,Gemini()))
    elif args.command=="quality":
        train,_,test=split(load_rows());base=Baseline(train)
        rows=json.loads(args.input.read_text()) if args.input else test[:args.max_rows]
        if args.kind:rows,truth=inject(rows,args.kind,args.rate,311,base)
        else:truth=set()
        benchmark=ROOT/"artifacts/b_benchmark.json"
        policy=json.loads(benchmark.read_text())["policy"] if benchmark.exists() else {k:"statistical" if k=="agency_null_spike" else "rule" for k in KINDS}
        client=Gemini() if args.live_advisory else None
        alerts=hybrid(rows,base,policy,client)
        hard={"schema","type","date_format","swapped_geo","exact_duplicate","time_order","pii"}
        quarantine=sorted({a.index for a in alerts if a.kind in hard and a.family!="llm_advisory"})
        printjson({"rows":len(rows),"injected_indices":sorted(truth),"quarantine_indices":quarantine,"review_indices":sorted({a.index for a in alerts}-set(quarantine)),"alerts":[a.json() for a in alerts],"live_calls":len(client.calls) if client else 0})
    elif args.command=="compile":
        args.out.parent.mkdir(parents=True,exist_ok=True)
        path=llm.compile_candidate(args.out,Gemini());printjson(gate_candidate(path))
    elif args.command=="approve-candidate":
        gate=gate_candidate(args.path)
        if gate["failures"]:raise ValueError("Candidate failed fixture gate; not activated")
        cfg=compiled.load(args.path)
        if not cfg.get("provenance","").startswith("Gemini-generated candidate"):
            raise ValueError("Only a Gemini-generated candidate can be activated with this command")
        cfg["provenance"]="Gemini-generated rules; user attested manual review; passed "+str(gate["checks"])+" fixture checks."
        tmp=compiled.PATH.with_suffix(".tmp")
        tmp.write_text(json.dumps(cfg,indent=2)+"\n")
        tmp.replace(compiled.PATH)
        printjson({"activated":True,"checks":gate["checks"],"restart_server":True})
    else:printjson(gate_candidate(args.path))
if __name__=="__main__":
    try:main()
    except (ValueError,RuntimeError,TypeError,OSError,KeyError) as e:
        print(json.dumps({"status":"error","message":str(e)}),file=sys.stderr);sys.exit(2)
