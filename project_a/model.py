from dataclasses import dataclass, asdict, fields
from decimal import Decimal, ROUND_HALF_UP

YEARS=("2024-25","2025-26")
@dataclass(frozen=True)
class Profile:
    gross: int
    age: int
    resident: bool
    hra_received: int=0
    hra_salary: int=0
    rent: int=0
    metro: bool=False
    c80: int=0
    nps: int=0
    medical_self: int=0
    medical_parents: int=0
    senior_self: bool=False
    senior_parents: bool=False
    preventive_self: int=0
    preventive_parents: int=0
    home_interest: int=0
    home_large_cap: bool=False
    scope_confirmed: bool=True

    def __post_init__(self):
        for f in fields(self):
            v=getattr(self,f.name)
            isbool=f.name in {"resident","metro","senior_self","senior_parents","home_large_cap","scope_confirmed"}
            if isbool and type(v) is not bool: raise ValueError(f"{f.name}: boolean required")
            if not isbool and (type(v) is not int or v<0): raise ValueError(f"{f.name}: nonnegative integer rupees required")
        if not self.scope_confirmed: raise ValueError("Confirm eligibility and salary-only scope")
        if self.age>120: raise ValueError("Invalid age")
        if self.hra_received+self.hra_salary>self.gross: raise ValueError("HRA and HRA salary exceed gross salary")
        if self.hra_received and self.rent and not self.hra_salary: raise ValueError("HRA salary needed")
        if self.resident and self.age>=60 and not self.senior_self and self.medical_self: raise ValueError("Confirm senior self/family flag")

    def json(self): return asdict(self)

def round10(x):
    return int((Decimal(x)/10).quantize(Decimal("1"),rounding=ROUND_HALF_UP)*10)
def amount(x): return str(Decimal(x).quantize(Decimal(".01"),rounding=ROUND_HALF_UP))
def validate_year(year):
    if year not in YEARS: raise ValueError("Unsupported financial year")
