"""Two-page A4 decision brief, rendered from the app's live results.

build_brief(results, inputs) -> PDF bytes. Every number, ranking, sentence and
chart comes from the two dicts passed in (see make_payload for their shape):
nothing in this module is a hard-coded scenario figure.

Pipeline: matplotlib charts -> inline SVG data URIs -> Jinja2 HTML -> WeasyPrint PDF.
"""
from __future__ import annotations

import base64
import io
import logging
from datetime import datetime
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
from jinja2 import Environment, FileSystemLoader, select_autoescape  # noqa: E402
from markupsafe import Markup, escape  # noqa: E402
from matplotlib.figure import Figure  # noqa: E402

logging.getLogger("matplotlib.font_manager").setLevel(logging.ERROR)
logging.getLogger("fontTools").setLevel(logging.ERROR)

TEMPLATE_DIR = Path(__file__).parent / "templates"

NAVY = "#163a5f"
ACCENT = "#2b7de9"
GRID = "#e5e7eb"
INK = "#1f2937"
MUTED_INK = "#6b7280"
BANK_REST = "#9fb3c8"
# (strong, light) per technology - used for identity only, the same way on every chart and table.
TECH_COLORS = {
    "lpg": ("#2b7de9", "#8fbaf3"),
    "firewood": ("#e8743b", "#f0a07a"),
    "electric": ("#19b394", "#6fd6c4"),
}
FONT_STACK = ["Helvetica", "Arial", "Liberation Sans", "DejaVu Sans"]

MPL_RC = {
    "font.family": "sans-serif",
    "font.sans-serif": FONT_STACK,
    "font.size": 8,
    "axes.titlesize": 9,
    "axes.titleweight": "bold",
    "axes.titlelocation": "left",
    "axes.titlepad": 8,
    "axes.edgecolor": "#9ca3af",
    "axes.labelcolor": INK,
    "axes.spines.top": False,
    "axes.spines.right": False,
    "xtick.color": INK,
    "ytick.color": MUTED_INK,
    "svg.fonttype": "none",
    "svg.hashsalt": "kitchen-brief",
}


# ---------------------------------------------------------------------------
# Payload: flatten the app's live state into the two plain dicts build_brief takes
# ---------------------------------------------------------------------------
def make_payload(state, all_results, lifecycles, scores, baseline_key, evidence, types,
                 sources_meta, objectives, bank_rates, reliability, bank_loan_years=5, now=None):
    """Collects everything the brief needs from the app's compute pipeline.

    Only options that are scored (priced and with consumption) are included,
    ordered by decision score, best first.
    """
    options = []
    for s in scores:
        k = s["key"]
        r, life = all_results[k], lifecycles[k]
        options.append({
            "key": k,
            "name": types[k]["name"],
            "unit": types[k]["unit"],
            "price": state.inputs[k].price,
            "consumptionYear": r["consumptionYear"],
            "fuelCostYear": r["fuelCostYear"],
            "maintYear": r["maintYear"],
            "totalCostYear": r["totalCostYear"],
            "setupCost": r["setupCost"],
            "usefulEnergyYear": r["usefulEnergyYear"],
            "co2Year": r["co2Year"],
            "lcoc": life["lcoc"],
            "pvCapital": life["pvCapital"],
            "score": s["score"],
            "parts": dict(s["parts"]),
            "confidence": evidence[k]["score"],
            "confidenceLabel": evidence[k]["label"],
        })
    results = {
        "options": options,
        "baselineKey": baseline_key,
        "annualMeals": max(state.students * state.meals * state.schoolDays, 1),
    }
    inputs = {
        "students": state.students,
        "meals": state.meals,
        "schoolDays": state.schoolDays,
        "pots": state.pots,
        "analysisYears": state.analysisYears,
        "discountRate": state.discountRate,
        "loanRate": state.loanRate,
        "loanYears": state.loanYears,
        "loanAmount": max(state.bankLoanAmount, 0),
        "bankLoanYears": bank_loan_years,
        "modelMode": state.modelMode,
        "usefulMeal": state.usefulMeal,
        "efficiency": dict(state.efficiency),
        "life": dict(state.life),
        "weights": dict(state.weights),
        "reliability": dict(reliability),
        "techs": {k: {"name": t["name"], "unit": t["unit"], "ef": t["ef"]} for k, t in types.items()},
        "sources": {k: (sources_meta.get(k) or {}).get("schoolLabel") for k in types},
        "evidenceLabels": {k: evidence[k]["label"] for k in types},
        "objective": (objectives or {}).get("generalObjective") or "",
        "banks": [dict(b) for b in bank_rates],
        "generatedAt": (now or datetime.now()).isoformat(timespec="minutes"),
    }
    return results, inputs


