"""Extracts new_data/Dissertation data 1.xlsx into data.json.

This dataset is a single real case-study institution per technology (not a
multi-school benchmark cohort like the old Capstone workbook):
  - LPG       — School A, population 2000, real monthly consumption 2023-2025.
  - Firewood  — School B, population 2000, annualized lorry-delivery estimate.
  - Electric  — School C, population 200, grid-tariff metered estimate.

Per the dissertation's "1.3 Research Objectives" (Objectives sheet), the
institution runs on a 3-term school calendar, so defaults here are shaped as
3 terms, not 4. All currency in KES.
"""
import json

import openpyxl

SRC = "new_data/Dissertation data 1.xlsx"
OUT = "data.json"
BASE_STUDENTS = 2000


def _clean_objective_text(raw):
    """Strips the leading '   i.    ' roman-numeral/whitespace prefix left over
    from the merged objectives cell, keeping the sentence itself."""
    text = raw.replace("\xa0", " ").strip()
    for i, ch in enumerate(text):
        if ch.isupper():
            return text[i:]
    return text


def load_objectives(wb):
    ws = wb["Objectives"]
    general = ws.cell(row=3, column=1).value.strip()
    specific = [_clean_objective_text(ws.cell(row=r, column=1).value) for r in (6, 7, 8, 9)]
    question_raw = ws.cell(row=11, column=2).value
    question, _, method_note = question_raw.partition(",,,,,")
    return {
        "generalObjective": general,
        "specificObjectives": specific,
        "researchQuestion": question.strip().rstrip(".") + ".",
        "researchMethodNote": (method_note.strip().rstrip(".") + ".") if method_note else None,
    }


def load_lpg(ws):
    # Row 2 = month headers, row 3 = School A's monthly kg values.
    # Columns: B..M = Jan-Dec 2023, N = Total 2023, O..Z = Jan-Dec 2024,
    # AA = Total 2024, AB..AM = Jan-Dec 2025, AN = Total 2025.
    row = [ws.cell(row=3, column=c).value for c in range(1, 41)]
    school_label = row[0]
    col_map = {"2023": list(range(1, 13)), "2024": list(range(14, 26)), "2025": list(range(27, 39))}
    monthly_by_year = {year: [row[c] for c in cols] for year, cols in col_map.items()}
    totals = {"2023": row[13], "2024": row[26], "2025": row[39]}

    population = int(ws.cell(row=10, column=2).value)
    avg_annual_kg = float(ws.cell(row=10, column=3).value)
    avg_kg_per_student = float(ws.cell(row=10, column=4).value)
    installation_cost = float(ws.cell(row=10, column=7).value)
    price_per_kg = 120.0  # "ASSUMING LPG COSTS 120 PER KG" (row 5)
    # Not in the source data (which reports 0): a rough planning placeholder for
    # regulator/hose/burner servicing on an institutional LPG system, so LPG
    # isn't compared as if it had no upkeep cost at all.
    maintenance_cost = 15000.0

    # Real seasonal term shares, derived from the 3 years of monthly history,
    # grouped into 3 four-month terms (Jan-Apr / May-Aug / Sep-Dec) to match
    # the institution's 3-term school calendar.
    term_totals_by_year = [
        [sum(months[0:4]), sum(months[4:8]), sum(months[8:12])]
        for months in monthly_by_year.values()
    ]
    avg_term_totals = [sum(t[i] for t in term_totals_by_year) / 3 for i in range(3)]
    term_shares = [t / sum(avg_term_totals) for t in avg_term_totals]

    scale = BASE_STUDENTS / population
    default_terms = [avg_annual_kg * scale * s for s in term_shares]

    return {
        "schoolLabel": school_label,
        "population": population,
        "avgAnnualKg": avg_annual_kg,
        "avgKgPerStudent": avg_kg_per_student,
        "installationCostKes": installation_cost,
        "maintenanceCostKes": maintenance_cost,
        "pricePerKgKes": price_per_kg,
        "termShares": term_shares,
        "monthlyHistory": monthly_by_year,
        "annualTotals": totals,
        "defaults": {"terms": default_terms, "price": price_per_kg, "setup": installation_cost,
                     "maint": maintenance_cost / 3},
    }


