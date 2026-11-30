"""Pure computation logic for the institutional kitchen energy estimator.

This is a line-for-line port of the formulas in index.html's inline <script>.
Every function here should produce numerically identical output to its JS
counterpart given the same inputs.
"""
import math
from dataclasses import dataclass, field

BASE_STUDENTS = 2000
TERMS_PER_YEAR = 3
ORDER = ["lpg", "firewood", "electric"]

TYPES = {
    "lpg": {"name": "LPG", "unit": "kg", "lhv": 12.8, "ef": 3.0},
    "firewood": {"name": "Firewood", "unit": "kg", "lhv": 4.0, "ef": 1.75},
    "electric": {"name": "Electric", "unit": "kWh", "lhv": 1.0, "ef": 0.0},
}

RELIABILITY = {"lpg": 82, "firewood": 52, "electric": 70}

BANK_FINANCE_RATES = [
    {"name": "Absa Bank Kenya", "rate": 0.1348, "basis": "CBK-reported June 2026 average"},
    {"name": "NCBA Bank Kenya", "rate": 0.1457, "basis": "CBK-reported June 2026 average"},
    {"name": "Co-operative Bank", "rate": 0.1508, "basis": "CBK-reported June 2026 average"},
    {"name": "Equity Bank Kenya", "rate": 0.16, "basis": "User-specified planning rate"},
    {"name": "KCB Bank Kenya", "rate": 0.17, "basis": "User-specified planning rate"},
]


def fmt(n, d=0):
    n = n or 0
    return f"{n:,.{d}f}"


def compact_num(n, sig=3):
    """Abbreviates to a consistent number of significant figures (e.g. 19.0M,
    8.70M, 27.5M - never a mix of decimal precisions across the same unit)."""
    n = n or 0
    absn = abs(n)
    for threshold, suffix in ((1e9, "B"), (1e6, "M"), (1e3, "K")):
        if absn >= threshold:
            scaled = n / threshold
            int_digits = max(1, len(str(int(abs(scaled)))))
            decimals = max(0, sig - int_digits)
            return f"{scaled:.{decimals}f}{suffix}"
    return fmt(n)


def abbreviate_kes(n):
    return "KES " + compact_num(n)


# Backwards-compatible alias (both names now produce the same consistent format).
precise_kes = abbreviate_kes