def brief_filename(inputs):
    day = datetime.fromisoformat(inputs["generatedAt"]).strftime("%Y-%m-%d")
    return f"kitchen-energy-brief_{int(inputs['students'])}students_{day}.pdf"


# ---------------------------------------------------------------------------
# Formatting
# ---------------------------------------------------------------------------
def kes(n):
    return f"KES {n:,.0f}"


def short(n, money=False):
    """3.72M / 307k / 950 - for KPI cards and chart labels."""
    a = abs(n)
    if a >= 1e6:
        s = f"{n / 1e6:.2f}M" if a < 1e7 else f"{n / 1e6:.1f}M"
    elif a >= 1e3:
        s = f"{n / 1e3:.0f}k"
    else:
        s = f"{n:,.0f}"
    return f"KES {s}" if money else s


def pct(n):
    return f"{n:.0f}%"


def rich(text):
    """Escape, then render CO₂ with a real subscript."""
    return Markup(str(escape(text)).replace("CO₂", "CO<sub>2</sub>"))


def bold_lead(lead, text):
    return {"lead": lead, "text": text}


# ---------------------------------------------------------------------------
# Charts
# ---------------------------------------------------------------------------
def _svg_uri(fig):
    buf = io.BytesIO()
    fig.savefig(buf, format="svg", transparent=True)
    return "data:image/svg+xml;base64," + base64.b64encode(buf.getvalue()).decode()


def _figure(w_mm, h_mm):
    with matplotlib.rc_context(MPL_RC):
        fig = Figure(figsize=(w_mm / 25.4, h_mm / 25.4), layout="constrained")
        ax = fig.add_subplot()
    return fig, ax


def _style_axes(ax, grid_axis="y"):
    ax.grid(axis=grid_axis, color=GRID, linewidth=0.6)
    ax.set_axisbelow(True)
    ax.tick_params(length=0)
    for side in ("left", "bottom"):
        ax.spines[side].set_color("#d1d5db")
        ax.spines[side].set_linewidth(0.6)


def small_bar(options, values, title, label_fmt, top_key):
    with matplotlib.rc_context(MPL_RC):
        fig, ax = _figure(58, 40)
        names = [o["name"] for o in options]
        colors = [TECH_COLORS[o["key"]][0] for o in options]
        bars = ax.bar(names, values, color=colors, width=0.62)
        ax.set_title(title)
        _style_axes(ax)
        ax.set_ylim(0, max(max(values), 1e-9) * 1.22)
        ax.yaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda v, _: f"{v:g}"))
        ax.tick_params(axis="y", labelsize=6.5)
        for bar, v in zip(bars, values):
            ax.annotate(label_fmt(v), (bar.get_x() + bar.get_width() / 2, bar.get_height()),
                        xytext=(0, 2), textcoords="offset points", ha="center", va="bottom",
                        fontsize=7, fontweight="bold", color=INK)
        for tick, o in zip(ax.get_xticklabels(), options):
            if o["key"] == top_key:
                tick.set_fontweight("bold")
        return _svg_uri(fig)


