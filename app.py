"""Institutional Kitchen Energy Estimator — built around a single real
case-study institution per technology (LPG, firewood, electric), driven by the
dissertation's stated research objectives (see `new_data/Dissertation data 1.xlsx`,
"Objectives" sheet). All formulas live in logic.py.
"""
import json
import unicodedata
from datetime import datetime

import plotly.graph_objects as go
import plotly.io as pio
import streamlit as st
from fpdf import FPDF
from fpdf.fonts import FontFace

import logic as L

st.set_page_config(
    page_title="Institutional Kitchen Energy Estimator",
    page_icon=":material/skillet:",
    layout="wide",
)

# One fixed, judgment-neutral color per fuel - used ONLY for fuel identity,
# never reused for other chart semantics (low/high, good/bad, bins, etc).
FUEL = {"lpg": "#2563EB", "firewood": "#B45309", "electric": "#0D9488"}
MUTED = "#CBD5E1"
# Neutral two-tone pair for non-fuel chart meanings (e.g. "20% lower" vs "20% higher").
NEUTRAL_LOW, NEUTRAL_HIGH = "#94A3B8", "#1F2937"
GOOD, BAD = "#0D9488", "#DC2626"

CHART_CONFIG = {"displayModeBar": False}

pio.templates["kitchen"] = pio.templates["plotly_white"].update(layout=dict(
    font=dict(family="sans-serif", size=13, color="#1F2328"),
    margin=dict(l=10, r=10, t=30, b=10),
    xaxis=dict(showgrid=False, zeroline=False),
    yaxis=dict(gridcolor="#EEEEEA", zeroline=False),
    paper_bgcolor="rgba(0,0,0,0)",
    plot_bgcolor="rgba(0,0,0,0)",
))
pio.templates.default = "kitchen"

BASE_DEFAULTS = {
    "lpg": {"terms": [3000, 2800, 3200], "price": 120, "maint": 0, "setup": 0, "active": True},
    "firewood": {"terms": [225000, 225000, 225000], "price": 5, "maint": 0, "setup": 200000, "active": False},
    "electric": {"terms": [0, 0, 0], "price": 30, "maint": 0, "setup": 0, "active": False},
}
EFF_DEFAULTS = {"lpg": 0.55, "firewood": 0.20, "electric": 0.80}
LIFE_DEFAULTS = {"lpg": 10, "firewood": 5, "electric": 15}


# ---------------------------------------------------------------------------
# Data loading
# ---------------------------------------------------------------------------
@st.cache_data
def load_dataset():
    try:
        with open("data.json") as f:
            return json.load(f)
    except Exception:
        return None


DATASET = load_dataset()
TYPES = L.build_types(DATASET)
BENCHMARK = L.compute_benchmark(DATASET)
DEFAULTS_FROM_DATA = L.defaults_from_dataset(DATASET)
SOURCES_META = (DATASET or {}).get("sources") or {}
OBJECTIVES = ((DATASET or {}).get("metadata") or {}).get("objectives") or {}


# ---------------------------------------------------------------------------
# Session-state init
# ---------------------------------------------------------------------------
def init_state():
    ss = st.session_state
    ss.setdefault("students", L.BASE_STUDENTS)
    ss.setdefault("meals", 3)
    # 8 pots matches the default 2,000-student / 250-servings-per-batch capacity
    # requirement exactly, so a first-time visitor doesn't land on a warning.
    ss.setdefault("pots", 8)
    ss.setdefault("schoolDays", 190)
    ss.setdefault("scaleStudents", True)
    ss.setdefault("horizon", 10)
    ss.setdefault("modelMode", "scaled")
    ss.setdefault("usefulMeal", 0.25)
    ss.setdefault("servingsPot", 250)
    ss.setdefault("batchesMeal", 1)
    ss.setdefault("analysisYears", 10)
    ss.setdefault("discountRatePct", 10.0)
    ss.setdefault("loanRatePct", 12.0)
    ss.setdefault("loanYears", 5)
    ss.setdefault("weightCost", 40)
    ss.setdefault("weightCarbon", 25)
    ss.setdefault("weightCapital", 20)
    ss.setdefault("weightReliability", 15)
    # Defaults to LPG's own setup cost (not an arbitrary figure) so the bank
    # financing section starts tied to a real number shown elsewhere on the page.
    ss.setdefault("bankLoanAmount", DEFAULTS_FROM_DATA.get("lpg", {}).get("setup") or BASE_DEFAULTS["lpg"]["setup"])

    for key in L.ORDER:
        bd = BASE_DEFAULTS[key]
        ds = DEFAULTS_FROM_DATA.get(key, {})
        terms = ds.get("terms") if ds.get("terms") is not None else bd["terms"]
        price = ds.get("price") if ds.get("price") is not None else bd["price"]
        setup = ds.get("setup") if ds.get("setup") is not None else bd["setup"]
        maint = ds.get("maint") if ds.get("maint") is not None else bd["maint"]
        ss.setdefault(f"active_{key}", bd["active"])
        ss.setdefault(f"price_{key}", float(price))
        ss.setdefault(f"maint_{key}", float(maint))
        ss.setdefault(f"setup_{key}", float(setup))
        for i in range(L.TERMS_PER_YEAR):
            ss.setdefault(f"term_{key}_{i}", float(terms[i]))
        ss.setdefault(f"selTerm_{key}", 0)
        ss.setdefault(f"eff_{key}", EFF_DEFAULTS[key])
        ss.setdefault(f"life_{key}", LIFE_DEFAULTS[key])


init_state()


def build_state():
    ss = st.session_state
    s = L.AppState()
    s.students, s.meals, s.pots, s.schoolDays = ss["students"], ss["meals"], ss["pots"], ss["schoolDays"]
    s.scaleStudents, s.horizon = ss["scaleStudents"], ss["horizon"]
    s.modelMode = ss["modelMode"]
    s.usefulMeal, s.servingsPot, s.batchesMeal = ss["usefulMeal"], ss["servingsPot"], ss["batchesMeal"]
    s.analysisYears = ss["analysisYears"]
    s.discountRate, s.loanRate, s.loanYears = ss["discountRatePct"] / 100, ss["loanRatePct"] / 100, ss["loanYears"]
    s.bankLoanAmount = ss["bankLoanAmount"]
    s.weights = {"cost": ss["weightCost"], "carbon": ss["weightCarbon"],
                 "capital": ss["weightCapital"], "reliability": ss["weightReliability"]}
    s.efficiency = {k: ss[f"eff_{k}"] for k in L.ORDER}
    s.life = {k: ss[f"life_{k}"] for k in L.ORDER}
    s.active = {k: ss[f"active_{k}"] for k in L.ORDER}
    s.selTerm = {k: ss[f"selTerm_{k}"] for k in L.ORDER}
    s.inputs = {
        k: L.SourceInputs(
            terms=[ss[f"term_{k}_{i}"] for i in range(L.TERMS_PER_YEAR)],
            price=ss[f"price_{k}"], maint=ss[f"maint_{k}"], setup=ss[f"setup_{k}"],
        ) for k in L.ORDER
    }
    return s


# ---------------------------------------------------------------------------
# Small helpers
# ---------------------------------------------------------------------------
def name(key):
    return TYPES[key]["name"]


def cheapest_and_priciest(items, value_fn):
    """Returns (cheapest item, cheapest value, priciest item, priciest value)."""
    ranked = sorted(items, key=value_fn)
    lo, hi = ranked[0], ranked[-1]
    return lo, value_fn(lo), hi, value_fn(hi)


def pct_more(hi_value, lo_value):
    if lo_value <= 0:
        return None
    return (hi_value - lo_value) / lo_value * 100


