"""One command runs tests, all offline experiments and regenerates reports."""
import argparse,json,platform,subprocess,sys
from pathlib import Path
from project_a.benchmark import run as run_a
from project_b.benchmark import run as run_b
from reports import generate
from gemini import Gemini
ROOT=Path(__file__).resolve().parent
def main():
    p=argparse.ArgumentParser()
    p.add_argument("--live-a",action="store_true");p.add_argument("--live-b",action="store_true");p.add_argument("--live-hybrid",action="store_true",help="Also measure live hybrid advisory on whole small batches")
    p.add_argument("--llm-cases",type=int,default=12,help="0 = every case/year/regime; may exceed free quota")
    p.add_argument("--llm-batch",type=int,default=60)
    p.add_argument("--rate",type=float,default=.1);p.add_argument("--seed",type=int,default=311)
    args=p.parse_args()
    if not 0<args.rate<=1 or args.llm_cases<0 or args.llm_batch<10:p.error("invalid rate/case/batch limits")
    subprocess.run([sys.executable,"-m","unittest","discover","-s","tests","-v"],cwd=ROOT,check=True)
    ca=Gemini() if args.live_a else None;cb=Gemini() if args.live_b or args.live_hybrid else None
    a=run_a(ca,args.llm_cases);b=run_b(args.rate,args.seed,cb,args.llm_batch,args.live_hybrid)
    artifacts=ROOT/"artifacts";artifacts.mkdir(exist_ok=True)
    for name,obj in [("a_benchmark",a),("b_benchmark",b)]: (artifacts/(name+".json")).write_text(json.dumps(obj,indent=2),encoding="utf-8")
    generate(a,b)
    print("Reports regenerated: RESULTS_A.md, RESULTS_B.md, DECISION_MATRIX.md.")
    print("Parser:",a["parser"]["status_correct"],"/",a["parser"]["cases"],"Official calculator checks:",a["official_calculator"])
    for method,years in a["results"].items():
        if years:print(method,{y:(v["exact"],v["attempted"]) for y,v in years.items()})
    print("B selected policy:",b["policy"])
if __name__=="__main__":main()
