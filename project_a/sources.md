# Versioned rule digest (salary-only)
Source URLs are official Income Tax Department / Finance Acts, not secondary calculators.
- FY 2024-25 (AY 2025-26): https://www.incometax.gov.in/iec/foportal/help/individual/return-applicable-3
- Finance (No. 2) Act 2024, s37 (115BAC): https://wmstatic-prd.incometaxindia.gov.in/web/guest/w/section-37-113
- Section 16(ia) standard deduction: https://wmstatic-prd.incometaxindia.gov.in/hi/w/section-16-63
- FY 2025-26 (AY 2026-27): https://www.incometax.gov.in/iec/foportal/help/individual/return-applicable-1?Id=292
- Finance Act 2025 s20 (87A): https://wmstatic-prd.incometaxindia.gov.in/web/guest/w/section-20-111
- Chapter VIA: https://www.incometax.gov.in/iec/foportal/help/all-topics/tax-payer/individual/deductions-on-which-i-get-tax-benefit
- Official calculator: https://www.incometax.gov.in/iec/foportal/income-tax-calculator
- HRA: Income-tax Act s10(13A), Income-tax Rules rule 2A.
- Rounding: Income-tax Act ss288A (total income), 288B (tax payable).
## Common old regime
Resident individuals aged 60–79 have initial exemption 300000; resident aged 80+ 500000; others 250000. 5% from exemption to 500000, 20% to 1000000, 30% above. Standard deduction up to 50000. HRA exemption = lesser of received HRA, rent exceeding 10% of HRA salary, 50% of HRA salary in Delhi/Mumbai/Kolkata/Chennai or 40% elsewhere; zero if no rent. HRA salary = basic + retirement-benefit DA + turnover-based commission. For changing circumstances use separately computed eligible periods; this project supports constant annual circumstances only. Self-occupied home loan interest up to 200000 when qualifying acquisition/construction conditions are met, otherwise 30000 for eligible lower-cap interest. No other property income. Aggregate 80C eligible payment cap 150000; extra eligible NPS contribution under 80CCD(1B) cap 50000, no double counting. Section 80D: eligible self/family and parents groups independently capped 25000 or 50000 if a senior citizen is covered, preventive health check-ups within both caps and combined 5000; uninsured senior eligible medical expenditure counted within 50000. Inputs are confirmed eligible amounts. 87A rebate only for residents, max 12500 if rounded total income <=500000. No 87A marginal relief in old regime. Surcharge over 50L 10%, over 1Cr 15%, over 2Cr 25%, over 5Cr 37%; at each threshold cap tax+surcharge to tax+surcharge at threshold plus income excess. 4% cess after relief. Apply statutory rounding to nearest ten (half up) for total income and final tax.
## FY 2024-25 new
75000 standard deduction. No HRA, 80C, 80CCD(1B), 80D or self-occupied loss. Slabs: 0–300000 0%; 300000–700000 5%; 700000–1000000 10%; 1000000–1200000 15%; 1200000–1500000 20%; above 1500000 30%. Resident 87A rebate up to 25000 on total income <=700000; marginal relief above 700000 if tax exceeds income excess. Same surcharge except maximum 25%, 4% cess.
## FY 2025-26 new
75000 standard deduction. Same exclusions. Slabs: 0–400000 0%; 400000–800000 5%; 800000–1200000 10%; 1200000–1600000 15%; 1600000–2000000 20%; 2000000–2400000 25%; above 2400000 30%. Resident 87A rebate up to 60000 for total income <=1200000; marginal relief above that threshold. Surcharge unchanged, 4% cess. Old regime unchanged in this assignment scope.
## Scope/eligibility
Gross salary (not CTC or take-home), annual rupees. Residents/nonresidents supported for age and rebate. Salary-only regular rates; no special-rate income, employer NPS, professional taxes, other deductions, arrears, agricultural income, TDS or interest/penalty computations. An input confirming eligibility and no excluded income is required before computing.