def bubble_chart(options, annual_meals):
    with matplotlib.rc_context(MPL_RC):
        fig, ax = _figure(88, 57)
        xs = [o["lcoc"] for o in options]
        ys = [o["co2Year"] * 1000 / annual_meals for o in options]
        sizes = [80 + o["confidence"] * 9 for o in options]
        for o, x, y, s in zip(options, xs, ys, sizes):
            strong, light = TECH_COLORS[o["key"]]
            ax.scatter([x], [y], s=s, color=light, edgecolor=strong, linewidth=1.2, alpha=0.9, zorder=3,
                       clip_on=False)
            ax.annotate(f"{o['name']}\n{o['confidence']}% confidence", (x, y), xytext=((s ** 0.5) / 2 + 3, 0),
                        textcoords="offset points", ha="left", va="center", fontsize=6.5, color=INK,
                        fontweight="bold" if o is options[0] else "normal")
        ax.set_title("Cost vs emissions per meal")
        ax.set_xlabel("Cost per meal (KES)", fontsize=7)
        ax.set_ylabel("g CO₂ per meal", fontsize=7)
        ax.tick_params(labelsize=6.5)
        _style_axes(ax, grid_axis="both")
        xspan, yspan = max(xs) - min(xs) or max(xs) or 1, max(ys) - min(ys) or max(ys) or 1
        ax.set_xlim(max(0, min(xs) - 0.2 * xspan), max(xs) + 0.45 * xspan)
        ytop = max(ys) * 1.18 or 1
        ax.set_ylim(-0.12 * ytop, ytop)  # headroom so a near-zero bubble clears the axis
        ax.set_yticks([t for t in ax.get_yticks() if 0 <= t <= ytop])
        return _svg_uri(fig)


def bank_chart(banks):
    with matplotlib.rc_context(MPL_RC):
        fig, ax = _figure(184, 10 + 7.5 * len(banks))
        names = [b["name"] for b in banks][::-1]
        vals = [b["interest"] / 1e6 for b in banks][::-1]
        colors = [BANK_REST] * (len(banks) - 1) + [NAVY]
        bars = ax.barh(names, vals, color=colors, height=0.62)
        ax.set_title("Total interest over the loan, lowest first")
        _style_axes(ax, grid_axis="x")
        ax.set_xlim(0, max(vals) * 1.28 if max(vals) > 0 else 1)
        ax.xaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda v, _: f"{v:g}M"))
        ax.tick_params(labelsize=7)
        for bar, b in zip(bars, banks[::-1]):
            ax.annotate(f"KES {b['interest'] / 1e6:.2f}M · {b['rate'] * 100:.2f}%",
                        (bar.get_width(), bar.get_y() + bar.get_height() / 2), xytext=(4, 0),
                        textcoords="offset points", va="center", fontsize=7, color=INK,
                        fontweight="bold" if b is banks[0] else "normal")
        ax.get_yticklabels()[-1].set_fontweight("bold")
        return _svg_uri(fig)


# ---------------------------------------------------------------------------
# Rule-based narrative
# ---------------------------------------------------------------------------
def annuity(principal, annual_rate, months):
    if principal <= 0:
        return {"monthly": 0.0, "total": 0.0, "interest": 0.0}
    r = annual_rate / 12
    monthly = principal * r * (1 + r) ** months / ((1 + r) ** months - 1) if r > 0 else principal / months
    total = monthly * months
    return {"monthly": monthly, "total": total, "interest": total - principal}


def _pv_factor(years, rate):
    return sum(1 / (1 + rate) ** y for y in range(1, years + 1))


def break_even_price(o, target_lcoc, results, inputs):
    """Fuel price/tariff at which option o's LCOC equals target_lcoc (LCOC is linear in price)."""
    pvf = _pv_factor(inputs["analysisYears"], inputs["discountRate"])
    if o["consumptionYear"] <= 0 or pvf <= 0:
        return None
    pv_meals = results["annualMeals"] * pvf
    return (target_lcoc * pv_meals - o["pvCapital"] - o["maintYear"] * pvf) / (o["consumptionYear"] * pvf)


