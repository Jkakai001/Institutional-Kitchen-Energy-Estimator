# Institutional Kitchen Energy Estimator

An interactive decision-support dashboard for comparing LPG, firewood, and solar/electric cooking systems in institutional kitchens.

## Features

- Institution-specific energy and cost projections
- Bottom-up engineering and empirical scaling models
- Levelized Cost of Cooking (LCOC)
- NPV, IRR, payback, and loan repayment analysis
- Sensitivity and Monte Carlo risk analysis
- Evidence-confidence and multi-criteria decision scoring
- Downloadable decision brief

## Run locally

Serve the repository with a local HTTP server so `data.json` can be loaded:

```bash
python3 -m http.server 8000
```

Then open `http://localhost:8000`.

## Deployment

The project is a static website. Import this repository into Vercel using the **Other** framework preset with no build command or output directory.

## Data note

The bundled benchmark data contains anonymized, aggregated institutional observations. Source workbooks and research documents are intentionally excluded from the repository.