def median(values):
    s = sorted(values)
    n = len(s)
    if not n:
        return 0
    if n % 2:
        return s[(n - 1) // 2]
    return (s[n // 2 - 1] + s[n // 2]) / 2


def detect_outliers(terms):
    nonzero = [v for v in terms if v > 0]
    if len(nonzero) < 2:
        return [False] * len(terms)
    med = median(nonzero)
    if not med:
        return [False] * len(terms)
    return [bool(v > 0 and (v < med * 0.4 or v > med * 2.5)) for v in terms]


@dataclass
class SourceInputs:
    terms: list
    price: float
    maint: float
    setup: float


@dataclass
class AppState:
    students: int = 2000
    meals: int = 3
    pots: int = 4
    schoolDays: int = 190
    horizon: int = 10
    focus: str = "lpg"
    scaleStudents: bool = True
    bankLoanAmount: float = 1650000
    modelMode: str = "scaled"  # 'scaled' | 'engineering'
    usefulMeal: float = 0.25
    servingsPot: int = 250
    batchesMeal: int = 1
    analysisYears: int = 10
    discountRate: float = 0.10
    loanRate: float = 0.12
    loanYears: int = 5
    efficiency: dict = field(default_factory=lambda: {"lpg": 0.55, "firewood": 0.20, "electric": 0.80})
    life: dict = field(default_factory=lambda: {"lpg": 10, "firewood": 5, "electric": 15})
    weights: dict = field(default_factory=lambda: {"cost": 40, "carbon": 25, "capital": 20, "reliability": 15})
    active: dict = field(default_factory=lambda: {"lpg": True, "firewood": False, "electric": False})
    selTerm: dict = field(default_factory=lambda: {"lpg": 0, "firewood": 0, "electric": 0})
    inputs: dict = field(default_factory=lambda: {
        "lpg": SourceInputs(terms=[3000, 2800, 3200], price=120, maint=0, setup=0),
        "firewood": SourceInputs(terms=[7000, 6500, 7200], price=5, maint=0, setup=200000),
        "electric": SourceInputs(terms=[0, 0, 0], price=30, maint=0, setup=0),
    })


def compute_type(state: AppState, key, types=TYPES):
    t = types[key]
    d = state.inputs[key]
    demand_factor = (max(state.students, 1) / BASE_STUDENTS) if state.scaleStudents else 1
    annual_meals = max(state.students, 1) * max(state.meals, 1) * max(state.schoolDays, 1)
    useful_demand = annual_meals * max(state.usefulMeal, 0)
    entered_consumption = sum(d.terms) * demand_factor
    engineering_consumption = useful_demand / (max(t["lhv"], 0.001) * max(state.efficiency[key], 0.01))
    consumption_year = engineering_consumption if state.modelMode == "engineering" else entered_consumption
    fuel_cost_year = consumption_year * d.price
    maint_year = d.maint * len(d.terms)
    total_cost_year = fuel_cost_year + maint_year
    energy_year = consumption_year * t["lhv"]
    # "Useful" energy = what actually reaches the pot after stove/system losses -
    # NOT the fuel's raw energy content, which overstates low-efficiency sources
    # like open-fire firewood relative to LPG/electric.
    useful_energy_year = energy_year * max(state.efficiency[key], 0.01)
    co2_year = consumption_year * t["ef"]
    students = max(state.students, 1)
    return {
        "key": key,
        "enabled": state.active[key],
        "hasInput": consumption_year > 0,
        "consumptionYear": consumption_year,
        "fuelCostYear": fuel_cost_year,
        "maintYear": maint_year,
        "totalCostYear": total_cost_year,
        "setupCost": d.setup,
        "costPerStudent": total_cost_year / students,
        "energyYear": energy_year,
        "energyPerStudent": energy_year / students,
        "usefulEnergyYear": useful_energy_year,
        "usefulEnergyPerStudent": useful_energy_year / students,
        "co2Year": co2_year,
        "co2PerStudent": co2_year / students,
        "usefulDemand": useful_demand,
        "efficiency": state.efficiency[key],
        "outliers": detect_outliers(d.terms),
    }


def compute_all(state: AppState, types=TYPES):
    return {key: compute_type(state, key, types) for key in ORDER}


def projected_terms(state: AppState, key, types=TYPES):
    d = state.inputs[key]
    raw_total = sum(d.terms)
    annual = compute_type(state, key, types)["consumptionYear"]
    n = len(d.terms)
    shares = [v / raw_total for v in d.terms] if raw_total > 0 else [1 / n] * n
    return [annual * s for s in shares]


def lpg_monthly_series(dataset):
    """Real 3-year monthly LPG history from the case-study institution (School A),
    flattened into a single chronological series for a genuine demand-profile chart."""
    history = ((dataset or {}).get("sources") or {}).get("lpg", {}).get("monthlyHistory")
    if not history:
        return []
    month_abbr = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
    out = []
    for year in sorted(history.keys()):
        for i, value in enumerate(history[year]):
            out.append({"label": f"{month_abbr[i]} {year}", "value": float(value)})
    return out


def pv_recurring(annual, years, rate):
    pv = 0.0
    for y in range(1, years + 1):
        pv += annual / ((1 + rate) ** y)
    return pv


def lifecycle_for(state: AppState, result, overrides=None, types=TYPES):
    overrides = overrides or {}
    years = overrides.get("years", state.analysisYears)
    rate = overrides.get("rate", state.discountRate)
    fuel_mult = overrides.get("fuelMult", 1)
    demand_mult = overrides.get("demandMult", 1)
    setup_mult = overrides.get("setupMult", 1)
    annual = result["fuelCostYear"] * fuel_mult * demand_mult + result["maintYear"]
    setup = result["setupCost"] * setup_mult
    life = max(state.life[result["key"]], 1)
    pv_capital = setup
    y = life
    while y < years:
        pv_capital += setup / ((1 + rate) ** y)
        y += life
    pv_operating = pv_recurring(annual, years, rate)
    annual_meals = max(state.students * state.meals * state.schoolDays, 1)
    pv_meals = pv_recurring(annual_meals, years, rate)
    pv_cost = pv_capital + pv_operating
    return {
        "annual": annual, "setup": setup, "pvCapital": pv_capital, "pvOperating": pv_operating,
        "pvCost": pv_cost, "pvMeals": pv_meals, "lcoc": pv_cost / pv_meals,
    }


def lifecycles_for_all(state: AppState, all_results, types=TYPES):
    return {key: lifecycle_for(state, all_results[key], types=types) for key in ORDER}


def monthly_payment(state: AppState, principal):
    if principal <= 0:
        return 0
    n = max(state.loanYears * 12, 1)
    r = state.loanRate / 12
    if r > 0:
        return principal * r * (1 + r) ** n / ((1 + r) ** n - 1)
    return principal / n


def bank_loan_payment(principal, annual_rate, months=60):
    if principal <= 0:
        return {"monthly": 0, "total": 0, "interest": 0}
    r = annual_rate / 12
    if r > 0:
        monthly = principal * r * (1 + r) ** months / ((1 + r) ** months - 1)
    else:
        monthly = principal / months
    total = monthly * months
    return {"monthly": monthly, "total": total, "interest": total - principal}


def estimate_irr(investment, annual_savings, years):
    if investment <= 0 or annual_savings <= 0:
        return None

    def npv(rate):
        return -investment + sum(annual_savings / ((1 + rate) ** (i + 1)) for i in range(years))

    low, high = -0.9, 5
    if npv(high) > 0:
        return 5
    for _ in range(80):
        mid = (low + high) / 2
        if npv(mid) > 0:
            low = mid
        else:
            high = mid
    return (low + high) / 2


def available_results(state: AppState, all_results):
    return [r for r in all_results if r["hasInput"] and (state.inputs[r["key"]].price > 0 or r["setupCost"] > 0)]


def score_options(state: AppState, results, lifecycles):
    def lower_score(arr, v):
        lo, hi = min(arr), max(arr)
        return 100 if hi == lo else 100 * (hi - v) / (hi - lo)

    carbon_denom = max(state.students * state.meals * state.schoolDays, 1)
    cost_vals = [lifecycles[r["key"]]["lcoc"] for r in results]
    carbon_vals = [r["co2Year"] / carbon_denom for r in results]
    capital_vals = [r["setupCost"] for r in results]
    total_weight = sum(state.weights.values()) or 1

    scored = []
    for r in results:
        parts = {
            "cost": lower_score(cost_vals, lifecycles[r["key"]]["lcoc"]),
            "carbon": lower_score(carbon_vals, r["co2Year"] / carbon_denom),
            "capital": lower_score(capital_vals, r["setupCost"]),
            "reliability": RELIABILITY[r["key"]],
        }
        score = sum(v * state.weights.get(k, 0) for k, v in parts.items()) / total_weight
        scored.append({"key": r["key"], "score": score, "parts": parts})
    scored.sort(key=lambda s: s["score"], reverse=True)
    return scored


def evidence_score(state: AppState, dataset, benchmark, key):
    """This dataset is one real case-study institution per technology (not a
    multi-site benchmark cohort), so confidence here reflects how the figure was
    actually captured: 36 months of metered LPG deliveries > a single metered
    electricity snapshot > an annualized firewood lorry-delivery estimate."""
    month_count = (benchmark or {}).get("monthCount") or 0
    if key == "lpg":
        return {"score": 85, "label": f"Measured — {month_count} months of deliveries, 1 institution"} if month_count \
               else {"score": 60, "label": "Measured — 1 institution"}
    if key == "electric":
        return {"score": 45, "label": "Single metered snapshot, 1 institution (200 students)"}
    return {"score": 35, "label": "Single-site annualized estimate (lorry deliveries), 1 institution"}


def _without_none(d):
    return {k: v for k, v in d.items() if v is not None}


def transition_npv(state: AppState, base, target, overrides=None, types=TYPES):
    overrides = overrides or {}
    base_overrides = _without_none({
        "rate": overrides.get("rate"),
        "years": overrides.get("years"),
        "fuelMult": overrides.get("baseFuelMult"),
        "demandMult": overrides.get("demandMult"),
    })
    target_overrides = _without_none({
        "rate": overrides.get("rate"),
        "years": overrides.get("years"),
        "fuelMult": overrides.get("targetFuelMult"),
        "demandMult": overrides.get("demandMult"),
        "setupMult": overrides.get("setupMult"),
    })
    b = lifecycle_for(state, base, base_overrides, types=types)
    t = lifecycle_for(state, target, target_overrides, types=types)
    return b["pvCost"] - t["pvCost"]


def sensitivity_data(state: AppState, base, target, types=TYPES):
    r = state.discountRate
    rows = [
        {"label": f"{types[target['key']]['name']} fuel price", "low": {"targetFuelMult": 0.8}, "high": {"targetFuelMult": 1.2}},
        {"label": f"{types[base['key']]['name']} fuel price", "low": {"baseFuelMult": 0.8}, "high": {"baseFuelMult": 1.2}},
        {"label": "Target setup cost", "low": {"setupMult": 0.8}, "high": {"setupMult": 1.2}},
        {"label": "Institutional demand", "low": {"demandMult": 0.8}, "high": {"demandMult": 1.2}},
        {"label": "Discount rate", "low": {"rate": max(0, r * 0.8)}, "high": {"rate": r * 1.2}},
    ]
    if state.modelMode == "engineering":
        rows.append({"label": "Target efficiency", "low": {"targetFuelMult": 1 / 0.9}, "high": {"targetFuelMult": 1 / 1.1}})
    out = [
        {"label": row["label"],
         "low": transition_npv(state, base, target, row["low"], types),
         "high": transition_npv(state, base, target, row["high"], types)}
        for row in rows
    ]
    out.sort(key=lambda x: abs(x["high"] - x["low"]), reverse=True)
    return out


def seeded_risk(state: AppState, base, target, count=600, types=TYPES):
    seed = 17041

    def random():
        nonlocal seed
        seed = (seed * 1664525 + 1013904223) & 0xFFFFFFFF
        return seed / 4294967296

    def normal():
        return math.sqrt(-2 * math.log(max(random(), 1e-9))) * math.cos(2 * math.pi * random())

    def clamp(v, a, b):
        return max(a, min(b, v))

    values = []
    for _ in range(count):
        common_demand = clamp(1 + normal() * 0.08, 0.72, 1.3)
        base_fuel_mult = clamp(1 + normal() * 0.15, 0.55, 1.55)
        target_fuel_mult = clamp(1 + normal() * 0.15, 0.55, 1.55)
        setup_mult = clamp(1 + normal() * 0.10, 0.7, 1.35)
        values.append(transition_npv(state, base, target, {
            "baseFuelMult": base_fuel_mult,
            "targetFuelMult": target_fuel_mult,
            "setupMult": setup_mult,
            "demandMult": common_demand,
        }, types))

    values.sort()

    def q(p):
        return values[min(len(values) - 1, int(p * (len(values) - 1)))]

    positive = sum(1 for v in values if v > 0) / len(values)
    bins = 24
    vmin, vmax = values[0], values[-1]
    span = max(vmax - vmin, 1)
    counts = [0] * bins
    for v in values:
        counts[min(bins - 1, int((v - vmin) / span * bins))] += 1
    return {"values": values, "positive": positive, "median": q(0.5), "p10": q(0.1), "p90": q(0.9), "counts": counts}


def build_types(dataset):
    """Overwrites TYPES[key].lhv/ef from data.json's constants block."""
    types = {k: dict(v) for k, v in TYPES.items()}
    constants = (dataset or {}).get("constants") or {}
    if constants.get("lpg"):
        types["lpg"]["lhv"] = constants["lpg"]["lhvKwhPerKg"]
        types["lpg"]["ef"] = constants["lpg"]["efKgCo2PerKg"]
    if constants.get("firewood"):
        types["firewood"]["lhv"] = constants["firewood"]["lhvKwhPerKg"]
        types["firewood"]["ef"] = constants["firewood"]["efKgCo2PerKg"]
    if constants.get("electric"):
        types["electric"]["lhv"] = constants["electric"]["lhvKwhPerKwh"]
        types["electric"]["ef"] = constants["electric"]["efKgCo2PerKwh"]
    return types


def defaults_from_dataset(dataset):
    """Reads each source's `defaults` block (terms/price/setup/maint) from data.json's
    `sources.<key>` — these are already population-normalized to BASE_STUDENTS by
    extract_new_data.py. Returns a dict keyed by source."""
    out = {}
    for key in ORDER:
        defaults = ((dataset or {}).get("sources") or {}).get(key, {}).get("defaults")
        if defaults:
            out[key] = {
                "terms": list(defaults["terms"]) if isinstance(defaults.get("terms"), list) else None,
                "price": defaults.get("price"),
                "setup": defaults.get("setup"),
                "maint": defaults.get("maint"),
            }
    return out


def compute_benchmark(dataset):
    """Real min/median/max/avg monthly LPG consumption from the case-study institution's
    own 3-year history — used to tell a user's current rate apart from this site's own
    historical norm (there is no multi-school cohort in this dataset to compare against)."""
    series = lpg_monthly_series(dataset)
    if not series:
        return None
    values = [s["value"] for s in series]
    return {
        "monthlyKg": {"min": min(values), "max": max(values), "median": median(values),
                      "avg": sum(values) / len(values)},
        "monthCount": len(values),
    }


def select_baseline_target(all_by_key, scores):
    """Mirrors renderDecisionSuite()'s baseline/target selection: baseline is always
    firewood; target is the MCDA winner, or the next-best alternative if firewood itself
    won (so the sensitivity/Monte-Carlo panels always compare against a real alternative)."""
    order = list(all_by_key.keys())
    baseline = all_by_key.get("firewood") or all_by_key[order[0]]
    winner = scores[0] if scores else None
    recommended = all_by_key[winner["key"]] if winner else all_by_key[order[0]]
    alternatives = [s for s in scores if s["key"] != baseline["key"]]
    if winner and winner["key"] == baseline["key"]:
        target_score = alternatives[0] if alternatives else winner
    else:
        target_score = winner
    target = all_by_key[target_score["key"]] if target_score else recommended
    return baseline, target, winner, recommended


def payback_series(state: AppState, enabled_results, types=TYPES):
    """Cumulative (undiscounted) cost per enabled+priced source over state.horizon years,
    plus break-even crossings between each pair of series (linear interpolation on the
    year where the sign of their difference flips). Mirrors renderPayback()."""
    horizon = state.horizon
    years = list(range(horizon + 1))
    series = [{
        "key": r["key"], "label": types[r["key"]]["name"],
        "values": [r["setupCost"] + r["totalCostYear"] * y for y in years],
    } for r in enabled_results]

    crossings = []
    for i in range(len(series)):
        for j in range(i + 1, len(series)):
            for y in range(horizon):
                d0 = series[i]["values"][y] - series[j]["values"][y]
                d1 = series[i]["values"][y + 1] - series[j]["values"][y + 1]
                if (d0 < 0 and d1 > 0) or (d0 > 0 and d1 < 0):
                    t = d0 / (d0 - d1)
                    crossings.append({"year": y + t, "a": series[i]["label"], "b": series[j]["label"]})
                    break
    return years, series, crossings
