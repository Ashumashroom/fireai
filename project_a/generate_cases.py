"""Freeze test cases independently of the production engines."""
import json, random
from dataclasses import replace
from pathlib import Path
from .model import Profile, YEARS
from .oracle import expected

def generate():
    cases=[]
    def add(name,p):
        cases.append({"id":f"A{len(cases)+1:03d}","label":name,"profile":p.json(),"expected":{y:{"old":expected(p,y,False),"new":expected(p,y,True)} for y in YEARS}})
    for threshold in [0,250000,300000,400000,500000,700000,800000,1000000,1200000,1500000,1600000,1800000,2000000,2400000,5000000,10000000,20000000,50000000]:
        for std in [50000,75000]:
            for delta in [-11,-5,-1,0,1,5,11]:
                add(f"threshold {threshold}, deduction {std}, offset {delta}",Profile(max(0,threshold+std+delta),35,True))
    for threshold in [722220,1270580,5090000,10100000,20200000,50700000]:
        for delta in [-15,-5,0,5,15]:
            add("marginal relief transition",Profile(threshold+75000+delta,35,True))
    for gross in [0,1,49999,50000,50001,74999,75000,75001]:
        add("low salary standard deduction cap",Profile(gross,25,True))
    for age in [59,60,79,80]:
        for resident in [True,False]:
            add("age/residency",Profile(550010,age,resident))
    for field,cap in [("c80",150000),("nps",50000),("medical_self",25000),("medical_parents",50000),("home_interest",200000),("preventive_self",5000)]:
        for delta in [-1,0,1,50000]:
            add(field+" cap",replace(Profile(1400000,35,True, senior_parents=True,home_large_cap=True),**{field:cap+delta}))
    for metro in [False,True]:
        for rent in [0,59999,60000,60001,200000,600000]:
            add("HRA limit",Profile(1600000,45,True,hra_received=400000,hra_salary=600000,rent=rent,metro=metro))
    r=random.Random(311)
    for i in range(40):
        add("seeded mixed deductions",Profile(r.randint(800000,9000000),r.randint(20,59),True,hra_received=100000,hra_salary=400000,rent=r.randrange(0,500000),metro=bool(i%2),c80=r.randrange(0,200000),nps=r.randrange(0,80000),medical_self=r.randrange(0,50000),medical_parents=r.randrange(0,70000),senior_parents=bool(i%3),home_interest=r.randrange(0,250000),home_large_cap=bool(i%2)))
    return cases

if __name__=="__main__":
    root=Path(__file__).resolve().parents[1]
    (root/"data/tax_cases.json").write_text(json.dumps(generate(),indent=2))
    print(len(generate()),"frozen cases")
