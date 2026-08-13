"""
Extracts LPG consumption data from Capstone DATA.xlsx and writes data.json,
which dashboard.html loads at runtime.

Rerun this any time the workbook is updated:
    python3 extract_data.py

Source workbook: "Capstone DATA.xlsx", sheet "lpg" (school-level monthly
LPG refills, Jan-2023 to Dec-2025) and sheet "firewood,lpg,electric"
(enrollment figures for the 5 case-study schools).
"""
import json
import openpyxl

SOURCE_FILE = "Capstone DATA.xlsx"
OUTPUT_FILE = "data.json"

# LPG price assumption (KES/kg), lower heating value (kWh/kg), and the
# IPCC default combustion emission factor (kg CO2/kg LPG) used throughout.
PRICE_PER_KG = 180
LHV_KWH_PER_KG = 12.8
EF_KG_CO2_PER_KG = 3.0

# Real school names -> anonymized case-study labels. These are the 5 sites
# with the highest data completeness AND verified enrollment counts, which
# is what makes per-student cost/energy/carbon intensity computable.
NAME_MAP = {
    "Alliance Boys High School": "School A",
    "Ongata Rongai academy": "School B",
    "Wahundura High School": "School C",
    "Visa Oshwal Primary School": "School D",
    "St Georges Girls High School": "School E",
}

# Enrollment figures, from the "school population" table in the source
# workbook (only available for these 5 schools).
POPULATION = {
    "School A": 1850,
    "School B": 700,
    "School C": 576,
    "School D": 2042,
    "School E": 1500,
}


def load_lpg_sheet(wb):
    ws = wb["lpg"]
    rows = list(ws.iter_rows(values_only=True))
    header = rows[0]
    months = [h for h in header if h and "Total" not in str(h) and h != "School Name"]
    month_idx = [i for i, h in enumerate(header) if h and "Total" not in str(h) and h != "School Name"]
    total_idx = {y: header.index(f"Total {y}") for y in (2023, 2024, 2025)}
    return rows[1:], months, month_idx, total_idx


def build_cohort(rows, month_idx, total_idx):
    cohort = {}
    for row in rows:
        name = row[0]
        if name not in NAME_MAP:
            continue
        label = NAME_MAP[name]
        pop = POPULATION[label]

        monthly = [row[i] for i in month_idx]
        totals = {str(y): row[total_idx[y]] for y in (2023, 2024, 2025)}

        kg_per_student = {str(y): round(totals[str(y)] / pop, 2) for y in (2023, 2024, 2025)}
        avg_kg_per_student = round(sum(kg_per_student.values()) / 3, 2)

        # Recomputed directly from kg/student * price -- the workbook's own
        # "price of LPG/student" table has a column-shift bug where every
        # school's 2025 figure reads 0. This avoids propagating that error.
        cost_per_student = {str(y): round(kg_per_student[str(y)] * PRICE_PER_KG, 1) for y in (2023, 2024, 2025)}
        avg_cost_per_student = round(avg_kg_per_student * PRICE_PER_KG, 1)

        avg_annual_kg = round(sum(totals.values()) / 3, 1)
        completeness = round(sum(1 for v in monthly if v is not None) / len(monthly) * 100, 1)

        cohort[label] = {
            "population": pop,
            "monthly": monthly,
            "totals": totals,
            "kgPerStudent": kg_per_student,
            "avgKgPerStudent": avg_kg_per_student,
            "costPerStudent": cost_per_student,
            "avgCostPerStudent": avg_cost_per_student,
            "avgAnnualKg": avg_annual_kg,
            "energyPerStudent": round(avg_kg_per_student * LHV_KWH_PER_KG, 1),
            "co2PerStudent": round(avg_kg_per_student * EF_KG_CO2_PER_KG, 2),
            "totalCo2Tonnes": round(avg_annual_kg * EF_KG_CO2_PER_KG / 1000, 2),
            "totalCostAnnual": round(avg_annual_kg * PRICE_PER_KG, 0),
            "completeness": completeness,
        }
    return cohort


def build_portfolio(rows, total_idx):
    """Rank every school in the network by 3-year total LPG consumption.
    Non-case-study schools are anonymized as Site 01, Site 02, ... in rank
    order; schools with zero data across all three years are dropped."""
    raw = []
    for row in rows:
        name = row[0]
        if not name:
            continue
        total_3yr = sum(row[total_idx[y]] or 0 for y in (2023, 2024, 2025))
        if total_3yr > 0:
            raw.append((name, total_3yr))
    raw.sort(key=lambda x: -x[1])

    portfolio = []
    site_counter = 1
    for name, total_3yr in raw:
        if name in NAME_MAP:
            label, core = NAME_MAP[name], True
        else:
            label, core = f"Site {site_counter:02d}", False
            site_counter += 1
        portfolio.append({"label": label, "totalKg3yr": total_3yr, "core": core})
    return portfolio


def main():
    wb = openpyxl.load_workbook(SOURCE_FILE, data_only=True)
    rows, months, month_idx, total_idx = load_lpg_sheet(wb)

    output = {
        "months": months,
        "cohort": build_cohort(rows, month_idx, total_idx),
        "portfolio": build_portfolio(rows, total_idx),
        "constants": {
            "pricePerKg": PRICE_PER_KG,
            "lhvKwhPerKg": LHV_KWH_PER_KG,
            "efKgCo2PerKg": EF_KG_CO2_PER_KG,
        },
    }

    with open(OUTPUT_FILE, "w") as f:
        json.dump(output, f, indent=2)

    print(f"Wrote {OUTPUT_FILE}: {len(output['cohort'])} case-study schools, "
          f"{len(output['portfolio'])} portfolio sites.")


if __name__ == "__main__":
    main()
