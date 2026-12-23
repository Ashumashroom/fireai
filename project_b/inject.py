"""Seeded single-corruption trials with positional ground truth."""
from copy import deepcopy
from datetime import timedelta
import random
from .checks import KINDS,date,geo,group
def inject(rows,kind,rate,seed=311,base=None):
    if kind not in KINDS or not 0<rate<=1:raise ValueError("Invalid corruption or rate")
    out=deepcopy(rows); rng=random.Random(seed); n=len(rows); k=max(1,round(n*rate)); chosen=set()
    if not rows:return out,chosen
    if kind=="schema":
        for r in out:
            r["renamed_agency"]=r.pop("agency",None)
        return out,set(range(n))
    if kind=="date_format":
        eligible=[i for i,r in enumerate(out) if date(r.get("created_date"))]
        for i in eligible[-k:]:
            out[i]["created_date"]=date(out[i]["created_date"]).strftime("%m/%d/%Y %H:%M:%S");chosen.add(i)
        return out,chosen
    if kind=="agency_null_spike":
        by={}
        for i,r in enumerate(out):
            if r.get("descriptor") is not None:by.setdefault(r.get("agency"),[]).append(i)
        ids=max(by.values(),key=len) if by else []
        for i in rng.sample(ids,min(k,len(ids))):out[i]["descriptor"]=None;chosen.add(i)
        return out,chosen
    if kind in ("exact_duplicate","near_duplicate"):
        sources=[i for i in range(n//2) if kind=="exact_duplicate" or (out[i].get("incident_address") and date(out[i].get("created_date")))]
        targets=list(range(n//2,n))
        if not sources:return out,chosen
        rng.shuffle(sources)
        for j,i in enumerate(rng.sample(targets,min(k,len(targets),len(sources)))):
            row=deepcopy(out[sources[j]])
            if kind=="near_duplicate":
                row["unique_key"]=out[i]["unique_key"]
                row["created_date"]=(date(row["created_date"])+timedelta(seconds=30)).isoformat(timespec="milliseconds")
                if date(row.get("closed_date")):row["closed_date"]=(date(row["closed_date"])+timedelta(seconds=30)).isoformat(timespec="milliseconds")
                row["descriptor"]=(row.get("descriptor") or "")+" "
            out[i]=row;chosen.add(i)
        return out,chosen
    def eligible(r):
        if kind in ("type","swapped_geo"):return geo(r) is not None
        if kind=="time_order":return date(r.get("created_date")) is not None
        if kind=="zip_borough":return bool(base and r.get("incident_zip") in base.zip and r.get("borough") not in (None,"Unspecified") and sum(base.zip[r["incident_zip"]].values())>=3 and len(base.zip[r["incident_zip"]])<5)
        if kind=="complaint_descriptor":return bool(base and r.get("complaint_type") in base.desc and sum(base.desc[r["complaint_type"]].values())>=5)
        if kind=="resolution_status":return r.get("status") in ("Closed","Open","In Progress","Pending")
        return True
    for i in rng.sample([i for i,r in enumerate(out) if eligible(r)],min(k,sum(eligible(r) for r in out))):
        r=out[i]
        if kind=="type":r["latitude"]=str(r["latitude"])
        elif kind=="swapped_geo":r["latitude"],r["longitude"]=r["longitude"],r["latitude"]
        elif kind=="time_order":r["closed_date"]=(date(r["created_date"])-timedelta(hours=1)).isoformat(timespec="milliseconds")
        elif kind=="zip_borough":
            candidates=[b for b in ["MANHATTAN","BRONX","QUEENS","BROOKLYN","STATEN ISLAND"] if b not in base.zip[r["incident_zip"]]]
            r["borough"]=rng.choice(candidates)
        elif kind=="complaint_descriptor":
            d=[x for c,ds in base.desc.items() if c!=r["complaint_type"] for x in ds if x not in base.desc[r["complaint_type"]]]
            if not d:continue
            r["descriptor"]=rng.choice(d)
        elif kind=="resolution_status":r["resolution_description"]="The request remains open and is not yet resolved." if r["status"]=="Closed" else "The request has been closed and is fully resolved and closed."
        elif kind=="pii":
            variants=[" Contact name: Avery Example."," Contact: person@example.invalid."," Contact: (212) 555-0100."]
            r["resolution_description"]=(r.get("resolution_description") or "")+variants[len(chosen)%3]
        chosen.add(i)
    return out,chosen
