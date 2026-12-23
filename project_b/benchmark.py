"""Calibration/test separation; labels are deliberately injected corruption only."""
import json,random,time,statistics,hashlib
from collections import Counter
from pathlib import Path
from .checks import KINDS,Baseline,rules,statistical,llm_review,Alert,PHONE,EMAIL,NAME,texts
from .inject import inject
ROOT=Path(__file__).resolve().parents[1]
FILE=ROOT/"data/nyc_2023_sample.json"

def load_rows(path=FILE):
    path=Path(path)
    m=path.with_suffix(".manifest.json")
    raw=path.read_bytes()
    if m.exists() and json.loads(m.read_text())["sha256"]!=hashlib.sha256(raw).hexdigest():raise ValueError("Snapshot checksum mismatch")
    return json.loads(raw)
def split(rows,seed=311):
    items=list(rows);random.Random(seed).shuffle(items)
    a=int(len(items)*.6);b=int(len(items)*.8)
    return items[:a],items[a:b],items[b:]
def profile(rows,base):
    alerts=rules(rows,base)
    counts={k:len({a.index for a in alerts if a.kind==k}) for k in KINDS}
    examples={}
    for a in alerts:
        if a.kind not in examples:examples[a.kind]={"request_key_hash":hashlib.sha256(str(rows[a.index].get("unique_key")).encode()).hexdigest()[:12],"reason":a.reason}
    return {"sample_rows":len(rows),"null_counts":{k:sum(r.get(k) is None for r in rows) for k in rows[0]},
            "rule_signal_counts":counts,"examples":examples,"note":"Signals are not necessarily confirmed defects; nullable fields can be legitimate."}
def screen(rows,base):
    # Only discard incontrovertible structural defects; semantic anomalies may be
    # genuine and baseline alert rate is a proxy, not independently adjudicated FPR.
    hard={"schema","type","date_format","swapped_geo","exact_duplicate","time_order","pii"}
    bad={a.index for a in rules(rows,base) if a.kind in hard}
    return [r for i,r in enumerate(rows) if i not in bad]
def flags(alerts,k):return {a.index for a in alerts if a.kind==k}
def timed(fn,rows,base):
    t=time.perf_counter();r=fn(rows,base);return r,time.perf_counter()-t
def trial(fn,clean,base,rate,seed):
    normal,t0=timed(fn,clean,base);records=[]
    for k in KINDS:
        dirty,truth=inject(clean,k,rate,seed,base)
        found,elapsed=timed(fn,dirty,base);pred=flags(found,k);neg=len(clean)-len(truth)
        tp=len(pred&truth);fp=len(pred-truth)
        records.append({"kind":k,"n":len(dirty),"injected":len(truth),"actual_rate":len(truth)/len(dirty),"tp":tp,"fp":fp,
                        "recall":tp/len(truth) if truth else None,"precision":tp/len(pred) if pred else None,
                        "clean_alert_rate":len(flags(normal,k))/len(clean),"dirty_noninjected_alert_rate":fp/neg if neg else None,
                        "seconds":elapsed,"rows_per_sec":len(dirty)/max(elapsed,1e-9),
                        "example":next((a.reason for a in found if a.kind==k),None),
                        "clean_seconds":t0})
    return records