def faded(hex_color, alpha=0.35):
    """hex_color at reduced opacity, for de-emphasizing non-highlighted bars
    while keeping each fuel's own identity color (never falling back to grey)."""
    r, g, b = int(hex_color[1:3], 16), int(hex_color[3:5], 16), int(hex_color[5:7], 16)
    return f"rgba({r},{g},{b},{alpha})"


def show_chart(fig, key, alt, height=None):
    if height:
        fig.update_layout(height=height)
    st.plotly_chart(fig, width="stretch", key=key, alt=alt, config=CHART_CONFIG, theme=None)


# ---------------------------------------------------------------------------
# Sidebar — inputs
# ---------------------------------------------------------------------------
with st.sidebar:
    st.subheader("Build your scenario", icon=":material/edit_note:")
    st.caption("Set the school profile and energy sources below, then click **Build scenario** to "
               "recalculate everything at once.")

    with st.form("scenario_form", border=False):
        st.markdown("**Institution**")
        st.number_input("Students", min_value=10, step=10, key="students")
        st.segmented_control("Meals / day", options=[1, 2, 3], key="meals")
        st.number_input("Cooking pots / boilers", min_value=0, step=1, key="pots")
        st.number_input("School days / year", min_value=60, step=5, key="schoolDays")
        st.checkbox(
            "Scale demand with enrollment", key="scaleStudents",
            disabled=(st.session_state["modelMode"] == "engineering"),
            help=f"Uses {L.BASE_STUDENTS:,} students as the fuel-consumption baseline (the case-study "
                 "institutions' own size). Turn off to treat entered term amounts as fixed totals.",
        )

        st.markdown("**Energy sources**")
        st.caption("Switch on the ones you want included in your totals.")
        icons = {"lpg": ":material/propane_tank:", "firewood": ":material/forest:", "electric": ":material/electric_bolt:"}
        for key in L.ORDER:
            t = TYPES[key]
            src = SOURCES_META.get(key, {})
            tag = f" · {src['schoolLabel']}" if src.get("schoolLabel") else ""
            with st.expander(f"{t['name']}{tag}", expanded=st.session_state[f"active_{key}"], icon=icons[key]):
                st.checkbox("Include in total", key=f"active_{key}")
                cols = st.columns(L.TERMS_PER_YEAR)
                for i, c in enumerate(cols):
                    c.number_input(f"Term {i+1}", min_value=0.0, step=100.0, key=f"term_{key}_{i}")
                st.selectbox("Highlighted term (for the chart)", options=list(range(L.TERMS_PER_YEAR)),
                             format_func=lambda i: f"Term {i+1}", key=f"selTerm_{key}")
                price_label = "Tariff / kWh (KES)" if key == "electric" else f"Price / {t['unit']} (KES)"
                st.number_input(price_label, min_value=0.0, step=0.5, key=f"price_{key}")
                st.number_input("Maintenance / term (KES)", min_value=0.0, step=500.0, key=f"maint_{key}")
                setup_label = "System cost (KES, one-time)" if key == "electric" else "Setup cost (KES, one-time)"
                st.number_input(setup_label, min_value=0.0, step=1000.0, key=f"setup_{key}")

        with st.expander("Decision model settings", icon=":material/tune:"):
            st.selectbox(
                "Consumption methodology", options=["scaled", "engineering"],
                format_func=lambda v: "Empirical baseline scaling" if v == "scaled" else "Bottom-up engineering model",
                key="modelMode",
            )
            st.number_input("Useful energy / meal (kWh)", min_value=0.01, step=0.01, key="usefulMeal")
            st.number_input("Servings / pot batch", min_value=1, step=10, key="servingsPot")
            st.number_input("Batches / meal", min_value=1, step=1, key="batchesMeal")
            st.number_input("Analysis period (years)", min_value=3, max_value=30, step=1, key="analysisYears")
            st.number_input("Discount rate (%)", min_value=0.0, max_value=50.0, step=0.5, key="discountRatePct")
            st.number_input("Loan interest (%)", min_value=0.0, max_value=50.0, step=0.5, key="loanRatePct",
                             help="Used only by the 'Investment case vs firewood' table's Monthly column. The "
                                  "Kenyan bank comparison further down uses each bank's own published rate instead.")
            st.number_input("Loan term (years)", min_value=1, max_value=20, step=1, key="loanYears")

        with st.expander("Technology assumptions (efficiency & life)", icon=":material/settings_suggest:"):
            for key in L.ORDER:
                st.caption(TYPES[key]["name"])
                c1, c2 = st.columns(2)
                c1.number_input("Efficiency", min_value=0.05, max_value=1.0, step=0.01, key=f"eff_{key}", label_visibility="collapsed")
                c2.number_input("Life (years)", min_value=1, max_value=30, step=1, key=f"life_{key}", label_visibility="collapsed")

        with st.expander("Decision weights (%)", icon=":material/balance:"):
            st.caption("How much each factor should influence the recommendation.")
            st.slider("Lifecycle cost", 0, 100, step=5, key="weightCost")
            st.slider("Carbon", 0, 100, step=5, key="weightCarbon")
            st.slider("Upfront capital", 0, 100, step=5, key="weightCapital")
            st.slider("Reliability", 0, 100, step=5, key="weightReliability")

        st.space("small")
        st.form_submit_button("Build scenario", icon=":material/play_arrow:", type="primary", width="stretch")

    def use_setup_cost(source_key):
        st.session_state["bankLoanAmount"] = st.session_state[f"setup_{source_key}"]

    with st.expander("Bank financing & payback chart", icon=":material/account_balance:"):
        st.number_input("Amount to borrow (KES)", min_value=0.0, step=10000.0, key="bankLoanAmount")
        st.caption("Defaults to LPG's setup cost. Use a button below to match a different source's setup cost instead.")
        bcols = st.columns(3)
        for i, key in enumerate(L.ORDER):
            bcols[i].button(f"Use {TYPES[key]['name']} setup cost", key=f"loan_src_{key}",
                             on_click=use_setup_cost, args=(key,))
        st.segmented_control("Payback chart horizon (years)", options=[5, 10, 15], key="horizon")

state = build_state()


# ---------------------------------------------------------------------------
# Compute pipeline
# ---------------------------------------------------------------------------
all_results = L.compute_all(state, TYPES)
all_list = [all_results[k] for k in L.ORDER]
lifecycles = L.lifecycles_for_all(state, all_results, TYPES)
available = L.available_results(state, all_list)
scores = L.score_options(state, available, lifecycles) if available else []
baseline, target, winner, recommended = L.select_baseline_target(all_results, scores)
has_transition = target is not None and baseline is not None and target["key"] != baseline["key"]
sensitivity = L.sensitivity_data(state, baseline, target, TYPES) if has_transition else None
risk = L.seeded_risk(state, baseline, target, types=TYPES) if has_transition else None
evidence = {k: L.evidence_score(state, DATASET, BENCHMARK, k) for k in L.ORDER}
meta = (DATASET or {}).get("metadata") or {}
base_npv = L.transition_npv(state, baseline, target, {}, TYPES) if has_transition else None


# ---------------------------------------------------------------------------
# Header + research objectives
# ---------------------------------------------------------------------------
st.title("Institutional kitchen energy estimator", icon=":material/skillet:")
if DATASET:
    labels = ", ".join(f"{SOURCES_META[k]['schoolLabel']} ({name(k)})" for k in L.ORDER if k in SOURCES_META)
    st.caption(f"Grounded in real case-study data from {meta.get('startYear')}–{meta.get('endYear')}: {labels}")
else:
    st.caption("Using built-in planning defaults · project dataset unavailable")

st.markdown(
    "This dashboard answers one question: **for your school, which cooking fuel costs the least "
    "over time, and how confident can you be in that answer?** Edit the scenario in the sidebar, "
    "then click **Build scenario** to recalculate everything below."
)

