"""Build the anonymized dashboard dataset from the updated capstone workbook.

Run whenever the workbook changes:
    python3 extract_data.py
"""
import json
import re
from pathlib import Path
from statistics import median

import openpyxl


SOURCE_FILE = Path("Capstone DATA_updated.xlsx")
OUTPUT_FILE = Path("data.json")
COMBINED_SHEET = "firewood,lpg,electric"

PRICE_PER_KG = 180
LHV_KWH_PER_KG = 12.8
EF_KG_CO2_PER_KG = 3.0
TERMS_PER_YEAR = 3
BASELINE_STUDENTS = 1500
FIREWOOD_SETUP_COST_KES = 200_000

NAME_MAP = {
    "Alliance Boys High School": "School A",
    "Ongata Rongai academy": "School B",
    "Wahundura High School": "School C",
    "Visa Oshwal Primary School": "School D",
    "St Georges Girls High School": "School E",
}

POPULATION = {
    "School A": 1850,
    "School B": 700,
    "School C": 576,
    "School D": 2042,
    "School E": 1500,
}


def rounded(value, digits=1):
    return round(float(value), digits)


def summary(values, digits=1):
    values = [float(value) for value in values if value is not None]
    if not values:
        return {"min": 0, "median": 0, "max": 0, "avg": 0}
    return {
        "min": rounded(min(values), digits),
        "median": rounded(median(values), digits),
        "max": rounded(max(values), digits),
        "avg": rounded(sum(values) / len(values), digits),
    }


def find_row(rows, text):
    needle = text.casefold()
    for index, row in enumerate(rows):
        if any(needle in str(value).casefold() for value in row if value is not None):
            return index
    raise ValueError(f"Could not find workbook row containing {text!r}")


def load_lpg_sheet(wb):
    rows = list(wb["lpg"].iter_rows(values_only=True))
    header = list(rows[0])
    years = sorted(
        int(match.group(1))
        for value in header
        if value and (match := re.fullmatch(r"Total\s+(\d{4})", str(value).strip()))
    )
    month_idx = [
        i for i, value in enumerate(header)
        if value and value != "School Name" and not str(value).startswith("Total ")
    ]
    total_idx = {year: header.index(f"Total {year}") for year in years}
    return rows[1:], [header[i] for i in month_idx], month_idx, total_idx, years


def load_lpg_installation_costs(wb):
    rows = list(wb[COMBINED_SHEET].iter_rows(values_only=True))
    header_row = find_row(rows, "Cost of installing the project")
    costs = {}
    for row in rows[header_row + 1:]:
        label, cost = row[2], row[3]
        if not label or not isinstance(cost, (int, float)):
            if costs:
                break
            continue
        costs[str(label).strip()] = float(cost)
    return costs


def build_cohort(rows, month_idx, total_idx, years, installation_costs):
    cohort = {}
    for row in rows:
        name = row[0]
        if name not in NAME_MAP:
            continue
        label = NAME_MAP[name]
        population = POPULATION[label]
        monthly = [row[i] for i in month_idx]
        totals = {str(year): float(row[total_idx[year]] or 0) for year in years}
        per_student = {str(year): rounded(totals[str(year)] / population, 2) for year in years}
        avg_per_student = rounded(sum(per_student.values()) / len(years), 2)
        cost_per_student = {
            str(year): rounded(per_student[str(year)] * PRICE_PER_KG, 1) for year in years
        }
        avg_annual_kg = rounded(sum(totals.values()) / len(years), 1)
        cohort[label] = {
            "population": population,
            "monthly": monthly,
            "totals": totals,
            "kgPerStudent": per_student,
            "avgKgPerStudent": avg_per_student,
            "costPerStudent": cost_per_student,
            "avgCostPerStudent": rounded(avg_per_student * PRICE_PER_KG, 1),
            "avgAnnualKg": avg_annual_kg,
            "energyPerStudent": rounded(avg_per_student * LHV_KWH_PER_KG, 1),
            "co2PerStudent": rounded(avg_per_student * EF_KG_CO2_PER_KG, 2),
            "totalCo2Tonnes": rounded(avg_annual_kg * EF_KG_CO2_PER_KG / 1000, 2),
            "totalCostAnnual": rounded(avg_annual_kg * PRICE_PER_KG, 0),
            "installationCostKes": installation_costs.get(label),
            "completeness": rounded(sum(value is not None for value in monthly) / len(monthly) * 100, 1),
        }
    return cohort


