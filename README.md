# Forward & Currency Forwards — Automated Valuation (Python + Streamlit)

A practitioner-ready Streamlit app to **price and value commodity & FX forwards** using cost-of-carry and interest-rate-parity, with **automated data fetch (Yahoo Finance)**, clean UX, verdict cards, and **PDF summaries**.

## Features
- **Commodity forwards**: `F = S₀ · e^{(r + c − y)T}`
- **FX forwards (IRP)**: `F = S₀ · e^{(r_d − r_f)T}`
- **PV of existing forwards**: `Vₜ = (Sₜ − K) · e^{−rτ}`
- **Auto-fetched spot & rates** (best-effort) via `yfinance`
- **Arrow-safe tables** (no dtype mix warnings)
- **One-click PDF summaries** (via ReportLab)
- **Cached lookups** for speed

> New in this version: **plain-English results card** and **PDF export**.  

> (See commit notes inside the README of previous version.)

## Repo structure
```
.
├── streamlit_app.py              # UI & glue
├── derivatives_valuation.py      # Pricing/valuation functions
├── requirements.txt
├── .gitignore
└── .streamlit/
    └── config.toml
```

## Quickstart (local)
```bash
# 1) Create & activate a virtual environment
python3 -m venv .venv
source .venv/bin/activate   # Windows: .venv\Scripts\activate

# 2) Install deps
pip install -r requirements.txt

# 3) Run
streamlit run streamlit_app.py
```

## Deploy to Streamlit Community Cloud
1. Push this repo to **GitHub** (see commands below).
2. Go to **share.streamlit.io**, connect your GitHub, pick the repo, set **Main file path** to `streamlit_app.py`.
3. Keep Python version at 3.11+ (any supported), and let Streamlit install from `requirements.txt`.
4. Click **Deploy**.

### GitHub push (example)
```bash
# from inside the project folder
git init
git add .
git commit -m "feat: automated forward valuation app (Streamlit)"
gh repo create forward-valuation --public --source=. --remote=origin --push
# or, if you prefer manual:
# git remote add origin https://github.com/<your_user>/forward-valuation.git
# git push -u origin main
```

> If `gh` (GitHub CLI) isn't installed, either install it or create a repo on GitHub and copy-paste the `git remote add origin ...` URL they show you.

## Configuration & notes
- **Data**: Uses `yfinance` for spot prices & treasury yields (approximation by tenor).
- **PDF Export**: Uses ReportLab. No OS-level packages required for common platforms.
- **Arrow warnings**: We coerce summary table columns to `string` to keep Streamlit/pyarrow happy.
- **Privacy**: No secrets are required. If you add any, put them in `.streamlit/secrets.toml` (ignored by Git).

## Troubleshooting
- **PyArrow dtype error**: Ensure all table cells are strings (this repo already does that).
- **`yfinance` slow or rate-limited**: Try again; caching will help afterward.
- **Streamlit Cloud build fails**: Re-run; ensure Python version is compatible and requirements install.

---

© 2025 Mudric Lab. All rights reserved.