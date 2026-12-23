"""Server-side population aggregates; no full dataset download required."""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime,timezone
from pathlib import Path
import json
from .download import query,WHERE,URL
ROOT=Path(__file__).resolve().parents[1]
def main():
    conditions={"population":"true","missing_closed_date":"closed_date IS NULL","missing_descriptor":"descriptor IS NULL",
        "missing_latitude":"latitude IS NULL","missing_longitude":"longitude IS NULL","missing_incident_zip":"incident_zip IS NULL",
        "missing_resolution":"resolution_description IS NULL","closed_before_created":"closed_date < created_date",
        "swapped_coordinates":"latitude BETWEEN -75 AND -72 AND longitude BETWEEN 39 AND 42"}
    def one(item):
        k,v=item
        try:return k,int(query(**{"$select":"count(*)","$where":f"({WHERE}) AND ({v})"})[0]["count"])
        except Exception as e:return k,{"error":str(e)}
    with ThreadPoolExecutor(max_workers=3) as pool:counts=dict(pool.map(one,conditions.items()))
    out={"source":URL,"retrieved_utc":datetime.now(timezone.utc).isoformat(),"filter":WHERE,"counts":counts,"conditions":conditions}
    (ROOT/"data/population_profile.json").write_text(json.dumps(out,indent=2))
    print(out)
if __name__=="__main__":main()
