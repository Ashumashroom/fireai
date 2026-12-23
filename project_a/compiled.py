"""Restricted JSON rule DSL, no eval/exec. Run offline after review."""
import json
from decimal import Decimal as D
from pathlib import Path
from .model import round10, amount, validate_year

PATH=Path(__file__).with_name("compiled_rules.json")
def load(path=PATH):
    cfg=json.loads(Path(path).read_text())
    # Reject malformed configs before reaching the interpreter.
    for key in ("old","2024-25","2025-26"):
        c=cfg[key]
        for key2 in ("standard","rebate_limit","rebate_cap","cess_pct"):
            if type(c[key2]) is not int or c[key2]<0: raise ValueError("Invalid config "+key2)
        if c["slabs"][-1][0] is not None or any(type(r) is not int or not 0<=r<=100 for _,r in c["slabs"]): raise ValueError("Invalid slabs")
        ends=[a for a,_ in c["slabs"][:-1]]
        if ends!=sorted(set(ends)) or any(type(x) is not int or x<0 for x in ends):raise ValueError("Invalid thresholds")
        if any(type(x) is not int or type(r) is not int or x<0 or not 0<=r<=100 for x,r in c["surcharge"]):raise ValueError("Invalid surcharge")
        if [x for x,_ in c["surcharge"]]!=sorted(set(x for x,_ in c["surcharge"])):raise ValueError("Invalid surcharge order")
        if type(c["rebate_relief"]) is not bool:raise ValueError("Invalid rebate rule")
    for key,value in cfg["old"]["deduction_caps"].items():
        if type(value) is not int or value<0:raise ValueError("Invalid deduction cap "+key)
    return cfg
CONFIG=load()

def calculate(p,year,regime,config=None):
    validate_year(year)
    if regime not in ("old","new"):raise ValueError("Invalid regime")
    c=(config or CONFIG)["old" if regime=="old" else year]
    old=regime=="old"
    candidates=[]
    if old:
        hra=max(0,min(p.hra_received,D(p.rent)-D(p.hra_salary)*c["hra_rent_floor_pct"]/100,D(p.hra_salary)*c["hra_metro_pct" if p.metro else "hra_nonmetro_pct"]/100))
        candidates.append(("10(13A)/Rule 2A",hra))
    candidates.append(("16(ia)",c["standard"]))
    if old:
        d=c["deduction_caps"]
        cap1=d["senior_medical" if p.senior_self or (p.resident and p.age>=60) else "medical"]
        cap2=d["senior_medical" if p.senior_parents else "medical"]
        a,b=min(cap1,p.medical_self),min(cap2,p.medical_parents)
        a_extra=min(d["preventive"],p.preventive_self,cap1-a)
        b_extra=min(d["preventive"]-a_extra,p.preventive_parents,cap2-b)
        candidates.extend([("24(b)/71(3A)",min(p.home_interest,d["home_qualifying" if p.home_large_cap else "home"])),("80C",min(p.c80,d["c80"])),("80CCD(1B)",min(p.nps,d["nps"])),("80D self/family",a+a_extra),("80D parents",b+b_extra)])
    bal=D(p.gross); deductions={}
    for clause,v in candidates:
        accepted=min(bal,D(v)); deductions[clause]=amount(accepted); bal-=accepted
    income=round10(bal)
    slabs=[list(x) for x in c["slabs"]]
    if p.resident:
        for age,exemption in c["age_exemptions"]:
            if p.age>=age:slabs[0][0]=exemption
    def tax_lines(x):
        bounds=[0]+[a for a,_ in slabs[:-1]]
        return [{"from":lo,"to":hi,"rate_pct":rate,"tax":D(max(0,min(x,hi if hi is not None else x)-lo))*rate/100} for lo,(hi,rate) in zip(bounds,slabs)]
    def total(x):return sum(z["tax"] for z in tax_lines(x))
    base=total(income); rebate=D(0)
    if p.resident and income<=c["rebate_limit"]:rebate=min(base,c["rebate_cap"])
    elif p.resident and c["rebate_relief"]:rebate=max(D(0),base-income+c["rebate_limit"])
    after=base-rebate
    applicable=[(i,e,r) for i,(e,r) in enumerate(c["surcharge"]) if income>e]
    surcharge=relief=D(0)
    if applicable:
        i,e,r=applicable[-1]
        prev=c["surcharge"][i-1][1] if i else 0
        surcharge=after*r/100
        relief=max(D(0),after+surcharge-total(e)*(1+D(prev)/100)-(income-e))
    cess=(after+surcharge-relief)*c["cess_pct"]/100
    pre=after+surcharge-relief+cess
    return {"fy":year,"regime":regime,"gross":p.gross,"deductions":deductions,"income_before_rounding":amount(bal),"taxable_income":income,
            "slab_clause":"Finance Act First Schedule" if old else "115BAC(1A)",
            "slabs":[dict(z,tax=amount(z["tax"])) for z in tax_lines(income)],"base_tax":amount(base),"87A_rebate_or_relief":amount(rebate),"surcharge":amount(surcharge),"surcharge_marginal_relief":amount(relief),"cess_4pct":amount(cess),"tax_before_288B":amount(pre),"tax":round10(pre),"rounding_clauses":["288A","288B"]}
