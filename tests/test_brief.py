"""Builds the decision brief for the default scenario and for one where electric wins,
and checks that both render to exactly two A4 pages without anything overflowing."""
import json
from datetime import datetime
from pathlib import Path

import pytest

import logic as L
from report.brief import brief_filename, build_brief, build_context, make_payload, render_document

ROOT = Path(__file__).resolve().parent.parent
DATASET = json.loads((ROOT / "data.json").read_text())
TYPES = L.build_types(DATASET)
DEFAULTS = L.defaults_from_dataset(DATASET)
NOW = datetime(2026, 12, 1, 9, 30)


def default_state():
    """Mirrors app.py's init_state() defaults."""
    s = L.AppState()
    s.pots = 8
    s.bankLoanAmount = DEFAULTS["lpg"]["setup"]
    for k in L.ORDER:
        d = DEFAULTS[k]
        s.inputs[k] = L.SourceInputs(terms=list(d["terms"]), price=d["price"], maint=d["maint"], setup=d["setup"])
    return s


def payload(state):
    results = L.compute_all(state, TYPES)
    lifecycles = L.lifecycles_for_all(state, results, TYPES)
    available = L.available_results(state, [results[k] for k in L.ORDER])
    scores = L.score_options(state, available, lifecycles)
    baseline, *_ = L.select_baseline_target(results, scores)
    bench = L.compute_benchmark(DATASET)
    evidence = {k: L.evidence_score(state, DATASET, bench, k) for k in L.ORDER}
    return make_payload(state, results, lifecycles, scores, baseline["key"], evidence, TYPES,
                        DATASET["sources"], DATASET["metadata"]["objectives"], L.BANK_FINANCE_RATES,
                        L.RELIABILITY, now=NOW)


def electric_wins_state():
    s = default_state()
    s.inputs["electric"].price = 4.0      # cheap tariff
    s.inputs["electric"].setup = 1_000_000
    s.bankLoanAmount = 1_000_000
    return s


def assert_fits(doc):
    assert len(doc.pages) == 2, f"expected 2 pages, got {len(doc.pages)}"
    page_w = doc.pages[0].width
    for page in doc.pages:
        stack = [page._page_box]
        while stack:
            box = stack.pop()
            stack.extend(getattr(box, "children", []) or [])
            if hasattr(box, "position_x") and getattr(box, "width", None) is not None:
                right = box.position_x + box.margin_width() if hasattr(box, "margin_width") else 0
                assert right <= page_w + 1, f"{type(box).__name__} overflows page width"


@pytest.mark.parametrize("make_state,winner", [(default_state, "lpg"), (electric_wins_state, "electric")])
def test_brief_renders_two_pages(make_state, winner):
    results, inputs = payload(make_state())
    assert results["options"][0]["key"] == winner
    ctx = build_context(results, inputs)
    assert ctx["rec_title"].endswith(TYPES[winner]["name"])
    assert_fits(render_document(results, inputs))
    pdf = build_brief(results, inputs)
    assert pdf[:5] == b"%PDF-" and len(pdf) > 10_000


def test_narrative_follows_numbers():
    results, inputs = payload(default_state())
    ctx = build_context(results, inputs)
    top = results["options"][0]
    fire = next(o for o in results["options"] if o["key"] == "firewood")
    assert f"KES {top['lcoc']:.2f}" in " ".join(ctx["rec_sentences"])
    assert ctx["kpis"][2]["value"] == f"KES {(fire['totalCostYear'] - top['totalCostYear']) / 1e3:.0f}k"
    assert any(b["lead"].startswith("Weak data") for b in ctx["bullets"])
    assert brief_filename(inputs) == "kitchen-energy-brief_2000students_2026-12-01.pdf"
