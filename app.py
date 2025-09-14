import json
from io import BytesIO
from datetime import datetime
import pandas as pd
import streamlit as st

from derivatives_valuation import (
    fair_forward_price, fair_currency_forward_price, forward_value_to_long,
    yf_spot_price, yf_risk_free_rate
)

# -----------------------------
# PDF helper (reportlab)
# -----------------------------
def make_pdf_summary(title: str, content_lines: list[str]) -> bytes:
    try:
        from reportlab.lib.pagesizes import LETTER
        from reportlab.pdfgen import canvas
        from reportlab.lib.units import inch
    except Exception:
        # Fallback: return plain text as bytes with .pdf extension if reportlab isn't installed
        return ("\n".join([title, ""] + content_lines)).encode("utf-8")

    buf = BytesIO()
    c = canvas.Canvas(buf, pagesize=LETTER)
    width, height = LETTER

    x_margin = 1 * inch
    y = height - 1 * inch

    c.setFont("Helvetica-Bold", 14)
    c.drawString(x_margin, y, title)
    y -= 0.35 * inch

    c.setFont("Helvetica", 10)
    for line in content_lines:
        # wrap long lines manually
        max_chars = 95
        while len(line) > max_chars:
            c.drawString(x_margin, y, line[:max_chars])
            line = line[max_chars:]
            y -= 0.22 * inch
            if y < 1 * inch:
                c.showPage()
                y = height - 1 * inch
                c.setFont("Helvetica", 10)
        c.drawString(x_margin, y, line)
        y -= 0.22 * inch
        if y < 1 * inch:
            c.showPage()
            y = height - 1 * inch
            c.setFont("Helvetica", 10)

    c.showPage()
    c.save()
    pdf = buf.getvalue()
    buf.close()
    return pdf

# -----------------------------
# App setup
# -----------------------------
st.set_page_config(page_title="Forward Contracts Valuation by mudric.com", layout="centered")
st.title("📈 Forward Contracts Valuation by Mudric")

@st.cache_data
def _spot(ticker: str):
    return yf_spot_price(ticker)

@st.cache_data
def _risk_free(T_years: float):
    return yf_risk_free_rate(T_years)

def _fmt(x, nd=6):
    try:
        return f"{float(x):,.{nd}f}"
    except Exception:
        return str(x)

def _table(rows):
    """Render Arrow-safe table (all string columns)."""
    df = pd.DataFrame(rows, columns=["Field", "Value"]).astype({"Field": "string", "Value": "string"})
    st.table(df)

# Predefined dropdowns (Yahoo Finance tickers)
COMMODITY_CHOICES = {
    "Gold (COMEX)": "GC=F",
    "Silver (COMEX)": "SI=F",
    "WTI Crude Oil": "CL=F",
    "Natural Gas": "NG=F",
    "Copper (COMEX)": "HG=F",
    "Corn": "ZC=F",
    "Wheat": "ZW=F",
    "Soybeans": "ZS=F",
}

FX_CHOICES = {
    "EUR/USD": "EURUSD=X",
    "GBP/USD": "GBPUSD=X",
    "USD/JPY": "USDJPY=X",
    "USD/CHF": "USDCHF=X",
    "AUD/USD": "AUDUSD=X",
    "NZD/USD": "NZDUSD=X",
    "USD/CAD": "USDCAD=X",
}

TENOR_CHOICES = {
    "3 months": 0.25,
    "6 months": 0.50,
    "1 year": 1.00,
    "2 years": 2.00,
    "5 years": 5.00,
}