if OBJECTIVES:
    with st.expander("Why this dashboard exists — the research objectives behind it", icon=":material/school:"):
        st.markdown(f"**General objective:** {OBJECTIVES.get('generalObjective')}")
        st.markdown("**Specific objectives:**")
        for i, obj in enumerate(OBJECTIVES.get("specificObjectives", []), 1):
            st.markdown(f"{i}. {obj}")
        if OBJECTIVES.get("researchQuestion"):
            st.info(
                f"{OBJECTIVES['researchQuestion']} ({OBJECTIVES.get('researchMethodNote', '')}) — answered "
                "further down, in Section 1's cumulative-cost chart.",
                icon=":material/help:", title="Key research question",
            )

st.space("medium")


# ---------------------------------------------------------------------------
# Verdict — the recommendation, up front, with why it wins
# ---------------------------------------------------------------------------
with st.container(border=True):
    if not winner:
        st.subheader("Configure a scenario to get a recommendation", icon=":material/help:")
        st.caption("Switch on at least one priced source in the sidebar (consumption plus either a tariff "
                   "or a setup cost), then click Build scenario.")
    else:
        w, w_life = all_results[winner["key"]], lifecycles[winner["key"]]
        st.subheader(f"{name(winner['key'])} is the recommended choice", icon=":material/emoji_events:")
        risk_bit = ""
        if has_transition and target["key"] == winner["key"]:
            risk_bit = (f" In 600 randomized simulations, it still beats {name(baseline['key'])} "
                        f"{risk['positive']*100:.0f}% of the time.")
        st.caption(
            f"Decision score **{winner['score']:.0f}/100**, weighing lifecycle cost ({state.weights['cost']}%), "
            f"carbon ({state.weights['carbon']}%), upfront capital ({state.weights['capital']}%) and "
            f"reliability ({state.weights['reliability']}%).{risk_bit} This is decision support, not a "
            "substitute for a site engineering survey."
        )
        with st.container(horizontal=True):
            st.metric(f"{name(winner['key'])} annual cost", L.abbreviate_kes(w["totalCostYear"]), border=True)
            st.metric("Cost per meal (LCOC)", f"KES {w_life['lcoc']:.2f}", border=True)
            st.metric("Setup cost", L.abbreviate_kes(w["setupCost"]), border=True)
            st.metric("Evidence confidence", f"{evidence[winner['key']]['score']}%", border=True,
                       help=evidence[winner["key"]]["label"])

        if len(scores) > 1:
            st.markdown("**Why it scores highest:**")
            total_weight = sum(state.weights.values()) or 1
            criteria = [("cost", "Lifecycle cost", "#2563EB"), ("carbon", "Carbon", "#0D9488"),
                        ("capital", "Upfront capital", "#B45309"), ("reliability", "Reliability", "#7C3AED")]
            fig = go.Figure()
            for ck, clabel, ccolor in criteria:
                fig.add_trace(go.Bar(
                    y=[name(s["key"]) for s in scores],
                    x=[s["parts"][ck] * state.weights[ck] / total_weight for s in scores],
                    name=clabel, orientation="h", marker_color=ccolor,
                ))
            fig.update_layout(barmode="stack", yaxis=dict(autorange="reversed"),
                               legend=dict(orientation="h", yanchor="bottom", y=1.02),
                               xaxis_title="Decision score contribution (of 100)")
            show_chart(fig, "score_breakdown", "Decision score broken down by criterion, by fuel",
                       height=max(160, 55 * len(scores)))

st.space("medium")


# ---------------------------------------------------------------------------
# Scenario context strip
# ---------------------------------------------------------------------------
with st.container(border=True):
    st.subheader("Your scenario at a glance", icon=":material/checklist:")
    students_per_pot = state.students / state.pots if state.pots > 0 else 0
    demand_factor = (max(state.students, 1) / L.BASE_STUDENTS) if state.scaleStudents else 1
    with st.container(horizontal=True):
        st.metric("Students", L.fmt(state.students), border=True,
                   help=("Direct bottom-up demand input" if state.modelMode == "engineering"
                         else (f"{demand_factor:.2f}× the {L.fmt(L.BASE_STUDENTS)}-student baseline"
                               if state.scaleStudents else "Demand scaling is off")))
        st.metric("Meals each day", L.fmt(state.meals), border=True,
                   help=f"{L.fmt(state.students*state.meals)} servings / day")
        st.metric("Cooking pots / boilers", L.fmt(state.pots), border=True,
                   help=(f"{students_per_pot:.1f} students / pot" if state.pots > 0 else "Add pots to assess capacity"))
        st.metric("School calendar", f"{L.fmt(state.schoolDays)} days", border=True,
                   help=f"{L.fmt(state.students*state.meals*state.schoolDays)} meals / year, over 3 terms")

st.space("medium")


# ---------------------------------------------------------------------------
# Source focus tabs
# ---------------------------------------------------------------------------
def source_insight_text(key, r, term_projection):
    t = TYPES[key]
    nonzero = [(v, i) for i, v in enumerate(state.inputs[key].terms) if v > 0]
    demand_factor = (max(state.students, 1) / L.BASE_STUDENTS) if state.scaleStudents else 1
    if state.modelMode == "engineering":
        return (f"The bottom-up model estimates **{L.fmt(r['usefulDemand'])} useful kWh/year**. "
                f"At {r['efficiency']*100:.0f}% efficiency, {t['name']} requires {L.fmt(r['consumptionYear'],1)} "
                f"{t['unit']}/year. The term profile follows entered seasonality, or an equal 3-term split "
                f"when no profile exists.")
    if not nonzero:
        return f"No {t['name'].lower()} consumption has been entered yet. Add term data in the sidebar to populate this view."
    peak_v, peak_i = max(nonzero, key=lambda x: x[0])
    projected_peak = term_projection[peak_i]
    return (f"At the current enrollment, **Term {peak_i+1}** has the highest projected demand at "
            f"{L.fmt(projected_peak,1)} {t['unit']}. Enrollment applies a **{demand_factor:.2f}× demand factor** "
            f"to the {L.fmt(L.BASE_STUDENTS)}-student baseline{'' if state.scaleStudents else ' (scaling is currently off)'}.")


def benchmark_note_text(key, r):
    src = SOURCES_META.get(key)
    if not src:
        return None
    pop = src["population"]
    years = f"{meta.get('startYear')}–{meta.get('endYear')}" if key == "lpg" else None
    if key == "lpg":
        return (f"Based on {src['schoolLabel']}, a {L.fmt(pop)}-student institution averaging "
                f"{L.fmt(src['avgAnnualKg'])} kg/year ({src['avgKgPerStudent']:.2f} kg/student/year) over "
                f"{years}, at an assumed KES {src['pricePerKgKes']:.0f}/kg and "
                f"{L.abbreviate_kes(src['installationCostKes'])} installation cost.")
    if key == "firewood":
        return (f"Based on {src['schoolLabel']}, a {L.fmt(pop)}-student institution consuming "
                f"~{src['avgAnnualLorries']:.0f} lorries/year ({L.fmt(src['avgAnnualKg'])} kg/year) of firewood, "
                f"derived at KES {src['pricePerKgKes']:.2f}/kg, with {L.abbreviate_kes(src['installationCostKes'])} "
                f"installation and {L.abbreviate_kes(src['maintenanceCostKes'])}/year maintenance for "
                f"{src['cookingBoilers']} cooking boilers.")
    return (f"Based on {src['schoolLabel']}, a {L.fmt(pop)}-student institution metered at "
            f"{src['dailyConsumptionKwh']:.1f} kWh/day ({L.fmt(src['annualConsumptionKwh'],0)} kWh/year), "
            f"at an assumed KES {src['tariffPerKwhKes']:.0f}/kWh tariff and "
            f"{L.abbreviate_kes(src['installationCostKes'])} installation cost.")


