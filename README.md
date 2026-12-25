# AxiomSpend

AxiomSpend is an executive procurement decision-support app for selecting a cost-effective portfolio of Cloud and Cyber offers. It applies budget, technology-capacity, and weighted-reliability constraints and reports the resulting portfolio, list-price savings, and solver telemetry.

## Architecture

1. `prompt_parser.py` extracts a typed procurement brief.
2. `data/market_offers.csv` provides the synthetic supplier catalog.
3. `optimizer.py` formulates and solves the exact binary MILP with PuLP/CBC.
4. `app.py` presents the executive brief, recommended portfolio, market catalog, audit details, and CSV/Markdown exports.

## Run locally

Python 3.11 is recommended. Install the pinned dependencies and start Streamlit:

```powershell
python -m pip install -r requirements.txt
python -m streamlit run app.py
```

## Cloud deployment

Deploy this repository to a Streamlit-compatible hosting service, set the application entry point to `app.py`, and install dependencies from `requirements.txt`. The optimizer runs locally in the app process and does not require credentials. If an optional language-model integration is configured later, store its `LLM_API_KEY` in the host's secret manager; do not commit secrets.