def load_firewood(ws):
    population = int(ws.cell(row=27, column=6).value)
    avg_annual_lorries = float(ws.cell(row=32, column=3).value)
    annual_cost = float(ws.cell(row=32, column=4).value)
    installation_cost = float(ws.cell(row=24, column=6).value)
    maintenance_cost = float(ws.cell(row=25, column=6).value)
    cooking_boilers = int(ws.cell(row=26, column=6).value)
    kg_per_lorry = 5000.0
    avg_annual_kg = avg_annual_lorries * kg_per_lorry
    price_per_kg = annual_cost / avg_annual_kg

    scale = BASE_STUDENTS / population
    annual_normalized = avg_annual_kg * scale
    default_terms = [annual_normalized / 3] * 3
    maint_per_term = maintenance_cost / 3

    return {
        "schoolLabel": "School B",
        "population": population,
        "avgAnnualLorries": avg_annual_lorries,
        "avgAnnualKg": avg_annual_kg,
        "pricePerKgKes": price_per_kg,
        "annualCostKes": annual_cost,
        "installationCostKes": installation_cost,
        "maintenanceCostKes": maintenance_cost,
        "cookingBoilers": cooking_boilers,
        "defaults": {"terms": default_terms, "price": price_per_kg, "setup": installation_cost, "maint": maint_per_term},
    }


def load_electric(ws):
    row = {ws.cell(row=51, column=c).value: ws.cell(row=52, column=c).value for c in range(1, 13)}
    population = int(row["Population"])
    daily_kwh = float(row["Daily consumption (kWh)"])
    monthly_kwh = float(row["Estimated monthly consumption (kWh)"])
    tariff = 30.0  # "Assuming Cost of kwh is kes 30" (row 47)
    installation_cost = float(row["COST OF INSTALLATION"])
    maintenance_cost = float(row["ANNUAL MAINTENANCE COST"])
    # The sheet's own "Annualized consumption" column (monthly x 12) is used as
    # the authoritative annual figure; its paired "Annualized cost" column is
    # internally inconsistent with it (computed off a separate 3-terms-of-3
    # months assumption), so cost is re-derived here as consumption x tariff.
    annual_kwh = float(row["Annualized consumption (kWh)"])

    scale = BASE_STUDENTS / population
    annual_normalized = annual_kwh * scale
    default_terms = [annual_normalized / 3] * 3
    maint_per_term = maintenance_cost / 3

    return {
        "schoolLabel": "School C",
        "population": population,
        "dailyConsumptionKwh": daily_kwh,
        "monthlyConsumptionKwh": monthly_kwh,
        "annualConsumptionKwh": annual_kwh,
        "tariffPerKwhKes": tariff,
        "installationCostKes": installation_cost,
        "maintenanceCostKes": maintenance_cost,
        "defaults": {"terms": default_terms, "price": tariff, "setup": installation_cost, "maint": maint_per_term},
    }


def main():
    wb = openpyxl.load_workbook(SRC, data_only=True)
    ws = wb["Data"]

    data = {
        "metadata": {
            "baselineStudents": BASE_STUDENTS,
            "termsPerYear": 3,
            "years": [2023, 2024, 2025],
            "startYear": 2023,
            "endYear": 2025,
            "objectives": load_objectives(wb),
        },
        "constants": {
            "lpg": {"lhvKwhPerKg": 12.8, "efKgCo2PerKg": 3.0},
            "firewood": {"lhvKwhPerKg": 15.6 / 3.6, "efKgCo2PerKg": 0.112 * 15.6},
            # Kenya's grid is not zero-carbon. Published grid emission factors for
            # Kenya range roughly 0.06-0.32 kgCO2/kWh depending on methodology and
            # vintage; this uses the UNFCCC CDM standardized baseline for Kenya
            # (ASB0050, combined margin), the most commonly cited reference figure.
            # Editable in the UI - swap in a more current grid-mix estimate if you
            # have one.
            "electric": {"lhvKwhPerKwh": 1.0, "efKgCo2PerKwh": 0.3174},
        },
        "sources": {
            "lpg": load_lpg(ws),
            "firewood": load_firewood(ws),
            "electric": load_electric(ws),
        },
    }

    with open(OUT, "w") as f:
        json.dump(data, f, indent=2)
    print(f"Wrote {OUT}")
    for key, src in data["sources"].items():
        print(f"  {key}: population={src['population']}, defaults.terms sum="
              f"{sum(src['defaults']['terms']):.1f} (normalized to {BASE_STUDENTS} students)")


if __name__ == "__main__":
    main()