def trend_chart(key, term_projection, raw_terms, unit):
    sel = state.selTerm[key]
    color = FUEL[key]
    n = len(term_projection)
    x = [f"Term {i+1}" for i in range(n)]
    avg = sum(term_projection) / max(n, 1)
    y_max = max(raw_terms + term_projection + [1]) * 1.2
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=x, y=raw_terms, mode="lines", name=f"{L.fmt(L.BASE_STUDENTS)}-student baseline (what you entered)",
                              line=dict(color=NEUTRAL_LOW, dash="dash", width=2)))
    fig.add_trace(go.Scatter(x=x, y=term_projection, mode="lines+markers", name="Your scenario (scaled to your enrollment)",
                              line=dict(color=color, width=3, shape="spline"),
                              marker=dict(size=[14 if i == sel else 9 for i in range(n)], color=color,
                                          line=dict(color="white", width=2))))
    fig.add_hline(y=avg, line=dict(color=color, dash="dot", width=1.5), opacity=0.6,
                  annotation_text=f"Average {L.fmt(avg, 1 if avg < 20 else 0)} {unit}", annotation_position="top right")
    # Always start at zero: an autoscaled axis on a near-flat line (e.g. equal
    # terms at the default) zooms in on noise and makes a flat line look jagged.
    fig.update_layout(height=300, yaxis=dict(range=[0, y_max], title=f"Consumption ({unit})"),
                       xaxis_title="School term", legend=dict(orientation="h", yanchor="bottom", y=1.02))
    return fig


def lpg_history_chart():
    series = L.lpg_monthly_series(DATASET)
    if not series:
        return None
    fig = go.Figure(go.Scatter(
        x=[s["label"] for s in series], y=[s["value"] for s in series], mode="lines+markers",
        line=dict(color=FUEL["lpg"], width=2, shape="spline"), marker=dict(size=4),
    ))
    med = BENCHMARK["monthlyKg"]["median"] if BENCHMARK else None
    if med:
        fig.add_hline(y=med, line=dict(color=NEUTRAL_LOW, dash="dash", width=1.5),
                      annotation_text=f"3-year median {L.fmt(med)} kg", annotation_position="top left")
    fig.update_layout(height=280, yaxis=dict(rangemode="tozero", title="LPG consumption (kg)"),
                       xaxis_title="Month", xaxis=dict(tickangle=-60))
    return fig


with st.container(border=True):
    st.subheader("Each fuel, one at a time", icon=":material/local_fire_department:")
    st.caption("Pick a tab to see that fuel's projected consumption, cost and (for LPG) its real measured history.")

    tabs = st.tabs([name(k) for k in L.ORDER])
    for key, tab in zip(L.ORDER, tabs):
        with tab:
            r = all_results[key]
            t = TYPES[key]
            term_projection = L.projected_terms(state, key, TYPES)
            if r["enabled"]:
                st.badge("Included in your total", color="green", icon=":material/check_circle:")
            else:
                st.badge("Reference only — not in your total", color="gray", icon=":material/visibility_off:")
            st.caption(f"Consumption intensity for the current {L.fmt(state.students)}-student scenario.")

            with st.container(horizontal=True):
                st.metric("Consumption / year", f"{L.fmt(r['consumptionYear'],1)} {t['unit']}", border=True)
                st.metric("Cost / year", L.abbreviate_kes(r["totalCostYear"]), border=True)
                st.metric("Cost / student / year", f"KES {L.fmt(r['costPerStudent'],1)}", border=True)
                st.metric("Useful energy / student", f"{L.fmt(r['usefulEnergyPerStudent'],1)} kWh", border=True,
                           help="After stove/system efficiency losses - not the fuel's raw energy content.")

            st.plotly_chart(trend_chart(key, term_projection, state.inputs[key].terms, t["unit"]),
                             width='stretch', key=f"trend_{key}",
                             alt=f"{t['name']} consumption by school term, scenario vs baseline",
                             config=CHART_CONFIG, theme=None)
            st.caption("**How to read this:** the dashed grey line is the unscaled case-study rate you entered; "
                       "the solid colored line is that same shape scaled to your chosen enrollment — "
                       "the bigger dot marks the term highlighted in the sidebar.")

            insight = source_insight_text(key, r, term_projection)
            note = benchmark_note_text(key, r)
            st.markdown(insight + (f" **Case-study benchmark:** {note}" if note else ""))

            if key == "lpg":
                fig = lpg_history_chart()
                if fig is not None:
                    st.divider()
                    st.markdown(f"**Measured demand profile — {SOURCES_META['lpg']['schoolLabel']}, "
                                f"{meta.get('startYear')}–{meta.get('endYear')}**")
                    st.caption(f"Real monthly LPG deliveries, not an estimate ({evidence['lpg']['label']}). "
                               "This is the only fuel with a multi-year history in this dataset — "
                               "it directly answers research objective (i).")
                    st.plotly_chart(fig, width='stretch', key="lpg_history",
                                     alt="LPG monthly consumption, January 2023 to December 2025",
                                     config=CHART_CONFIG, theme=None)

st.space("medium")


# ===========================================================================
# Section 1 — Cost
# ===========================================================================
st.header("1. Cost", icon=":material/payments:")
st.caption("Kitchen sizing, running cost, the investment case, financing, and when each fuel pays off.")

