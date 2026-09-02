# Institutional Kitchen Energy Decision Report

**Planning basis:** 1,500 students, 3 meals per day, 190 school days per year

**Analysis period:** 10 years at a 10% discount rate

**Data period:** 2023–2025
**Technologies assessed:** LPG, firewood, and solar/electric cooking

## Executive summary

The dashboard ranks **solar/electric first with a decision score of 76.9/100**, ahead of firewood (50.1) and LPG (28.1). Under the dashboard's default empirical-scaling assumptions, solar/electric has the lowest annual cost, lowest levelized cost of cooking (LCOC), zero direct operating emissions, a 1.1-year simple payback against firewood, and a positive transition NPV in all 600 modeled risk simulations.

This result is **provisional and not yet suitable for an investment decision**. The observed solar/electric benchmark scales to only **709.5 kWh/year**, while the dashboard's bottom-up service model estimates **213,750 kWh/year of useful cooking energy**. At the assumed 80% electric cooking efficiency, approximately **267,188 kWh/year of electricity** would be required for full meal service—about **377 times** the empirical default. The solar observations therefore appear to represent a limited load, partial cooking service, or a different measurement boundary rather than a full substitute for the modeled institutional kitchen.

The recommended course is a **stage-gated solar/electric pilot with LPG backup**, preceded by a site energy audit and load study. Firewood should remain the financial baseline during validation, but should not be treated as the preferred long-term solution because of its high direct emissions and lower operational-reliability score. A full transition should proceed only after metered pilot data confirms kitchen-wide demand, system capacity, operating cost, uptime, and meal-service performance.

## 1. Scope and methodology

The dashboard combines observed institutional benchmarks with planning assumptions. Its default view uses empirical baseline scaling to normalize consumption to 1,500 students. Financial analysis includes capital, replacement, fuel, and maintenance costs discounted over 10 years. The decision score weights:

- Lifecycle cost: 40%
- Carbon emissions: 25%
- Upfront capital: 20%
- Operational reliability: 15%

The default scenario assumes four pots, 250 servings per pot, one batch per meal, 0.25 kWh of useful cooking energy per meal, and three meals per student per school day. Fuel and technology assumptions are:

| Input | LPG | Firewood | Solar/electric |
|---|---:|---:|---:|
| Energy content / conversion basis | 12.8 kWh/kg | 4.0 kWh/kg | 1.0 kWh/kWh |
| Direct emissions factor | 3.00 kg CO2/kg | 1.75 kg CO2/kg | 0 kg CO2/kWh* |
| Assumed efficiency | 55% | 20% | 80% |
| Asset life | 10 years | 5 years | 15 years |
| Unit price | KES 180/kg | KES 20/kg | KES 30/kWh |
| Default setup cost | KES 1.76m | KES 0.20m | KES 1.65m |

\*Zero emissions applies only where electricity is supplied by solar generation; it does not apply automatically to grid electricity or backup generation.

No recurring maintenance cost is included in the default scenario. Loan calculations assume 12% annual interest over five years.

## 2. Demand and kitchen capacity

The institution serves an estimated **855,000 meals per year**. At 0.25 kWh of useful energy per meal, modeled useful cooking demand is **213.75 MWh/year**.

Six pots are required to serve 1,500 students in one meal cycle at 250 servings per pot. The configured four pots provide capacity for only 1,000 students per cycle, leaving a **two-pot capacity gap**. This could be resolved by adding at least two pots, increasing batch frequency, increasing verified servings per pot, or combining these measures without compromising meal schedules or food quality.

## 3. Default empirical-scaling results

| Result | LPG | Firewood | Solar/electric |
|---|---:|---:|---:|
| Annual consumption | 16,837.2 kg | 78,750 kg | 709.5 kWh |
| Annual operating cost | KES 3,030,696 | KES 1,575,000 | KES 21,285 |
| Cost per student/year | KES 2,020 | KES 1,050 | KES 14 |
| Cost per meal | KES 3.54 | KES 1.84 | KES 0.02 |
| Input energy | 215.52 MWh | 315.00 MWh | 0.71 MWh |
| Direct operating emissions | 50.51 tCO2/year | 137.81 tCO2/year | 0 tCO2/year* |
| 10-year present-value cost | KES 20.38m | KES 10.00m | KES 1.78m |
| LCOC | KES 3.88/meal | KES 1.90/meal | KES 0.34/meal |
| NPV versus firewood | **–KES 10.38m** | KES 0 | **+KES 8.22m** |
| Simple payback versus firewood | None | Baseline | **1.1 years** |
| Estimated IRR versus firewood | None | Baseline | **94%** |
| Five-year loan payment | KES 39,150/month | KES 4,449/month | KES 36,703/month |

\*Subject to the electricity-source qualification above.

Under these inputs, solar/electric reduces annual operating cost by approximately **KES 1.55m (98.6%)** against firewood and avoids **137.8 tCO2/year** of direct emissions. Against LPG, it reduces annual operating cost by approximately **KES 3.01m (99.3%)** and avoids **50.5 tCO2/year**.

