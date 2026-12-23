"""Fetch reproducible month-stratified NYC 311 snapshots using the official API."""
import argparse, concurrent.futures, csv, hashlib, json, os, time
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[1]
URL = "https://data.cityofnewyork.us/resource/erm2-nwe9.json"
FIELDS = ["unique_key","created_date","closed_date","agency","complaint_type","descriptor","incident_zip","borough","status","resolution_description","latitude","longitude","incident_address"]
WHERE = "created_date >= '2023-01-01T00:00:00' AND created_date < '2024-01-01T00:00:00'"

def query(**params):
    headers = {"User-Agent": "rules-vs-llms-benchmark/1.0"}
    if os.getenv("NYC_APP_TOKEN"):
        headers["X-App-Token"] = os.environ["NYC_APP_TOKEN"]
    for attempt in range(3):
        try:
            with urlopen(Request(URL+"?"+urlencode(params),headers=headers),timeout=90) as r:
                return json.load(r)
        except Exception:
            if attempt == 2: raise
            time.sleep(2**attempt)

def month(m, size):
    start=f"2023-{m:02d}-01T00:00:00"
    end=f"2023-{m+1:02d}-01T00:00:00" if m<12 else "2024-01-01T00:00:00"
    return query(**{"$select":",".join(FIELDS),"$where":f"created_date >= '{start}' AND created_date < '{end}'","$order":"unique_key ASC","$limit":size})

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--per-month",type=int,default=500)
    p.add_argument("--out",type=Path,default=ROOT/"data/nyc_2023_sample.json")
    args=p.parse_args()
    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
        rows=[r for part in pool.map(lambda m: month(m,args.per_month), range(1,13)) for r in part]
    # API numbers are JSON strings; normalize according to the published schema.
    for i,r in enumerate(rows):
        for f in FIELDS: r.setdefault(f,None)
        for f in ("latitude","longitude"):
            if r[f] is not None:
                try: r[f]=float(r[f])
                except ValueError: pass
    args.out.parent.mkdir(parents=True,exist_ok=True)
    args.out.write_text(json.dumps(rows,ensure_ascii=False,separators=(",",":")),encoding="utf-8")
    count=query(**{"$select":"count(*)","$where":WHERE})[0]["count"]
    manifest={"source":URL,"selection":"first unique keys within each month; not random or exhaustive","per_month":args.per_month,"sample_rows":len(rows),"population_count":int(count),"retrieved_utc":datetime.now(timezone.utc).isoformat(),"sha256":hashlib.sha256(args.out.read_bytes()).hexdigest()}
    args.out.with_suffix(".manifest.json").write_text(json.dumps(manifest,indent=2))
    print(manifest)
if __name__ == "__main__": main()