# --- 1.1 Capacity check ------------------------------------------------
annual_meals = max(state.students * state.meals * state.schoolDays, 1)
required_pots = -(-state.students // max(state.servingsPot * state.batchesMeal, 1))  # ceil div
daily_capacity = state.pots * state.servingsPot * state.batchesMeal
gap = state.pots - required_pots
with st.container(border=True):
    if gap >= 0:
        st.subheader(f"Your kitchen has enough capacity — {state.pots} pots for {required_pots} needed",
                     icon=":material/check_circle:")
    else:
        st.subheader(f"Capacity gap: you need {abs(gap)} more pot{'s' if abs(gap) != 1 else ''}",
                     icon=":material/warning:")
    st.caption("Bottom-up service-capacity model.")
    with st.container(horizontal=True):
        st.metric("Annual meals", L.fmt(annual_meals), border=True)
        st.metric("Pots/boilers required", L.fmt(required_pots), border=True)
        st.metric("Useful demand", f"{L.fmt(annual_meals * state.usefulMeal / 1000, 1)} MWh", border=True)
    if gap >= 0:
        st.caption(f"Configured capacity can serve about {L.fmt(daily_capacity)} students per meal cycle.")
    else:
        st.caption("Increase pots, or raise batches/servings per pot, in the sidebar.")

st.space("medium")

# --- 1.2 Annual cost by fuel -------------------------------------------
with st.container(border=True):
    lo, lo_v, hi, hi_v = cheapest_and_priciest(all_list, lambda r: r["totalCostYear"])
    st.subheader(f"{name(lo['key'])} costs the least to run — {L.abbreviate_kes(lo_v)}/year",
                 icon=":material/payments:")
    st.caption("Projected annual operating cost (fuel/electricity + maintenance) at your chosen enrollment. "
               "Faded bars are reference sources not currently switched on.")
    sorted_all = sorted(all_list, key=lambda r: r["totalCostYear"])
    colors = [FUEL[r["key"]] if r["enabled"] else faded(FUEL[r["key"]]) for r in sorted_all]
    fig = go.Figure(go.Bar(
        y=[name(r["key"]) for r in sorted_all], x=[r["totalCostYear"] for r in sorted_all], orientation="h",
        marker_color=colors, text=[L.abbreviate_kes(r["totalCostYear"]) for r in sorted_all], textposition="outside",
    ))
    fig.update_layout(yaxis=dict(autorange="reversed"),
                       xaxis=dict(range=[0, max(r["totalCostYear"] for r in all_list) * 1.3]))
    show_chart(fig, "annual_cost_by_fuel", "Annual operating cost by fuel", height=200)

st.space("medium")

# --- 1.3 Cost per meal (LCOC) -------------------------------------------
with st.container(border=True):
    if available:
        sorted_av = sorted(available, key=lambda r: lifecycles[r["key"]]["lcoc"])
        cheapest_key = sorted_av[0]["key"]
        st.subheader(f"{name(cheapest_key)} is cheapest per meal — KES {lifecycles[cheapest_key]['lcoc']:.2f}",
                     icon=":material/restaurant:")
    else:
        st.subheader("Cost per meal (LCOC)", icon=":material/restaurant:")
    st.caption("Discounted lifecycle cost — equipment, replacements, fuel/electricity and maintenance — "
               "divided by every meal it will cook over the analysis period. Sorted cheapest first; "
               "the cheapest option is highlighted.")
    if available:
        values = [lifecycles[r["key"]]["lcoc"] for r in sorted_av]
        colors = [FUEL[r["key"]] if r["key"] == cheapest_key else faded(FUEL[r["key"]], 0.55) for r in sorted_av]
        fig = go.Figure(go.Bar(
            y=[name(r["key"]) for r in sorted_av], x=values, orientation="h", marker_color=colors,
            text=[f"KES {v:.2f}" for v in values], textposition="outside",
        ))
        fig.update_layout(yaxis=dict(autorange="reversed"), xaxis=dict(range=[0, max(values) * 1.3]))
        show_chart(fig, "lcoc_chart", "Levelized cost of cooking per meal, by fuel, cheapest first", height=max(140, 60 * len(available)))
        if len(available) > 1:
            lo, lo_v, hi, hi_v = cheapest_and_priciest(available, lambda r: lifecycles[r["key"]]["lcoc"])
            diff = pct_more(hi_v, lo_v)
            if diff is not None:
                st.caption(f"{name(hi['key'])} costs {diff:.0f}% more per meal than {name(lo['key'])}.")
    else:
        st.caption("Add a price or setup cost to at least one source to calculate this.")
    st.caption(f"Discount rate: {state.discountRate*100:.1f}% over {state.analysisYears} years.")

st.space("medium")

# --- 1.4 Investment & financing (fixed baseline consistency) ------------
with st.container(border=True):
    st.subheader("Investment case vs firewood", icon=":material/request_quote:")
    st.caption(
        "Capital, fuel/electricity and O&M compared on one consistent basis (research objective iii): "
        "firewood's own setup is treated as already paid for (the biomass baseline you'd be switching "
        "away from), so **investment** below is each option's own setup cost *minus* firewood's — "
        "negative means that option needs less capital than firewood as well as costing less to run, "
        "so it pays back immediately. NPV, payback and IRR all use this same baseline."
    )
    if available:
        rows = []
        for r in available:
            life = lifecycles[r["key"]]
            savings = baseline["totalCostYear"] - r["totalCostYear"]
            investment = r["setupCost"] - baseline["setupCost"]
            npv = lifecycles[baseline["key"]]["pvCost"] - life["pvCost"]
            if investment <= 0 and savings > 0:
                payback_label, irr_label = "Immediate", "Immediate"
            elif investment > 0 and savings > 0:
                payback = investment / savings
                irr = L.estimate_irr(investment, savings, state.analysisYears)
                payback_label = f"{payback:.1f}y"
                irr_label = f"{irr*100:.0f}%" if irr is not None else "—"
            else:
                payback_label = irr_label = "—"
            rows.append({
                "key": r["key"], "npv": npv,
                "row": {
                    "Source": name(r["key"]),
                    "Setup (capital)": f"KES {L.fmt(r['setupCost'])}",
                    "Fuel/electricity cost": f"KES {L.fmt(r['fuelCostYear'])}/yr",
                    "O&M cost": f"KES {L.fmt(r['maintYear'])}/yr",
                    "Investment vs firewood": f"KES {L.fmt(investment)}",
                    "NPV vs firewood": L.abbreviate_kes(npv).replace("KES ", ""),
                    "Monthly loan pmt*": L.abbreviate_kes(L.monthly_payment(state, max(investment, 0))).replace("KES ", ""),
                    "Payback": payback_label,
                    "IRR": irr_label,
                },
            })
        st.table([r["row"] for r in rows])
        st.caption(f"*Monthly payment uses the sidebar's flat {state.loanRate*100:.1f}% planning rate over "
                   f"{state.loanYears} years on the investment above — the Kenyan bank comparison further "
                   "down uses each bank's own published rate instead.")
        best = max(rows, key=lambda r: r["npv"])
        if best["npv"] > 0:
            st.caption(f"**{name(best['key'])}** has the best net present value versus firewood — about "
                       f"{L.abbreviate_kes(best['npv'])} over {state.analysisYears} years.")
    else:
        st.caption("Configure source costs to populate this table.")

st.space("medium")

# --- 1.5 Cost breakdown: one shared-axis stacked chart ------------------
with st.container(border=True):
    st.subheader("Cost breakdown: fuel/electricity vs maintenance", icon=":material/donut_small:")
    st.caption("Each enabled fuel's annual cost split into fuel/electricity and maintenance, on one shared scale.")
    priced_enabled = [r for r in all_list if r["enabled"] and r["hasInput"]]
    if not priced_enabled:
        st.caption("Switch on a source with consumption entered to see its cost composition.")
    else:
        fig = go.Figure()
        for i, r in enumerate(priced_enabled):
            fig.add_trace(go.Bar(y=[name(r["key"])], x=[r["fuelCostYear"]], orientation="h",
                                  name="Fuel / electricity", legendgroup="fuel", showlegend=(i == 0),
                                  marker_color=FUEL[r["key"]],
                                  text=f"KES {L.fmt(r['fuelCostYear'])}", textposition="inside"))
            fig.add_trace(go.Bar(y=[name(r["key"])], x=[r["maintYear"]], orientation="h",
                                  name="Maintenance", legendgroup="maint", showlegend=(i == 0),
                                  marker_color=NEUTRAL_LOW,
                                  text=(f"KES {L.fmt(r['maintYear'])}" if r["maintYear"] > 0 else ""), textposition="inside"))
        fig.update_layout(barmode="stack", legend=dict(orientation="h", yanchor="bottom", y=1.02))
        show_chart(fig, "cost_breakdown", "Cost breakdown by fuel, fuel/electricity vs maintenance, shared scale",
                   height=max(140, 70 * len(priced_enabled)))
        for r in priced_enabled:
            if r["maintYear"] > 0:
                pct = r["maintYear"] / r["totalCostYear"] * 100 if r["totalCostYear"] else 0
                st.caption(f"Maintenance is {pct:.0f}% of {name(r['key'])}'s annual cost.")

st.space("medium")

# --- 1.6 Bank financing ---------------------------------------------------
with st.container(border=True):
    amount = max(state.bankLoanAmount, 0)
    ranked = sorted(
        [{**bank, **L.bank_loan_payment(amount, bank["rate"])} for bank in L.BANK_FINANCE_RATES],
        key=lambda b: b["total"],
    )
    best, highest = ranked[0], ranked[-1]
    st.subheader(f"{best['name']} offers the cheapest loan for this amount", icon=":material/account_balance:")
    st.caption(f"Indicative five-year reducing-balance estimates for borrowing {L.abbreviate_kes(amount)} "
               "(set in the sidebar - defaults to LPG's setup cost).")
    with st.container(horizontal=True):
        st.metric("Loan principal", L.abbreviate_kes(amount), border=True)
        st.metric("Lowest modeled total", L.abbreviate_kes(best["total"]), border=True, help=best["name"])
        st.metric("5-year saving vs the priciest bank", L.abbreviate_kes(highest["total"] - best["total"]), border=True)
    st.table([{
        "Rank": i + 1, "Bank": bank["name"] + (" · lowest" if i == 0 else ""),
        "Annual rate": f"{bank['rate']*100:.2f}%", "Monthly payment": f"KES {L.fmt(bank['monthly'])}",
        "Total paid (5y)": f"KES {L.fmt(bank['total'])}", "Total interest": f"KES {L.fmt(bank['interest'])}",
    } for i, bank in enumerate(ranked)])
    st.caption(f"**Bottom line:** borrowing KES {L.fmt(amount)} from **{best['name']}** costs the least overall "
               f"— KES {L.fmt(highest['total'] - best['total'])} less than the priciest bank over 5 years.")
    st.caption("Estimates use 60 equal monthly payments and nominal annual rates on a reducing balance. KCB (17%) and "
               "Equity (16%) are user-specified planning rates. Absa, NCBA and Co-operative Bank use June 2026 "
               "bank-level average lending rates reported from CBK data. Actual offers depend on product, security "
               "and borrower risk; fees, insurance, taxes and rate changes are excluded.")

st.space("medium")

# --- 1.7 Cumulative cost / break-even -----------------------------------
def describe_pair(a, b, crossing, horizon):
    """Plain-English summary for one pair of cumulative-cost lines: whether they
    cross within the horizon, and who's ahead — at the crossing, or at the end."""
    if crossing is not None:
        upfront_cheaper = a if a["values"][0] <= b["values"][0] else b
        later_cheaper = b if upfront_cheaper is a else a
        return (f"{upfront_cheaper['label']} is cheaper up front, but {later_cheaper['label']} "
                f"becomes the cheaper option after Year {crossing['year']:.1f}.")
    lower = a if a["values"][-1] <= b["values"][-1] else b
    higher = b if lower is a else a
    diff = pct_more(higher["values"][-1], lower["values"][-1])
    extra = f" — {higher['label']} costs {diff:.0f}% more over that time" if diff is not None else ""
    return f"{lower['label']} stays cheaper than {higher['label']} for the entire {horizon}-year horizon{extra}; they never cross."


with st.container(border=True):
    payback_enabled = [r for r in all_list if r["enabled"] and r["hasInput"]]
    if len(payback_enabled) < 2:
        st.subheader("Cumulative cost over time", icon=":material/show_chart:")
        st.caption(f'Research question: "{OBJECTIVES.get("researchQuestion", "")}"')
        st.info("Switch on at least two sources (with consumption entered) to compare cumulative cost and "
                "find the break-even point.", icon=":material/info:")
    else:
        years, series, crossings = L.payback_series(state, payback_enabled, TYPES)
        electric_crossings = [c for c in crossings if "Electric" in (c["a"], c["b"])]
        if len(payback_enabled) == 2:
            # Exactly one pair on the chart: headline that specific finding.
            s_a, s_b = series
            if crossings:
                c = crossings[0]
                upfront = s_a if s_a["values"][0] <= s_b["values"][0] else s_b
                later = s_b if upfront is s_a else s_a
                title = f"{later['label']} overtakes {upfront['label']} after Year {c['year']:.1f}"
            else:
                lower = s_a if s_a["values"][-1] <= s_b["values"][-1] else s_b
                higher = s_b if lower is s_a else s_a
                title = f"{lower['label']} stays cheaper than {higher['label']} for all {state.horizon} years"
        elif electric_crossings:
            c = electric_crossings[0]
            other = c["b"] if c["a"] == "Electric" else c["a"]
            title = f"Electric becomes cheaper than {other} after Year {c['year']:.1f}"
        elif any(r["key"] == "electric" for r in payback_enabled):
            title = f"Electric never catches up within {state.horizon} years"
        else:
            title = "Cumulative cost over time"
        st.subheader(title, icon=":material/show_chart:")
        st.caption(f'Research question: "{OBJECTIVES.get("researchQuestion", "")}" — setup cost + (annual '
                   "cost × years) per fuel; where lines cross, the fuel that was cheaper up front becomes "
                   "the pricier one from then on.")
        fig = go.Figure()
        for s in series:
            fig.add_trace(go.Scatter(x=years, y=s["values"], mode="lines", showlegend=False,
                                      line=dict(color=FUEL[s["key"]], width=3, shape="spline")))
            fig.add_annotation(x=years[-1], y=s["values"][-1], text=f" {s['label']}", showarrow=False,
                                xanchor="left", font=dict(color=FUEL[s["key"]], size=13))
        for c in crossings:
            fig.add_vline(x=c["year"], line=dict(color=NEUTRAL_HIGH, dash="dash", width=1.5),
                          annotation_text=f"Year {c['year']:.1f}")
        fig.update_layout(height=340, margin=dict(r=90), xaxis_title="Time (years)", yaxis_title="Cumulative cost (KES)")
        show_chart(fig, "payback_chart", "Cumulative cost over time by fuel, with break-even crossings marked")

        by_key = {s["key"]: s for s in series}
        pair_keys = [(series[i]["key"], series[j]["key"]) for i in range(len(series)) for j in range(i + 1, len(series))]
        crossing_by_pair = {frozenset((c["a"], c["b"])): c for c in crossings}
        for ka, kb in pair_keys:
            a, b = by_key[ka], by_key[kb]
            crossing = crossing_by_pair.get(frozenset((a["label"], b["label"])))
            with st.container(border=True):
                st.markdown(f":material/compare_arrows: {describe_pair(a, b, crossing, state.horizon)}")

        if not any("electric" in (ka, kb) for ka, kb in pair_keys):
            st.caption("Switch on Electric alongside another source to see where, if ever, it pays off.")

st.space("large")


# ===========================================================================
# Section 2 — Risk
# ===========================================================================
st.header("2. Risk", icon=":material/warning:")
st.caption("What would have to change for this recommendation to flip, and how reliable the underlying data is.")

# --- 2.1 Sensitivity (floating tornado, sorted, base reference line) ----
with st.container(border=True):
    if has_transition:
        top = sensitivity[0]
        st.subheader(f"{top['label']} matters most to this decision", icon=":material/tune:")
        st.caption(
            f"Comparing **{name(baseline['key'])} → {name(target['key'])}**. Each bar shows how far net "
            f"present value swings if that one assumption moves ±20% (efficiency ±10%) from today's value — "
            f"KES {L.compact_num(base_npv)} (dashed line). Sorted by impact, biggest at top."
        )
        deltas_low = [x["low"] - base_npv for x in sensitivity]
        deltas_high = [x["high"] - base_npv for x in sensitivity]
        labels = [x["label"] for x in sensitivity]
        fig = go.Figure()
        fig.add_trace(go.Bar(y=labels, x=deltas_low, base=base_npv, orientation="h", name="20% lower",
                              marker_color=NEUTRAL_LOW,
                              text=[f"{'+' if d>=0 else ''}{L.compact_num(d)}" for d in deltas_low], textposition="outside"))
        fig.add_trace(go.Bar(y=labels, x=deltas_high, base=base_npv, orientation="h", name="20% higher",
                              marker_color=NEUTRAL_HIGH,
                              text=[f"{'+' if d>=0 else ''}{L.compact_num(d)}" for d in deltas_high], textposition="outside"))
        fig.add_vline(x=base_npv, line=dict(color="#1F2328", dash="dash", width=1.5),
                      annotation_text=f"Base case: KES {L.compact_num(base_npv)}")
        fig.update_layout(barmode="overlay", yaxis=dict(autorange="reversed"),
                           legend=dict(orientation="h", yanchor="bottom", y=1.02))
        show_chart(fig, "sensitivity_chart", "Tornado chart: sensitivity of transition NPV to key assumptions",
                   height=max(240, 60 * len(sensitivity)))
    else:
        st.subheader("What could change the recommendation?", icon=":material/tune:")
        st.caption("Switch on an alternative to firewood to test transition sensitivity.")

st.space("medium")

# --- 2.2 Monte Carlo (real axis, zero line, median/P10/P90) -------------
with st.container(border=True):
    if has_transition:
        st.subheader(f"{name(target['key'])} wins in {risk['positive']*100:.0f}% of simulations",
                     icon=":material/casino:")
        st.caption(f"600 simulations randomizing fuel prices (±15%), demand (±8%) and target setup cost (±10%) "
                   f"for the {name(baseline['key'])} → {name(target['key'])} transition. Bars left of the "
                   "break-even line are scenarios where the switch loses money.")
        with st.container(horizontal=True):
            st.metric("Still ahead in simulations", f"{risk['positive']*100:.0f}%", border=True)
            st.metric("Typical (median) savings", L.abbreviate_kes(risk["median"]), border=True)
            st.metric("Pessimistic case (P10)", L.abbreviate_kes(risk["p10"]), border=True)
            st.metric("Optimistic case (P90)", L.abbreviate_kes(risk["p90"]), border=True)
        vmin, vmax = min(risk["values"]), max(risk["values"])
        bins = 24
        edges = [vmin + (vmax - vmin) * i / bins for i in range(bins + 1)]
        centers = [(edges[i] + edges[i + 1]) / 2 for i in range(bins)]
        bar_colors = [BAD if c < 0 else GOOD for c in centers]
        fig = go.Figure(go.Bar(x=centers, y=risk["counts"], marker_color=bar_colors,
                                width=(vmax - vmin) / bins * 0.95))
        fig.add_vline(x=0, line=dict(color="#1F2328", width=2), annotation_text="Break-even", annotation_position="top")
        fig.add_vline(x=risk["median"], line=dict(color=NEUTRAL_HIGH, dash="dot", width=1.5),
                      annotation_text=f"Median {L.compact_num(risk['median'])}", annotation_position="bottom")
        fig.add_vline(x=risk["p10"], line=dict(color=NEUTRAL_LOW, dash="dot", width=1),
                      annotation_text=f"P10 {L.compact_num(risk['p10'])}", annotation_position="bottom left")
        fig.add_vline(x=risk["p90"], line=dict(color=NEUTRAL_LOW, dash="dot", width=1),
                      annotation_text=f"P90 {L.compact_num(risk['p90'])}", annotation_position="bottom right")
        tickvals = [vmin + (vmax - vmin) * i / 4 for i in range(5)]
        fig.update_layout(height=280, xaxis=dict(tickvals=tickvals, ticktext=[L.compact_num(v) for v in tickvals],
                                                  title="Simulated savings (KES)"),
                           yaxis_title="Simulations")
        show_chart(fig, "risk_chart", "Histogram of simulated transition net present value, with break-even and percentile lines")
    else:
        st.subheader("How risky is switching, if assumptions are wrong?", icon=":material/casino:")
        st.caption("Switch on a transition alternative to run the risk simulation.")

st.space("medium")

# --- 2.3 Evidence confidence --------------------------------------------
with st.container(border=True):
    st.subheader("How solid is this data?", icon=":material/verified:")
    st.caption("This dataset is one real case-study institution per technology, not a multi-site benchmark, "
               "so confidence varies by how the number was captured.")
    for key in L.ORDER:
        c = evidence[key]
        cc1, cc2 = st.columns([1, 3], vertical_alignment="center")
        cc1.markdown(f"**{name(key)}** — {c['score']}%")
        with cc2:
            st.progress(c["score"] / 100)
        st.caption(c["label"])

st.space("large")


# ===========================================================================
# Section 3 — Climate
# ===========================================================================
st.header("3. Climate", icon=":material/eco:")
with st.container(border=True):
    lo, lo_v, hi, hi_v = cheapest_and_priciest(all_list, lambda r: r["co2Year"])
    ratio = (hi_v / lo_v) if lo_v > 0 else None
    headline = f"{name(lo['key'])} produces the least CO2"
    if ratio and ratio >= 1.5:
        headline += f" — {ratio:.0f}x less than {name(hi['key'])}"
    st.subheader(headline, icon=":material/eco:")
    st.caption("Greenhouse-gas emissions per year at your chosen enrollment (research objective iv).")
    sorted_all = sorted(all_list, key=lambda r: r["co2Year"])
    fig = go.Figure(go.Bar(
        y=[name(r["key"]) for r in sorted_all], x=[r["co2Year"] for r in sorted_all], orientation="h",
        marker_color=[FUEL[r["key"]] if r["enabled"] else faded(FUEL[r["key"]]) for r in sorted_all],
        text=[(f"{L.compact_num(r['co2Year'])} kg" if r["co2Year"] > 0 else "0 kg") for r in sorted_all],
        textposition="outside",
    ))
    fig.update_layout(yaxis=dict(autorange="reversed"),
                       xaxis=dict(range=[0, max(r["co2Year"] for r in all_list) * 1.3]))
    show_chart(fig, "carbon_chart", "Carbon emissions by fuel, cleanest first", height=220)
    st.caption("Electric uses Kenya's grid emission factor (~0.317 kg CO2/kWh, UNFCCC CDM standardized "
               "baseline) rather than assuming zero emissions — published figures for Kenya's grid vary "
               "roughly 0.06–0.32 kg CO2/kWh by methodology and year, so edit it under Technology "
               "assumptions if you have a more current grid-mix estimate.")

st.space("large")


# ---------------------------------------------------------------------------
# Decision brief export
# ---------------------------------------------------------------------------
def pdf_safe(text):
    """fpdf2's core fonts only support Latin-1, so swap the few Unicode
    characters this report uses for plain-ASCII equivalents."""
    text = unicodedata.normalize("NFKC", str(text))
    replacements = {
        "–": "-", "—": "-", "·": "-", "₂": "2", "→": "->",
        "’": "'", "‘": "'", "“": '"', "”": '"', "×": "x",
    }
    for src, dst in replacements.items():
        text = text.replace(src, dst)
    return text.encode("latin-1", "replace").decode("latin-1")


def build_decision_report_pdf():
    pdf = FPDF()
    pdf.set_auto_page_break(auto=True, margin=15)
    pdf.add_page()

    def heading(text):
        pdf.set_font("Helvetica", "B", 13)
        pdf.ln(3)
        pdf.cell(0, 8, pdf_safe(text), new_x="LMARGIN", new_y="NEXT")
        pdf.set_font("Helvetica", "", 10)

    def para(text):
        pdf.multi_cell(0, 6, pdf_safe(text), new_x="LMARGIN", new_y="NEXT")

    def bullet(text):
        pdf.multi_cell(0, 6, pdf_safe(f"- {text}"), new_x="LMARGIN", new_y="NEXT")

    pdf.set_font("Helvetica", "B", 16)
    pdf.cell(0, 10, pdf_safe("Institutional Kitchen Energy Decision Brief"), new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("Helvetica", "", 9)
    pdf.set_text_color(110, 110, 110)
    pdf.cell(0, 6, pdf_safe(f"Generated: {datetime.now():%Y-%m-%d %H:%M}"), new_x="LMARGIN", new_y="NEXT")
    pdf.set_text_color(0, 0, 0)

    heading("Research objectives")
    para(f"General objective: {OBJECTIVES.get('generalObjective', '')}")
    for i, obj in enumerate(OBJECTIVES.get("specificObjectives", []), 1):
        para(f"{i}. {obj}")

    heading("Institution scenario")
    bullet(f"Students: {L.fmt(state.students)}")
    bullet(f"Meals per day: {state.meals}")
    bullet(f"School days per year: {state.schoolDays}")
    bullet(f"Cooking pots/boilers: {state.pots}")
    bullet(f"Methodology: {'Bottom-up engineering model' if state.modelMode=='engineering' else 'Empirical baseline scaling'}")
    bullet(f"Analysis period: {state.analysisYears} years")
    bullet(f"Discount rate: {state.discountRate*100:.1f}%")
    bullet(f"Loan terms: {state.loanRate*100:.1f}% for {state.loanYears} years")

    heading("Recommendation")
    para(f"{name(winner['key'])} ranks highest with a decision score of {winner['score']:.1f}/100."
         if winner else "No recommendation: configure at least one priced source.")

    heading("Technology results")
    with pdf.table(col_widths=(16, 18, 18, 16, 16, 16, 18), text_align="RIGHT",
                   headings_style=FontFace(emphasis="BOLD", size_pt=9), line_height=6) as table:
        header = table.row()
        for col in ["Source", "Consumption", "Annual cost", "Useful energy", "Carbon", "LCOC", "Confidence"]:
            header.cell(col)
        for r in all_list:
            life, conf = lifecycles[r["key"]], evidence[r["key"]]
            row = table.row()
            row.cell(pdf_safe(name(r["key"])), align="LEFT")
            row.cell(pdf_safe(f"{L.fmt(r['consumptionYear'],1)} {TYPES[r['key']]['unit']}"))
            row.cell(pdf_safe(f"KES {L.fmt(r['totalCostYear'])}"))
            row.cell(pdf_safe(f"{L.fmt(r['usefulEnergyYear'])} kWh"))
            row.cell(pdf_safe(f"{L.fmt(r['co2Year'])} kg"))
            row.cell(pdf_safe(f"KES {life['lcoc']:.2f}"))
            row.cell(f"{conf['score']}%")

    bank_rows = sorted(
        [{**bank, **L.bank_loan_payment(state.bankLoanAmount, bank["rate"])} for bank in L.BANK_FINANCE_RATES],
        key=lambda b: b["total"],
    )
    heading("Five-year Kenyan bank financing comparison")
    para(f"Loan amount: KES {L.fmt(state.bankLoanAmount)}")
    with pdf.table(col_widths=(10, 36, 20, 24, 24, 24), text_align="RIGHT",
                   headings_style=FontFace(emphasis="BOLD", size_pt=9), line_height=6) as table:
        header = table.row()
        for col in ["Rank", "Bank", "Rate", "Monthly", "Total paid", "Interest"]:
            header.cell(col)
        for i, bank in enumerate(bank_rows):
            row = table.row()
            row.cell(str(i + 1))
            row.cell(pdf_safe(bank["name"]), align="LEFT")
            row.cell(f"{bank['rate']*100:.2f}%")
            row.cell(pdf_safe(f"KES {L.fmt(bank['monthly'])}"))
            row.cell(pdf_safe(f"KES {L.fmt(bank['total'])}"))
            row.cell(pdf_safe(f"KES {L.fmt(bank['interest'])}"))

    heading("Model assumptions and limitations")
    bullet(f"Useful cooking energy: {state.usefulMeal} kWh per meal.")
    bullet(f"Stove efficiencies: LPG {state.efficiency['lpg']*100:.0f}%, Firewood {state.efficiency['firewood']*100:.0f}%, "
           f"Electric {state.efficiency['electric']*100:.0f}%.")
    bullet("Each technology is represented by ONE real case-study institution (not a multi-site benchmark): "
           f"LPG from {SOURCES_META.get('lpg',{}).get('schoolLabel','School A')} "
           f"({meta.get('startYear')}-{meta.get('endYear')}, {L.fmt(state.students)}-student normalized), "
           f"firewood from {SOURCES_META.get('firewood',{}).get('schoolLabel','School B')} (annualized lorry "
           "deliveries), electric from "
           f"{SOURCES_META.get('electric',{}).get('schoolLabel','School C')} (metered snapshot, 200 students, "
           "scaled to the chosen enrollment).")
    bullet("Electric's emission factor uses Kenya's UNFCCC CDM standardized baseline grid combined margin "
           "(~0.317 kg CO2/kWh) - published Kenya grid figures vary by methodology and year.")
    bullet("LPG's maintenance cost (KES 15,000/year) is a planning placeholder, not from the source data, "
           "which reported none.")
    bullet("Reliability scores, uncertainty ranges and engineering defaults are editable planning assumptions.")
    bullet("Bank loan estimates assume 60 equal monthly reducing-balance payments and exclude fees, insurance, "
           "taxes and future rate changes.")
    bullet("KCB and Equity rates are user-specified. Other bank rates are indicative June 2026 averages "
           "reported from CBK data; actual offers are borrower- and product-specific.")
    bullet("A site engineering survey, supplier quotations and financing approval are required before investment.")

    return bytes(pdf.output())


with st.container(border=True):
    st.subheader("Decision brief", icon=":material/description:")
    st.caption("Export the current assumptions, calculations, recommendation and limitations as a shareable document.")
    st.download_button(
        "Download report (PDF)", data=build_decision_report_pdf(), icon=":material/download:",
        file_name=f"kitchen-energy-decision-brief-{datetime.now():%Y-%m-%d}.pdf", mime="application/pdf",
    )

    with st.expander("Assumptions & sources", icon=":material/menu_book:"):
        st.markdown(f"""
- **LPG** — {TYPES['lpg']['lhv']} kWh/kg (LHV), {TYPES['lpg']['ef']} kg CO₂/kg (IPCC default).
- **Firewood** — {TYPES['firewood']['lhv']:.2f} kWh/kg (15.6 MJ/kg, IPCC) and {TYPES['firewood']['ef']:.3f} kg CO₂/kg
  (IPCC 112,000 kg/TJ).
- **Electric** — {TYPES['electric']['ef']:.3f} kg CO₂/kWh (Kenya grid, UNFCCC CDM standardized baseline
  combined margin) — not zero; published Kenya grid figures vary roughly 0.06-0.32 kg CO2/kWh by
  methodology and year, so treat this as a planning estimate, editable under Technology assumptions.
- "Useful energy" is the fuel's energy content *after* stove/system efficiency losses — not raw fuel
  energy content, which would overstate low-efficiency sources like open-fire firewood.
- Cost / meal = total annual cost ÷ (students × meals/day × school days/year).
- Bottom-up demand = annual meals × useful kWh/meal. Source consumption = useful demand ÷ (fuel LHV × stove efficiency).
- LCOC discounts capital, replacements, fuel/electricity and maintenance over the analysis period, divided by discounted meals served.
- The investment case treats firewood's own setup cost as already paid for (the baseline you'd be switching away from): NPV, payback and IRR all compare against firewood on this same consistent basis.
- Monte Carlo uses 600 reproducible planning simulations with fuel-price, demand and setup-cost variation. Ranges are assumptions until observed uncertainty data is available.
- Decision ranking normalizes lifecycle cost, carbon, capital and provisional reliability scores using the editable weights.
- Outlier flag appears when a term is <40% or >250% of that source's median non-zero term — a nudge to check for a data-entry slip or a closure, not a hard rule.
- Pot requirement = students ÷ (servings per pot batch × batches per meal), rounded up. A site survey is still required for equipment specification.
- This school calendar uses **3 terms/year** (not 4) — matching the dissertation's stated institutional calendar.
""")
    st.caption("Source: dissertation case-study data (Dissertation data 1.xlsx) · one real institution per technology.")