with st.expander("ℹ️ Quick guide (Commodity vs Currency) — hover tooltips throughout", expanded=False):
    colL, colR = st.columns(2)
    with colL:
        st.markdown("""
        **Commodity Forward**
        - Fair price: `F = S₀ × e^{(r + c − y)T}`  
        - Drivers: financing `r`, storage `c`, minus income `y` (e.g., dividends/convenience yield)  
        - Example tickers: Gold `GC=F`, Oil `CL=F`  
        - Value of an existing forward (to long): `Vₜ = (Sₜ − K) e^{−r τ}`
        """)
    with colR:
        st.markdown("""
        **Currency Forward**
        - Fair rate: `F = S₀ × e^{(r_d − r_f)T}` (Interest Rate Parity)  
        - Drivers: domestic vs foreign interest rates  
        - Example tickers: `EURUSD=X`, `USDJPY=X`  
        - Value (domestic PV): `Vₜ = (Sₜ − K) e^{−r_d τ}`
        """)

MODE = st.selectbox("Choose contract type", ["Commodity Forward", "Currency Forward"])

# ------------------------------------
# Commodity Forward (single contract)
# ------------------------------------
if MODE == "Commodity Forward":
    st.subheader("Commodity Forward — Fair Price & PV of Existing Deal")
    colA, colB = st.columns(2)
    with colA:
        label = st.selectbox("Commodity", list(COMMODITY_CHOICES.keys()), index=0, help="Yahoo ticker is shown below.")
        ticker = COMMODITY_CHOICES[label]
        S0_auto = _spot(ticker) or 2000.0
        st.write(f"**Auto Spot ({ticker})**: {_fmt(S0_auto, 4)}")
    with colB:
        tenor_label = st.selectbox("Maturity (T)", list(TENOR_CHOICES.keys()), index=1, help="Time to delivery.")
        T = TENOR_CHOICES[tenor_label]
        r_auto = _risk_free(T) or 0.05
        st.write(f"**Auto r (by tenor)**: {_fmt(r_auto, 4)}")

    st.markdown("##### Advanced")
    adv = st.checkbox("Enable manual overrides", value=False,
                      help="Override auto-fetched spot and risk-free rate (e.g., to test custom scenarios).")

    colO1, colO2 = st.columns(2)
    with colO1:
        S0 = st.number_input("Spot price S₀ (override)",
                             value=float(S0_auto), step=1.0, disabled=not adv, help="Auto from Yahoo unless you override.")
        if not adv:
            S0 = float(S0_auto)
    with colO2:
        r = st.slider("Risk-free r (decimal)",
                      min_value=0.0, max_value=0.20, value=float(r_auto), step=0.005, disabled=not adv,
                      help="Annualized; auto from Yahoo treasury yields.")
        if not adv:
            r = float(r_auto)

    c = st.slider("Storage / Carry cost c (decimal)", min_value=0.0, max_value=0.10, value=0.01, step=0.005,
                  help="Warehousing/financing cost-like adjustment.")
    y = st.slider("Income / Convenience yield y (decimal)", min_value=0.0, max_value=0.10, value=0.00, step=0.005,
                  help="Dividends or convenience yield; often 0 for metals.")

    F = fair_forward_price(S0=S0, r=r, T=T, c=c, y=y)
    st.metric("Fair Forward Price (F)", f"{_fmt(F, 4)}")

    st.markdown("---")
    st.subheader("Value an Existing Forward (to the Long)")
    col1, col2, col3 = st.columns(3)
    with col1:
        S_t = st.number_input("Current spot Sₜ", value=float(S0), step=1.0, help="Today's observable spot.")
    with col2:
        K = st.number_input("Delivery price K", value=float(round(F, 4)), step=1.0,
                            help="Your contracted forward price.")
    with col3:
        tau_label = st.selectbox("Time remaining τ", list(TENOR_CHOICES.keys()), index=0, help="Time left on your deal.")
        tau = TENOR_CHOICES[tau_label]
    V = forward_value_to_long(S_t=S_t, K=K, r=r, tau=tau)
    st.metric("PV to Long (Vₜ)", f"{_fmt(V, 4)}")

    # Plain-English verdict card
    if V > 0:
        st.success(f"**Verdict:** The long forward is *in the money* by approximately {_fmt(V, 2)} per unit. "
                   f"(Spot {_fmt(S_t, 2)} is above delivery price {_fmt(K, 2)} after discounting.)")
    elif V < 0:
        st.error(f"**Verdict:** The long forward is *losing* approximately {_fmt(-V, 2)} per unit. "
                 f"(Spot {_fmt(S_t, 2)} is below delivery price {_fmt(K, 2)} after discounting.)")
    else:
        st.info("**Verdict:** The long forward is at breakeven.")

    # Arrow-safe Summary (all strings)
    st.markdown("##### Summary")
    as_of = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    summary_rows = [
        ("As of", as_of),
        ("Commodity", label),
        ("Ticker", ticker),
        ("Spot S₀", _fmt(S0, 4)),
        ("Maturity T (yrs)", _fmt(T, 4)),         # formatted to string
        ("r", _fmt(r, 4)),
        ("c", _fmt(c, 4)),
        ("y", _fmt(y, 4)),
        ("Fair Forward (F)", _fmt(F, 4)),
        ("—", "—"),
        ("Current spot Sₜ", _fmt(S_t, 4)),
        ("Delivery price K", _fmt(K, 4)),
        ("Time remaining τ (yrs)", _fmt(tau, 4)),  # formatted to string
        ("PV to Long (Vₜ)", _fmt(V, 4)),
    ]
    _table(summary_rows)

    # PDF download
    pdf_lines = [
        f"As of: {as_of}",
        "Commodity Forward — Summary",
        f"Commodity: {label} (Ticker: {ticker})",
        f"Spot S0: {_fmt(S0,4)}",
        f"Maturity T (yrs): {_fmt(T,4)}",
        f"r: {_fmt(r,4)}, c: {_fmt(c,4)}, y: {_fmt(y,4)}",
        f"Fair Forward (F): {_fmt(F,4)}",
        "---",
        "Existing Forward Valuation (to Long):",
        f"S_t: {_fmt(S_t,4)}, K: {_fmt(K,4)}, tau: {_fmt(tau,4)}",
        f"PV to Long (V_t): {_fmt(V,4)}",
    ]
    pdf_bytes = make_pdf_summary("Forward Valuation — Commodity", pdf_lines)
    st.download_button("⬇️ Download PDF Summary", data=pdf_bytes, file_name="commodity_forward_summary.pdf",
                       mime="application/pdf")