def hybrid(rows,base,policy,client=None,review_limit=20):
    r=rules(rows,base);s=statistical(rows,base)
    # Family is chosen per kind, based on separate calibration trials.
    alerts=[a for a in r if policy[a.kind]=="rule"]+[a for a in s if policy[a.kind]=="statistical"]
    if client:
        semantic={"complaint_descriptor","resolution_status","pii"}
        # Review disagreements + deterministic sample of otherwise unflagged rows.
        rk={(a.kind,a.index) for a in r if a.kind in semantic}
        sk={(a.kind,a.index) for a in s if a.kind in semantic}
        review=sorted({i for _,i in rk^sk})[:review_limit]
        remaining=[i for i in range(len(rows)) if i not in review]
        review+=random.Random(311).sample(remaining,min(max(0,review_limit-len(review)),max(1,len(rows)//100),len(remaining)))
        if review:
            # Preserve cheap alerts; LLM can add advisory flags only, never clear hard alerts.
            for a in llm_review([rows[i] for i in review],base,client):
                if a.kind in semantic:alerts.append(Alert(a.kind,review[a.index],a.reason,"llm_advisory"))
    seen=set();out=[]
    for a in alerts:
        if (a.kind,a.index) not in seen:out.append(a);seen.add((a.kind,a.index))
    return out

def select(calibration):
    by={f:{x["kind"]:x for x in xs} for f,xs in calibration.items()}
    policy={}
    for k in KINDS:
        # Prefer rules on equal utility, as they are inspectable and cheap.
        def score(f):
            x=by[f][k];return (x["recall"] or 0)-2*x["clean_alert_rate"]
        policy[k]="statistical" if score("statistical")>score("rule")+0.02 else "rule"
    return policy

def live_trials(clean,base,client,rate,seed,limit):
    # Small whole batches retain duplicates/schema context, and budget is explicit.
    batch=clean[:limit]
    start=len(client.calls)
    try:normal=llm_review(batch,base,client); normal_error=None
    except Exception as e:normal=[];normal_error=str(e)
    results=[]
    for k in KINDS:
        dirty,truth=inject(batch,k,rate,seed,base); before=len(client.calls);t=time.perf_counter()
        try:
            pred=flags(llm_review(dirty,base,client),k);err=None
        except Exception as e:pred=set();err=str(e)
        elapsed=time.perf_counter()-t
        calls=client.calls[before:]; costs=[x.cost for x in calls]
        results.append({"kind":k,"n":len(batch),"injected":len(truth),"tp":len(pred&truth) if not err else None,
                        "recall":len(pred&truth)/len(truth) if truth and not err else None,
                        "precision":len(pred&truth)/len(pred) if pred and not err else None,
                        "clean_alert_rate":len(flags(normal,k))/len(batch) if not normal_error else None,
                        "seconds":elapsed,"rows_per_sec":len(batch)/elapsed,
                        "api_usd_per_million_rows":sum(costs)*1e6/len(batch) if costs and all(v is not None for v in costs) else None,
                        "input_tokens":sum(c.input_tokens for c in calls),"output_tokens":sum(c.output_tokens for c in calls),"error":err,"clean_error":normal_error})
        # Stop quickly when quota/auth/network fails; unrun checks are not zero scores.
        if err:break
    return results

def run(rate=.1,seed=311,client=None,live_batch=60,live_hybrid=False):
    raw=load_rows();train,cal,test=split(raw,seed);base=Baseline(train)
    cal=screen(cal,base);test=screen(test,base)
    calibration={n:trial(f,cal,base,rate,seed) for n,f in [("rule",rules),("statistical",statistical)]}
    policy=select(calibration)
    reports={n:trial(f,test,base,rate,seed+1) for n,f in [("rule",rules),("statistical",statistical),("hybrid",lambda x,b:hybrid(x,b,policy))]}
    # Score cheap families again on identical limited batch used for live comparisons.
    live=None;matched=None;live_hybrid_results=None
    if client:
        matched={n:trial(f,test[:live_batch],base,rate,seed+1) for n,f in [("rule",rules),("statistical",statistical)]}
        live=live_trials(test,base,client,rate,seed+1,live_batch)
        if live_hybrid:
            batch=test[:live_batch];live_hybrid_results=[]
            before=len(client.calls)
            try:
                normal=hybrid(batch,base,policy,client)
                for k in KINDS:
                    dirty,truth=inject(batch,k,rate,seed+1,base);t=time.perf_counter();before=len(client.calls)
                    pred=flags(hybrid(dirty,base,policy,client),k);elapsed=time.perf_counter()-t
                    calls=client.calls[before:];cost=[x.cost for x in calls]
                    live_hybrid_results.append({"kind":k,"n":len(batch),"injected":len(truth),"tp":len(pred&truth),"recall":len(pred&truth)/len(truth) if truth else None,"clean_alert_rate":len(flags(normal,k))/len(batch),"rows_per_sec":len(batch)/elapsed,"api_usd_per_million_rows":sum(cost)*1e6/len(batch) if all(v is not None for v in cost) else None,"calls":len(calls)})
            except Exception as e:live_hybrid_results.append({"error":str(e)})
    return {"manifest":json.loads(FILE.with_suffix(".manifest.json").read_text()),"profile":profile(raw,base),
            "split":{"train":len(train),"calibration_screened":len(cal),"test_screened":len(test)},
            "rate":rate,"seed":seed,"calibration":calibration,"policy":policy,"reports":reports,
            "live_llm":live,"matched_small_batch":matched,"live_hybrid":live_hybrid_results,
            "hybrid_note":"Offline rules/statistics; live optional advisory path deliberately excluded from measured offline results."}
