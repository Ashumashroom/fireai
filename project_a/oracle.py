"""Independent piecewise tax reference for frozen fixtures; not an official calculator."""
from fractions import Fraction as F
from .model import Profile

def nearest10(n): return int((n+5)//10)*10

def expected(p,year,new):
    if new:
        t=nearest10(max(0,p.gross-75000))
        if year=="2024-25":
            def base(x):
                if x<=300000:return 0
                if x<=700000:return F(x-300000,20)
                if x<=1000000:return 20000+F(x-700000,10)
                if x<=1200000:return 50000+F(3*(x-1000000),20)
                if x<=1500000:return 80000+F(x-1200000,5)
                return 140000+F(3*(x-1500000),10)
            limit,rebate=700000,25000
        else:
            def base(x):
                if x<=400000:return 0
                if x<=800000:return F(x-400000,20)
                if x<=1200000:return 20000+F(x-800000,10)
                if x<=1600000:return 60000+F(3*(x-1200000),20)
                if x<=2000000:return 120000+F(x-1600000,5)
                if x<=2400000:return 200000+F(x-2000000,4)
                return 300000+F(3*(x-2400000),10)
            limit,rebate=1200000,60000
    else:
        hra=max(0,min(p.hra_received,p.rent-F(p.hra_salary,10),F(p.hra_salary*(5 if p.metro else 4),10)))
        h=min(p.home_interest,200000 if p.home_large_cap else 30000)
        cap1=50000 if p.senior_self or (p.resident and p.age>=60) else 25000
        cap2=50000 if p.senior_parents else 25000
        m1=min(cap1,p.medical_self)
        m2=min(cap2,p.medical_parents)
        m1,m2=m1+min(5000, min(cap1-m1,p.preventive_self)+min(cap2-m2,p.preventive_parents)),m2
        t=nearest10(max(0,p.gross-hra-50000-h-min(p.c80,150000)-min(p.nps,50000)-m1-m2))
        exemption=500000 if p.resident and p.age>=80 else 300000 if p.resident and p.age>=60 else 250000
        def base(x):
            return F(max(0,min(x,500000)-exemption),20)+F(max(0,min(x,1000000)-500000),5)+F(max(0,x-1000000)*3,10)
        limit,rebate=500000,12500
    tax=base(t)
    if p.resident:
        if t<=limit:tax=max(0,tax-rebate)
        elif new:tax=min(tax,t-limit)
    bands=[(5000000,F(1,10)),(10000000,F(15,100)),(20000000,F(1,4))]
    if not new:bands.append((50000000,F(37,100)))
    prev=0
    for bound,rate in bands:
        if t>bound:
            upper=base(bound)*(1+prev)+t-bound
            total=min(tax*(1+rate),upper)
            prev=rate
        else:break
    if not any(t>b for b,_ in bands):total=tax
    return nearest10(total*F(104,100))