# ------------------------------------
# Currency Forward (single contract)
# ------------------------------------
else:
    st.subheader("Currency Forward — Interest Rate Parity")

    colA, colB = st.columns(2)
    with colA:
        fx_label = st.selectbox("FX Pair (Yahoo Finance)", list(FX_CHOICES.keys()), index=0,
                                help="Ticker format: <BASE><QUOTE>=X; S₀ is QUOTE per BASE (e.g., USD per EUR).")
        fx_ticker = FX_CHOICES[fx_label]
        S0_auto = _spot(fx_ticker) or 1.10
        st.write(f"**Auto Spot ({fx_ticker})**: {_fmt(S0_auto)}")
    with colB:
        tenor_label = st.selectbox("Maturity (T)", list(TENOR_CHOICES.keys()), index=2, help="Time to settlement.")
        T = TENOR_CHOICES[tenor_label]

    st.caption("Convention: Domestic = QUOTE currency (right side of pair). For EURUSD, domestic=USD, foreign=EUR.")

    rd_auto = _risk_free(T) or 0.04  # proxy for domestic
    rf_auto = _risk_free(T) or 0.03  # proxy for foreign (same proxy; user can override)

    st.markdown("##### Advanced")
    adv = st.checkbox("Enable manual rate overrides", value=False,
                      help="Override domestic/foreign rates to test custom curves.")

    col1, col2 = st.columns(2)
    with col1:
        r_dom = st.slider("Domestic rate r_d (decimal)", min_value=0.0, max_value=0.20, value=float(rd_auto), step=0.005,
                          disabled=not adv, help="Annualized; domestic currency (QUOTE side).")
        if not adv:
            r_dom = float(rd_auto)
    with col2:
        r_for = st.slider("Foreign rate r_f (decimal)", min_value=0.0, max_value=0.20, value=float(rf_auto), step=0.005,
                          disabled=not adv, help="Annualized; foreign currency (BASE side).")
        if not adv:
            r_for = float(rf_auto)

    S0 = S0_auto
    F = fair_currency_forward_price(S0=S0, r_dom=r_dom, r_for=r_for, T=T)
    st.metric("Fair Forward Rate (F)", f"{_fmt(F)}")

    st.markdown("---")
    st.subheader("Value an Existing FX Forward (to the Long, in Domestic)")
    col3, col4, col5 = st.columns(3)
    with col3:
        S_t = st.number_input("Current spot Sₜ", value=float(S0), step=0.0001, format="%.6f")
    with col4:
        K = st.number_input("Forward rate K", value=float(round(F, 6)), step=0.0001, format="%.6f",
                            help="Your contracted forward rate.")
    with col5:
        tau_label = st.selectbox("Time remaining τ", list(TENOR_CHOICES.keys()), index=0)
        tau = TENOR_CHOICES[tau_label]
    V = forward_value_to_long(S_t=S_t, K=K, r=r_dom, tau=tau)
    st.metric("PV to Long (Domestic)", f"{_fmt(V)}")

    # Plain-English verdict card
    if V > 0:
        st.success(f"**Verdict:** The long FX forward is *in the money* by approximately {_fmt(V, 6)} per unit "
                   f"(domestic). Spot {_fmt(S_t, 6)} is above forward K {_fmt(K, 6)} after discounting.")
    elif V < 0:
        st.error(f"**Verdict:** The long FX forward is *losing* approximately {_fmt(-V, 6)} per unit "
                 f"(domestic). Spot {_fmt(S_t, 6)} is below forward K {_fmt(K, 6)} after discounting.")
    else:
        st.info("**Verdict:** The long FX forward is at breakeven.")

    # Arrow-safe Summary (all strings)
    st.markdown("##### Summary")
    as_of = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    summary_rows = [
        ("As of", as_of),
        ("Pair", fx_label),
        ("Ticker", fx_ticker),
        ("Spot S₀", _fmt(S0)),
        ("Maturity T (yrs)", _fmt(T, 4)),          # formatted to string
        ("r_d", _fmt(r_dom, 4)),
        ("r_f", _fmt(r_for, 4)),
        ("Fair Forward (F)", _fmt(F)),
        ("—", "—"),
        ("Current spot Sₜ", _fmt(S_t)),
        ("Forward K", _fmt(K)),
        ("Time remaining τ (yrs)", _fmt(tau, 4)),  # formatted to string
        ("PV to Long (Vₜ)", _fmt(V)),
    ]
    _table(summary_rows)

    # PDF download
    pdf_lines = [
        f"As of: {as_of}",
        "Currency Forward — Summary",
        f"Pair: {fx_label} (Ticker: {fx_ticker})",
        f"Spot S0: {_fmt(S0)}",
        f"Maturity T (yrs): {_fmt(T,4)}",
        f"r_dom: {_fmt(r_dom,4)}, r_for: {_fmt(r_for,4)}",
        f"Fair Forward (F): {_fmt(F)}",
        "---",
        "Existing Forward Valuation (to Long, Domestic PV):",
        f"S_t: {_fmt(S_t)}, K: {_fmt(K)}, tau: {_fmt(tau,4)}",
        f"PV to Long (V_t): {_fmt(V)}",
    ]
    pdf_bytes = make_pdf_summary("Forward Valuation — Currency", pdf_lines)
    st.download_button("⬇️ Download PDF Summary", data=pdf_bytes, file_name="currency_forward_summary.pdf",
                       mime="application/pdf")

st.markdown("---")
st.caption("Data: Yahoo Finance via yfinance (best-effort). Risk-free rate is approximated from Yahoo treasury yield tickers by maturity. Manual overrides are optional via the Advanced toggles.")