def build_portfolio(rows, total_idx, years):
    raw = []
    for row in rows:
        name = row[0]
        if not name:
            continue
        total = sum(float(row[total_idx[year]] or 0) for year in years)
        if total > 0:
            raw.append((name, total))
    raw.sort(key=lambda item: -item[1])
    portfolio, site_counter = [], 1
    for name, total in raw:
        if name in NAME_MAP:
            label, core = NAME_MAP[name], True
        else:
            label, core = f"Site {site_counter:02d}", False
            site_counter += 1
        portfolio.append({"label": label, "totalKg3yr": rounded(total, 1), "core": core})
    return portfolio


def parse_quantity(value):
    match = re.search(r"([\d,.]+)\s*tonnes?\s*per\s*(term|year)", str(value), re.I)
    if not match:
        raise ValueError(f"Unrecognized consumption value: {value!r}")
    kg = float(match.group(1).replace(",", "")) * 1000
    return kg * TERMS_PER_YEAR if match.group(2).lower() == "term" else kg


def parse_cost(value):
    # The column is headed "cost per term"; only cells that explicitly say
    # "per year" override that basis.
    if isinstance(value, (int, float)):
        return float(value) * TERMS_PER_YEAR
    match = re.search(r"([\d,.]+)(?:\s*per\s*(term|year)|\s*$)", str(value), re.I)
    if not match:
        raise ValueError(f"Unrecognized cost value: {value!r}")
    cost = float(match.group(1).replace(",", ""))
    return cost * TERMS_PER_YEAR if (match.group(2) or "").lower() == "term" else cost


def build_firewood(wb):
    rows = list(wb[COMBINED_SHEET].iter_rows(values_only=True))
    header_row = find_row(rows, "firewood consumption per term")
    observations = []
    for number, row in enumerate(rows[header_row + 1:], 1):
        if not row[2] or not row[4] or not row[5]:
            if observations:
                break
            continue
        annual_kg = parse_quantity(row[4])
        annual_cost = parse_cost(row[5])
        observations.append({
            "label": f"Firewood Site {number}",
            "population": row[3] if isinstance(row[3], (int, float)) else None,
            "annualConsumptionKg": rounded(annual_kg, 1),
            "annualCostKes": rounded(annual_cost, 0),
            "pricePerKgKes": rounded(annual_cost / annual_kg, 2),
            "cookingPoints": row[12] if isinstance(row[12], (int, float)) else None,
        })
        if observations[-1]["population"]:
            observations[-1]["annualConsumptionKgPerStudent"] = rounded(
                annual_kg / observations[-1]["population"], 2
            )
    prices = [item["pricePerKgKes"] for item in observations]
    per_student = [item.get("annualConsumptionKgPerStudent") for item in observations]
    normalized_annual = median(value for value in per_student if value is not None) * BASELINE_STUDENTS
    return {
        "count": len(observations),
        "observations": observations,
        "annualConsumptionKg": summary([item["annualConsumptionKg"] for item in observations], 1),
        "annualCostKes": summary([item["annualCostKes"] for item in observations], 0),
        "pricePerKgKes": summary(prices, 2),
        "annualConsumptionKgPerStudent": summary(per_student, 2),
        "cookingPoints": summary([item["cookingPoints"] for item in observations], 0),
        "defaults": {
            "terms": [rounded(normalized_annual / TERMS_PER_YEAR, 1)] * TERMS_PER_YEAR + [0],
            "price": rounded(median(prices), 2),
            "setup": FIREWOOD_SETUP_COST_KES,
        },
    }


