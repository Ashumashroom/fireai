"""Hand-coded tax calculator. Decimal prevents float rounding surprises."""
from decimal import Decimal as D
from .model import round10, amount, validate_year

def calculate(p,year,regime):
    validate_year(year)
    if regime not in ("old","new"): raise ValueError("Invalid regime")
    new=regime=="new"
    deductions={}
    def take(clause,eligible):
        deductions[clause]=min(max(D(0),D(p.gross)-sum(deductions.values())),D(eligible))
    if not new:
        take("10(13A)/Rule 2A",max(D(0),min(p.hra_received,D(p.rent)-D(p.hra_salary)/10,D(p.hra_salary)*(D(".5") if p.metro else D(".4")))))
    take("16(ia)",75000 if new else 50000)
    if not new:
        take("24(b)/71(3A)",min(p.home_interest,200000 if p.home_large_cap else 30000))
        take("80C",min(p.c80,150000))
        take("80CCD(1B)",min(p.nps,50000))
        cap1=50000 if p.senior_self or (p.resident and p.age>=60) else 25000
        cap2=50000 if p.senior_parents else 25000
        m1=min(cap1,p.medical_self)
        m2=min(cap2,p.medical_parents)
        check1=min(cap1-m1,p.preventive_self,5000)
        check2=min(cap2-m2,p.preventive_parents,5000-check1)
        take("80D self/family",m1+check1)
        take("80D parents",m2+check2)
    unrounded=D(p.gross)-sum(deductions.values())
    taxable=round10(unrounded)
    if not new:
        threshold=500000 if p.resident and p.age>=80 else 300000 if p.resident and p.age>=60 else 250000
        slabs=[(threshold,0),(500000,5),(1000000,20),(None,30)]
        rebate_limit,rebate_cap=500000,12500
    elif year=="2024-25":
        slabs=[(300000,0),(700000,5),(1000000,10),(1200000,15),(1500000,20),(None,30)]
        rebate_limit,rebate_cap=700000,25000
    else:
        slabs=[(400000,0),(800000,5),(1200000,10),(1600000,15),(2000000,20),(2400000,25),(None,30)]
        rebate_limit,rebate_cap=1200000,60000
    def slab(x):
        rows=[]; lower=0
        for upper,rate in slabs:
            portion=max(0,min(x,upper if upper is not None else x)-lower)
            rows.append({"from":lower,"to":upper,"rate_pct":rate,"tax":D(portion)*rate/100})
            if upper is None: break
            lower=upper
        return rows
    lines=slab(taxable)
    base=sum(x["tax"] for x in lines)
    rebate=D(0)
    if p.resident:
        if taxable<=rebate_limit: rebate=min(base,rebate_cap)
        elif new: rebate=max(D(0),base-(taxable-rebate_limit))
    after=base-rebate
    bands=[(5000000,10),(10000000,15),(20000000,25)]
    if not new: bands.append((50000000,37))
    surcharge=D(0); relief=D(0); previous=0
    for edge,rate in bands:
        if taxable<=edge:break
        surcharge=after*rate/100
        at_edge=sum(x["tax"] for x in slab(edge))*(1+D(previous)/100)
        relief=max(D(0),after+surcharge-at_edge-(taxable-edge))
        previous=rate
    cess=(after+surcharge-relief)*D(".04")
    pre=after+surcharge-relief+cess
    return {"fy":year,"regime":regime,"gross":p.gross,"deductions":{k:amount(v) for k,v in deductions.items()},
            "income_before_rounding":amount(unrounded),"taxable_income":taxable,"slab_clause":"115BAC(1A)" if new else "Finance Act First Schedule",
            "slabs":[dict(x,tax=amount(x["tax"])) for x in lines],"base_tax":amount(base),"87A_rebate_or_relief":amount(rebate),
            "surcharge":amount(surcharge),"surcharge_marginal_relief":amount(relief),"cess_4pct":amount(cess),
            "tax_before_288B":amount(pre),"tax":round10(pre),"rounding_clauses":["288A","288B"]}