def _change(a, b):
    """Signed % change of a relative to b."""
    return (a - b) / b * 100 if b else None


def _lower_first(s):
    """Lower-case a leading word unless it's an acronym (e.g. keeps "CBK")."""
    return s[0].lower() + s[1:] if len(s) > 1 and not s[1].isupper() else s


def _join(items):
    items = list(items)
    if len(items) <= 1:
        return "".join(items)
    return ", ".join(items[:-1]) + " and " + items[-1]


def build_context(results, inputs):
    opts = results["options"]
    meals = results["annualMeals"]
    generated = datetime.fromisoformat(inputs["generatedAt"])
    ctx = {
        "generated": generated.strftime("%-d %B %Y, %H:%M"),
        "students": f"{inputs['students']:,}",
        "techs_compared": " vs ".join(o["name"] for o in opts) or "No priced options",
        "colors": TECH_COLORS,
        "navy": NAVY,
        "options": opts,
    }
    if not opts:
        ctx["empty"] = True
        return ctx

    top = opts[0]
    base = next((o for o in opts if o["key"] == results["baselineKey"]), None)
    comp = base if base and base is not top else (opts[1] if len(opts) > 1 else None)
    for o in opts:
        o["gPerMeal"] = o["co2Year"] * 1000 / meals
    ctx["top"] = top

    # --- Recommendation ----------------------------------------------------
    if base and base is not top:
        ctx["rec_title"] = f"Recommendation: switch to {top['name']}"
    elif base and base is top:
        ctx["rec_title"] = f"Recommendation: stay with {top['name']}"
    else:
        ctx["rec_title"] = f"Recommendation: adopt {top['name']}"
    w = inputs["weights"]
    others = [f"{o['name']} ({o['score']:.0f})" for o in opts[1:]]
    sentences = [
        f"{top['name']} ranks first with a decision score of {top['score']:.0f}/100"
        + (f", ahead of {_join(others)}" if others else "")
        + f". The score weights lifecycle cost {w['cost']}%, carbon {w['carbon']}%, upfront capital "
          f"{w['capital']}% and reliability {w['reliability']}%."
    ]
    if comp:
        dc = _change(top["lcoc"], comp["lcoc"])
        cost_bit = (f"It costs KES {top['lcoc']:.2f} per meal, {abs(dc):.0f}% "
                    f"{'less' if dc < 0 else 'more'} than {comp['name']} (KES {comp['lcoc']:.2f})")
        de = _change(top["co2Year"], comp["co2Year"])
        if de is None:
            co2_bit = f"and emits {top['co2Year'] / 1000:,.0f} t CO₂ a year where {comp['name']} emits none"
        elif de <= 0:
            co2_bit = f"and cuts CO₂ emissions by {abs(de):.0f}%"
        else:
            co2_bit = f"but emits {de:.0f}% more CO₂"
        sentences.append(f"{cost_bit}, {co2_bit}.")
    conf = _join(f"{o['name']} {o['confidence']}%" for o in opts)
    weak = [o for o in opts if o["confidence"] < 50]
    conf_sentence = f"Data confidence: {conf}."
    if weak:
        conf_sentence += (f" {_join(o['name'] for o in weak)} {'rests' if len(weak) == 1 else 'rest'} on "
                          "single-site estimates, so treat those figures as indicative.")
    sentences.append(conf_sentence)
    ctx["rec_sentences"] = sentences

    # --- KPI cards ---------------------------------------------------------
    strong = TECH_COLORS[top["key"]][0]
    kpis = [{"label": "Decision score", "value": f"{top['score']:.0f}", "suffix": "/100",
             "sub": f"Rank 1 of {len(opts)}", "color": NAVY}]
    if comp:
        dc = _change(top["lcoc"], comp["lcoc"])
        kpis.append({"label": "Cost per meal", "value": f"KES {top['lcoc']:.2f}", "suffix": "",
                     "sub": f"{abs(dc):.0f}% {'below' if dc < 0 else 'above'} {comp['name']}", "color": strong})
        saving = comp["totalCostYear"] - top["totalCostYear"]
        kpis.append({"label": "Annual saving" if saving >= 0 else "Extra annual cost",
                     "value": short(abs(saving), money=True), "suffix": "",
                     "sub": f"vs {comp['name']} · fuel + O&M", "color": strong})
        avoided = (comp["co2Year"] - top["co2Year"]) / 1000
        de = _change(top["co2Year"], comp["co2Year"])
        kpis.append({"label": "CO₂ avoided per year" if avoided >= 0 else "Extra CO₂ per year",
                     "value": f"{abs(avoided):,.0f} t", "suffix": "",
                     "sub": (f"{abs(de):.0f}% {'less' if avoided >= 0 else 'more'} than {comp['name']}"
                             if de is not None else f"vs {comp['name']}"), "color": strong})
    else:
        kpis += [
            {"label": "Cost per meal", "value": f"KES {top['lcoc']:.2f}", "suffix": "", "sub": "Only option priced", "color": strong},
            {"label": "Annual running cost", "value": short(top["totalCostYear"], money=True), "suffix": "",
             "sub": "Fuel/electricity + O&M", "color": strong},
            {"label": "CO₂ per year", "value": f"{top['co2Year'] / 1000:,.0f} t", "suffix": "", "sub": "Annual emissions", "color": strong},
        ]
    ctx["kpis"] = kpis

    # --- Charts ------------------------------------------------------------
    ctx["chart_cost"] = small_bar(opts, [o["totalCostYear"] / 1e6 for o in opts], "Annual running cost (KES M)",
                                  lambda v: f"{v:.2f}M" if v < 10 else f"{v:.1f}M", top["key"])
    ctx["chart_lcoc"] = small_bar(opts, [o["lcoc"] for o in opts], "Cost per meal (LCOC, KES)",
                                  lambda v: f"{v:.2f}", top["key"])
    ctx["chart_co2"] = small_bar(opts, [o["co2Year"] / 1000 for o in opts], "Annual emissions (t CO₂)",
                                 lambda v: f"{v:,.0f}", top["key"])
    ctx["chart_bubble"] = bubble_chart(opts, meals)

    # --- Technology table --------------------------------------------------
    ctx["rows"] = [{
        "key": o["key"], "name": o["name"], "top": o is top,
        "fuel": f"{o['consumptionYear']:,.0f} {o['unit']}",
        "cost": f"{o['totalCostYear']:,.0f}",
        "useful": f"{o['usefulEnergyYear']:,.0f}",
        "co2": f"{o['co2Year'] / 1000:,.1f}",
        "lcoc": f"{o['lcoc']:.2f}",
        "conf": f"{o['confidence']}%",
    } for o in opts]
    eff = inputs["efficiency"]
    ctx["table_note"] = (
        f"Cost/meal is the levelised cost of cooking: capital, replacements, fuel/electricity and O&M "
        f"discounted at {inputs['discountRate'] * 100:.1f}% over {inputs['analysisYears']} years, divided by "
        f"discounted meals served ({meals:,} a year). Useful energy = fuel energy × stove efficiency ("
        + ", ".join(f"{o['name']} {eff[o['key']] * 100:.0f}%" for o in opts)
        + ("); each option is based on its own case-study school's consumption, so useful energy is not "
           "identical across options." if inputs["modelMode"] != "engineering" else
           "); bottom-up mode sizes every option to the same useful cooking demand.")
    )

    # --- What this means ---------------------------------------------------
    cheap = min(opts, key=lambda o: o["lcoc"])
    dear = max(opts, key=lambda o: o["lcoc"])
    clean = min(opts, key=lambda o: o["gPerMeal"])
    dirty = max(opts, key=lambda o: o["gPerMeal"])
    bullets = []
    text = f"KES {cheap['lcoc']:.2f} per meal"
    if dear is not cheap:
        text += f", {abs(_change(cheap['lcoc'], dear['lcoc'])):.0f}% below {dear['name']} (KES {dear['lcoc']:.2f})"
    text += (", and also the lowest-emission option." if clean is cheap and len(opts) > 1 else ".")
    bullets.append(bold_lead(f"Cheapest: {cheap['name']}.", text))
    if dirty is not clean:
        text = f"{dirty['gPerMeal']:,.0f} g CO₂ per meal"
        text += (f", {dirty['gPerMeal'] / clean['gPerMeal']:.1f}× {clean['name']}." if clean["gPerMeal"] > 0
                 else f", while {clean['name']} emits none.")
        bullets.append(bold_lead(f"Dirtiest: {dirty['name']}.", text))

    def price_gap(o):
        p = break_even_price(o, cheap["lcoc"], results, inputs)
        word = "tariff" if o["key"] == "electric" else "price"
        if p is None:
            return ""
        if p <= 0:
            return f" Even a zero {word} would not close the gap: its capital and O&M alone cost more per meal."
        return (f" Its {word} would need to fall from KES {o['price']:,.2f} to KES {p:,.2f} per {o['unit']} "
                f"to match {cheap['name']}.")

    if clean is not cheap:
        bullets.append(bold_lead(
            f"Clean but costlier: {clean['name']}.",
            f"Lowest emissions ({clean['gPerMeal']:,.0f} g CO₂/meal) but KES {clean['lcoc'] - cheap['lcoc']:.2f} "
            f"more per meal than {cheap['name']}." + price_gap(clean)))
    elif dear is not cheap:
        bullets.append(bold_lead(
            f"Most expensive: {dear['name']}.",
            f"KES {dear['lcoc']:.2f} per meal, {dear['lcoc'] / cheap['lcoc']:.1f}× {cheap['name']}." + price_gap(dear)))
    if weak:
        bullets.append(bold_lead(
            "Weak data: " + _join(f"{o['name']} ({o['confidence']}%)" for o in weak) + ".",
            "Single-site estimates; collect metered data before committing capital."))
    ctx["bullets"] = bullets[:4]

    # --- Page 2: scenario --------------------------------------------------
    method = "Bottom-up engineering" if inputs["modelMode"] == "engineering" else "Case-study scaling"
    ctx["tiles"] = [
        ("Students", f"{inputs['students']:,}"),
        ("Meals per day", f"{inputs['meals']}"),
        ("School days / year", f"{inputs['schoolDays']}"),
        ("Pots / boilers", f"{inputs['pots']}"),
        ("Analysis period", f"{inputs['analysisYears']} years"),
        ("Discount rate", f"{inputs['discountRate'] * 100:.1f}%"),
        ("Planning loan", f"{inputs['loanRate'] * 100:.1f}% · {inputs['loanYears']} yrs"),
        ("Method", method),
    ]

    # --- Page 2: financing -------------------------------------------------
    amount = inputs["loanAmount"]
    years = inputs["bankLoanYears"]
    ctx["loan_title"] = f"Financing: {years}-year loan of {kes(amount)}"
    if amount > 0 and inputs["banks"]:
        banks = sorted(({**b, **annuity(amount, b["rate"], years * 12)} for b in inputs["banks"]),
                       key=lambda b: b["interest"])
        best = banks[0]
        ctx["bank_chart"] = bank_chart(banks)
        ctx["bank_rows"] = [{
            "name": b["name"], "best": b is best, "rate": f"{b['rate'] * 100:.2f}%",
            "monthly": kes(b["monthly"]), "total": kes(b["total"]), "interest": kes(b["interest"]),
        } for b in banks]
        notes = []
        sized = [o["name"] for o in opts if abs(o["setupCost"] - amount) < 1]
        if sized:
            notes.append(f"The amount matches {_join(sized)}'s setup cost.")
        notes.append(f"{best['name']} is cheapest at {best['rate'] * 100:.2f}%: {kes(best['monthly'])} a month, "
                     f"{kes(best['interest'])} interest in total.")
        if comp and base and base is not top:
            saving = comp["totalCostYear"] - top["totalCostYear"]
            if saving > 0:
                notes.append(f"That interest equals about {best['interest'] / saving:.1f} years of "
                             f"{top['name']}'s running-cost saving over {comp['name']} ({short(saving, money=True)}/yr).")
        notes.append(f"The {inputs['loanRate'] * 100:.1f}% planning rate in the scenario is a flat assumption; "
                     "the bank figures use each bank's own rate.")
        ctx["loan_notes"] = " ".join(notes)

    # --- Page 2: assumptions -----------------------------------------------
    techs, src, life = inputs["techs"], inputs["sources"], inputs["life"]
    ef_unit = {"lpg": "kg CO₂/kg", "firewood": "kg CO₂/kg", "electric": "kg CO₂/kWh"}
    rel = inputs["reliability"]
    keys = [o["key"] for o in opts]
    ctx["assumptions"] = [
        bold_lead("Cooking demand.", f"{inputs['usefulMeal']} kWh of useful heat per meal; {meals:,} meals a year "
                  f"({inputs['students']:,} students × {inputs['meals']} meals × {inputs['schoolDays']} days)."),
        bold_lead("Stove efficiency.", ", ".join(f"{techs[k]['name']} {inputs['efficiency'][k] * 100:.0f}%" for k in keys) + "."),
        bold_lead("Equipment life.", ", ".join(f"{techs[k]['name']} {life[k]} yrs" for k in keys)
                  + "; replacements inside the analysis period are included."),
        bold_lead("Emission factors.", ", ".join(f"{techs[k]['name']} {techs[k]['ef']:.3g} {ef_unit.get(k, '')}" for k in keys)
                  + ". Firewood counts all CO₂ (no credit for renewably harvested wood); electric uses "
                    "Kenya's grid combined margin, not zero."),
        bold_lead("Case-study sources.", "; ".join(
            f"{techs[k]['name']}: {src.get(k) or 'case study'}, {_lower_first(inputs['evidenceLabels'][k])}"
            for k in keys) + f". Scaled to {inputs['students']:,} students."),
        bold_lead("Placeholders.", "Decision weights (cost {cost}%, carbon {carbon}%, capital {capital}%, reliability "
                  "{reliability}%) and reliability scores (".format(**inputs["weights"])
                  + ", ".join(f"{techs[k]['name']} {rel[k]}" for k in keys) + ") are editable planning assumptions."),
        bold_lead("Loan caveats.", f"Equal monthly reducing-balance payments over {years} years; excludes fees, "
                  "insurance, taxes and rate changes. Rates: " + "; ".join(
                      f"{b['name']} ({_lower_first(b['basis'])})" for b in inputs["banks"]) + "."),
        bold_lead("Before investing.", "A site engineering survey, supplier quotations and financing approval "
                  "are required. This brief is a planning estimate."),
    ]
    ctx["objective"] = inputs["objective"]
    return ctx


# ---------------------------------------------------------------------------
# Rendering
# ---------------------------------------------------------------------------
_env = Environment(loader=FileSystemLoader(TEMPLATE_DIR), autoescape=select_autoescape(["html", "j2"]))
_env.filters["rich"] = rich


def render_html(results, inputs):
    return _env.get_template("brief.html.j2").render(**build_context(results, inputs))


def render_document(results, inputs):
    from weasyprint import HTML  # imported lazily: needs Pango at runtime

    return HTML(string=render_html(results, inputs), base_url=str(TEMPLATE_DIR)).render()


def build_brief(results: dict, inputs: dict) -> bytes:
    return render_document(results, inputs).write_pdf()