## 4. Multi-criteria decision result

| Rank | Technology | Decision score | Interpretation |
|---:|---|---:|---|
| 1 | Solar/electric | **76.9/100** | Best modeled cost and carbon result; capital and evidence limitations remain |
| 2 | Firewood | **50.1/100** | Low modeled capital and moderate cost, but worst carbon and low reliability |
| 3 | LPG | **28.1/100** | Strongest reliability assumption and evidence base, but highest default lifecycle cost |

Solar/electric receives full normalized scores for cost and carbon, but only 7.05/100 on relative upfront capital because its setup cost is close to the highest observed option. Firewood benefits from the lowest setup cost at KES 200,000, while LPG benefits from the highest provisional reliability score (82/100).

## 5. Financial sensitivity and risk

For a firewood-to-solar/electric transition, the default NPV remains positive across every dashboard sensitivity case:

| Sensitivity variable | Low-assumption NPV | High-assumption NPV |
|---|---:|---:|
| Institutional demand (–20% / +20%) | KES 6.31m | KES 10.13m |
| Firewood price (–20% / +20%) | KES 6.29m | KES 10.16m |
| Discount rate (8% / 12%) | KES 9.11m | KES 7.44m |
| Solar setup cost (–20% / +20%) | KES 8.55m | KES 7.89m |
| Solar/electric tariff (–20% / +20%) | KES 8.25m | KES 8.19m |

The 600-run deterministic Monte Carlo analysis reports:

- Probability of positive NPV: **100%**
- Median NPV: **KES 8.16m**
- P10 downside: **KES 6.11m**
- P90 upside: **KES 10.56m**

These risk results vary fuel prices, demand, and setup cost around the empirical default. They do **not** test the much larger uncertainty over whether 709.5 kWh/year represents full cooking demand. Consequently, the 100% positive-NPV result should not be interpreted as a 100% probability that a full solar/electric kitchen investment will be financially successful.

## 6. Benchmark findings

### LPG

The LPG benchmark contains five schools and is the strongest evidence set. Across the five-school cohort, total recorded consumption fell from **78,068 kg in 2023** to **71,971 kg in 2024** (–7.8%), then recovered to **74,501 kg in 2025** (+3.5%), remaining 4.6% below 2023.

Average annual LPG use varies widely, from **3.68 to 18.28 kg per student**, with a median of **12.78 kg per student**. The population-weighted three-year planning value is approximately **11.22 kg per student**, which produces the dashboard's 16,837.2 kg/year default for 1,500 students. The resulting KES 2,020 per student per year is about 12% below the measured-school median of KES 2,300.

Monthly record completeness averages **72.8%**, ranging from 52.8% to 100%. Variation across schools may reflect different menus, boarding arrangements, term calendars, fuel mixes, kitchen equipment, or missing data and should not be attributed to stove performance alone.

### Firewood

The firewood benchmark contains only three sites. Annual consumption ranges from **21,000 to 300,000 kg**, while observed prices range from **KES 3.33 to KES 25/kg**. Only one observation includes enrollment, so the default of 52.5 kg per student per year—and therefore the 78,750 kg institutional estimate—rests on a single normalized site. This is a material evidence limitation.

### Solar/electric

The solar/electric benchmark contains three sites. Installation cost ranges from **KES 1.45m to KES 2.20m**, with a median of **KES 1.65m**, and the observed tariff is approximately KES 30/kWh. Annual measured use ranges from **236.3 to 624.4 kWh**, or **0.432 to 0.780 kWh per student**. These loads are too small to represent the dashboard's modeled full meal-service energy requirement without additional explanation.

### Evidence confidence

| Technology | Dashboard confidence | Evidence interpretation |
|---|---:|---|
| LPG | **81%** | Measured across five schools, but monthly completeness varies |
| Solar/electric | **48%** | Three observed sites; service boundary and demand comparability require validation |
| Firewood | **46%** | Three observed sites; enrollment missing for two sites |

Confidence indicates input coverage, not the probability of technical success.

## 7. Critical model validation finding

The empirical and engineering views are not energy-equivalent. The default empirical quantities imply the following shares of the 213.75 MWh/year useful-demand estimate before conversion losses are considered:

- LPG input energy: 215.52 MWh/year
- Firewood input energy: 315.00 MWh/year
- Solar/electric input energy: 0.71 MWh/year

After applying the dashboard efficiencies, LPG supplies approximately 118.5 MWh/year of useful energy, firewood 63.0 MWh/year, and solar/electric 0.57 MWh/year. None fully meets the modeled requirement, and solar/electric covers only about **0.27%**. This means the default options are not being compared on equal service output.

If all technologies are instead sized to deliver the full modeled useful demand, the indicative engineering scenario becomes:

| Engineering-sized result | LPG | Firewood | Solar/electric |
|---|---:|---:|---:|
| Required annual consumption | 30,362 kg | 267,188 kg | 267,188 kWh |
| Annual operating cost | KES 5.47m | KES 5.34m | KES 8.02m |
| Direct emissions | 91.09 tCO2 | 467.58 tCO2 | 0 tCO2* |
| Indicative LCOC | KES 6.73/meal | KES 6.31/meal | KES 9.69/meal |