def build_solar(wb):
    rows = list(wb[COMBINED_SHEET].iter_rows(values_only=True))
    header_row = find_row(rows, "Annualized consumption (kWh)")
    observations = []
    for number, row in enumerate(rows[header_row + 1:], 1):
        if not row[2] or not isinstance(row[10], (int, float)):
            if observations:
                break
            continue
        observations.append({
            "label": f"Solar Site {number}",
            "population": row[3],
            "dailyConsumptionKwh": row[4],
            "monthlyConsumptionKwh": row[5],
            "kwhPerStudentMonth": row[6],
            "annualConsumptionKwh": row[10],
            "annualCostKes": row[11],
            "installationCostKes": row[12],
        })
        observations[-1]["annualConsumptionKwhPerStudent"] = rounded(
            observations[-1]["annualConsumptionKwh"] / observations[-1]["population"], 3
        )
    annual = [item["annualConsumptionKwh"] for item in observations]
    installs = [item["installationCostKes"] for item in observations]
    tariffs = [item["annualCostKes"] / item["annualConsumptionKwh"] for item in observations]
    per_student = [item["annualConsumptionKwhPerStudent"] for item in observations]
    default_annual = median(per_student) * BASELINE_STUDENTS
    return {
        "count": len(observations),
        "observations": observations,
        "annualConsumptionKwh": summary(annual, 1),
        "annualCostKes": summary([item["annualCostKes"] for item in observations], 0),
        "installationCostKes": summary(installs, 0),
        "tariffPerKwhKes": summary(tariffs, 2),
        "annualConsumptionKwhPerStudent": summary(per_student, 3),
        "defaults": {
            "terms": [rounded(default_annual / TERMS_PER_YEAR, 1)] * TERMS_PER_YEAR + [0],
            "price": rounded(median(tariffs), 2),
            "setup": rounded(median(installs), 0),
        },
    }


def main():
    if not SOURCE_FILE.exists():
        raise FileNotFoundError(f"Updated workbook not found: {SOURCE_FILE}")
    wb = openpyxl.load_workbook(SOURCE_FILE, data_only=True)
    rows, months, month_idx, total_idx, years = load_lpg_sheet(wb)
    installation_costs = load_lpg_installation_costs(wb)
    cohort = build_cohort(rows, month_idx, total_idx, years, installation_costs)
    lpg_installations = [item["installationCostKes"] for item in cohort.values()]
    lpg_baseline_annual = (
        sum(item["avgAnnualKg"] for item in cohort.values())
        / sum(item["population"] for item in cohort.values())
        * BASELINE_STUDENTS
    )
    output = {
        "metadata": {
            "years": years,
            "startYear": min(years),
            "endYear": max(years),
            "termsPerYear": TERMS_PER_YEAR,
            "baselineStudents": BASELINE_STUDENTS,
        },
        "months": months,
        "cohort": cohort,
        "portfolio": build_portfolio(rows, total_idx, years),
        "benchmarks": {
            "lpg": {
                "count": len(cohort),
                "installationCostKes": summary(lpg_installations, 0),
                "defaults": {
                    "terms": [rounded(lpg_baseline_annual / TERMS_PER_YEAR, 1)] * TERMS_PER_YEAR + [0],
                    "price": PRICE_PER_KG,
                    "setup": rounded(median(lpg_installations), 0),
                },
            },
            "firewood": build_firewood(wb),
            "solar": build_solar(wb),
        },
        "constants": {
            "lpg": {"pricePerKg": PRICE_PER_KG, "lhvKwhPerKg": LHV_KWH_PER_KG, "efKgCo2PerKg": EF_KG_CO2_PER_KG},
            "firewood": {"lhvKwhPerKg": 4.0, "efKgCo2PerKg": 1.75},
            "solar": {"lhvKwhPerKwh": 1.0, "efKgCo2PerKwh": 0},
        },
    }
    OUTPUT_FILE.write_text(json.dumps(output, indent=2) + "\n", encoding="utf-8")
    print(
        f"Wrote {OUTPUT_FILE}: {len(cohort)} LPG, "
        f"{output['benchmarks']['firewood']['count']} firewood, and "
        f"{output['benchmarks']['solar']['count']} solar observations."
    )


if __name__ == "__main__":
    main()