This alternative reverses the default cost conclusion: solar/electric becomes the highest-cost option at the assumed KES 30/kWh tariff. It is a stress test, not a final design, because actual menus, cooking processes, equipment ratings, solar yield, storage, load diversity, and thermal losses are not yet modeled. Nevertheless, it demonstrates that **demand definition and service equivalence are the dominant unresolved issues**.

## 8. Recommendations

### Immediate decision

Adopt **solar/electric as the preferred technology for validation**, not yet as an unconditional full-scale procurement recommendation. Design the transition as a hybrid system with LPG backup until measured operating evidence confirms that electric equipment and on-site generation can meet peak and annual cooking loads reliably.

### Actions before investment approval

1. **Complete a kitchen energy audit.** Meter cooking equipment and record meal-by-meal energy, menus, batch sizes, cooking duration, peak simultaneous load, and existing fuel use for at least one representative school term.
2. **Define the service boundary.** Confirm whether the solar observations cover all cooking, selected appliances, water heating, lighting, or another partial load. Reconcile every benchmark to meals served and useful energy delivered.
3. **Resolve the capacity gap.** Validate pot sizes and throughput, then add two pot-equivalents or document a workable multi-batch service schedule.
4. **Obtain performance-based supplier proposals.** Require designs to state annual yield, peak power, battery autonomy where applicable, degradation, warranties, operations and maintenance cost, equipment replacement, backup strategy, and guaranteed meals-per-cycle capacity.
5. **Run a metered pilot.** Electrify a representative cooking process or meal line and measure kWh per meal, cost per meal, cooking time, uptime, food quality, staff acceptance, and backup-fuel use.
6. **Re-run the financial model with comparable outputs.** Compare technologies at the same number and type of meals served. Include maintenance, battery/inverter replacement, LPG storage and safety, firewood handling, financing fees, residual values, and tariff escalation.
7. **Verify emissions accounting.** Use the actual solar, grid, and backup-energy shares. Add lifecycle emissions where required and assess firewood sustainability, indoor air pollution, and black-carbon impacts separately from the dashboard's direct CO2 factor.
8. **Set approval gates.** Proceed to full deployment only if the pilot confirms safe meal-service capacity, acceptable uptime, an affordable cost per meal, and a positive NPV under a conservative demand-and-replacement scenario.

## 9. Proposed implementation pathway

| Stage | Main activities | Decision gate |
|---|---|---|
| 1. Baseline | Audit loads, fuels, menus, capacity, electrical infrastructure, and roof/ground solar potential | Comparable baseline signed off |
| 2. Design | Engineering sizing, supplier quotations, safety review, financing, and backup design | Technical and commercial design approved |
| 3. Pilot | Metered deployment on a representative cooking load for one term | Performance thresholds achieved |
| 4. Scale | Phased rollout with LPG resilience and staff training | Each phase passes acceptance testing |
| 5. Optimize | Monitor energy, cost, uptime, emissions, and service quality | Continuous improvement and maintenance plan active |

## 10. Monitoring indicators

At minimum, management should track:

- Meals served and students served per day
- kWh, LPG kg, and firewood kg per meal
- Useful cooking output or standardized cooking task per unit of energy
- Energy cost and total operating cost per meal
- Peak electrical demand and solar-generation coverage
- Battery state, cycling, degradation, and backup-energy share where applicable
- Equipment uptime, cooking delays, and missed meal-service incidents
- Direct and, where relevant, lifecycle emissions per meal
- Maintenance cost, faults, repair time, and spare-parts availability
- Staff safety incidents, indoor air quality, and user satisfaction

## 11. Limitations

- The report reflects dashboard defaults, not a site-specific engineering design.
- LPG monthly data is incomplete for four of five schools.
- Firewood normalization relies on one site with enrollment data.
- Solar/electric observations do not appear service-equivalent to full institutional cooking demand.
- Default maintenance costs are zero and may materially understate lifecycle cost.
- Reliability scores and uncertainty ranges are provisional assumptions.
- The carbon model reports direct operating emissions only and assumes solar electricity is zero-carbon.
- Simple payback and IRR use firewood as the transition baseline and do not capture all financing, tax, residual-value, or operational effects.
- Supplier quotations, electrical-infrastructure upgrades, storage sizing, safety compliance, and financing approval remain outstanding.

## Conclusion

The dashboard identifies a potentially compelling solar/electric opportunity, but its apparent financial advantage is driven by an electricity-consumption benchmark that is not comparable with full kitchen demand. The sound decision is therefore to **validate solar/electric through a metered, service-equivalent pilot and maintain LPG backup**, while improving the firewood and solar evidence base. Once full-load demand and lifecycle costs are verified, the dashboard should be re-run before capital approval.

---

**Source:** Institutional Kitchen Energy Estimator dashboard and bundled anonymized dataset (`index.html`, `data.json`). Calculations in this report reproduce the dashboard's default formulas; displayed figures may differ slightly because of rounding.
