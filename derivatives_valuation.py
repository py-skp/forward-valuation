
from __future__ import annotations
from dataclasses import dataclass
from math import exp
from typing import Iterable, Literal, Optional
import os
import pandas as pd

def fair_forward_price(S0: float, r: float, T: float, c: float=0.0, y: float=0.0) -> float:
    return S0 * exp((r + c - y) * T)

def fair_currency_forward_price(S0: float, r_dom: float, r_for: float, T: float) -> float:
    return S0 * exp((r_dom - r_for) * T)

def forward_value_to_long(S_t: float, K: float, r: float, tau: float) -> float:
    return (S_t - K) * exp(-r * tau)

def futures_mtm_pnl(futures_prices: Iterable[float], position: int, contract_size: float=1.0) -> pd.DataFrame:
    s = pd.Series(list(futures_prices), dtype=float).reset_index(drop=True)
    d = s.diff().fillna(0.0)
    daily_pnl = d * position * contract_size
    out = pd.DataFrame({"price": s, "d_price": d, "daily_pnl": daily_pnl, "cum_pnl": daily_pnl.cumsum()})
    return out

def _import_yfinance():
    try:
        import yfinance as yf
        return yf
    except Exception:
        return None

def yf_spot_price(ticker: str, period: str="5d", price_field: str="Close") -> float | None:
    yf = _import_yfinance()
    if yf is None:
        return None
    try:
        data = yf.Ticker(ticker).history(period=period)
        if data.empty or price_field not in data.columns:
            return None
        return float(data[price_field].dropna().iloc[-1])
    except Exception:
        return None

def yf_dividend_yield_estimate(ticker: str) -> float | None:
    yf = _import_yfinance()
    if yf is None:
        return None
    try:
        info = yf.Ticker(ticker).info
        yld = info.get("dividendYield") or info.get("trailingAnnualDividendYield")
        if yld is None:
            return None
        return float(yld)
    except Exception:
        return None

def _nearest_treasury_ticker(T_years: float) -> str:
    if T_years <= 0.5:
        return "^IRX"
    if T_years <= 2.5:
        return "^UST2Y"
    if T_years <= 7.5:
        return "^FVX"
    if T_years <= 20:
        return "^TNX"
    return "^TYX"

def yf_risk_free_rate(T_years: float) -> float | None:
    yf = _import_yfinance()
    if yf is None:
        return None
    try:
        tkr = _nearest_treasury_ticker(T_years)
        data = yf.Ticker(tkr).history(period="5d")
        if data.empty or "Close" not in data.columns:
            return None
        y_pct = float(data["Close"].dropna().iloc[-1])
        return y_pct / 100.0
    except Exception:
        return None

def yf_fx_forward_fair(S0_pair: str, r_dom: float | None, r_for: float | None, T: float) -> float | None:
    S0 = yf_spot_price(S0_pair)
    if S0 is None:
        return None
    r_d = r_dom if r_dom is not None else yf_risk_free_rate(T) or 0.0
    r_f = r_for if r_for is not None else yf_risk_free_rate(T) or 0.0
    return fair_currency_forward_price(S0, r_d, r_f, T)

def av_fx_spot(pair: str) -> float | None:
    key = os.getenv("ALPHAVANTAGE_API_KEY")
    if not key:
        return None
    try:
        import requests
        base, quote = pair.replace(" ", "").upper().split("/")
        url = ("https://www.alphavantage.co/query"
               "?function=CURRENCY_EXCHANGE_RATE"
               f"&from_currency={base}&to_currency={quote}&apikey={key}")
        r = requests.get(url, timeout=15)
        j = r.json()
        rate = j.get("Realtime Currency Exchange Rate", {}).get("5. Exchange Rate")
        return float(rate) if rate is not None else None
    except Exception:
        return None

def fred_series_latest(series_id: str) -> float | None:
    key = os.getenv("FRED_API_KEY")
    if not key:
        return None
    try:
        import requests
        url = ("https://api.stlouisfed.org/fred/series/observations"
               f"?series_id={series_id}&api_key={key}&file_type=json&sort_order=desc&limit=1")
        r = requests.get(url, timeout=15)
        j = r.json()
        obs = j.get("observations", [])
        if not obs:
            return None
        val = obs[0].get("value")
        if val in (None, ".", ""):
            return None
        return float(val)
    except Exception:
        return None

def fred_risk_free_rate(T_years: float) -> float | None:
    if T_years <= 0.5:
        sid = "DGS3MO"
    elif T_years <= 2.5:
        sid = "DGS2"
    elif T_years <= 7.5:
        sid = "DGS5"
    elif T_years <= 20:
        sid = "DGS10"
    else:
        sid = "DGS30"
    y_pct = fred_series_latest(sid)
    return (y_pct / 100.0) if y_pct is not None else None

@dataclass
class ContractRow:
    kind: Literal["commodity_forward","currency_forward","futures_pnl"]
    S0: Optional[float] = None
    r: Optional[float] = None
    c: Optional[float] = 0.0
    y: Optional[float] = 0.0
    r_dom: Optional[float] = None
    r_for: Optional[float] = None
    T: Optional[float] = None
    K: Optional[float] = None
    spot_now: Optional[float] = None
    tau: Optional[float] = None
    position: Optional[int] = None
    contract_size: Optional[float] = 1.0
    futures_prices: Optional[str] = None

__all__ = [
    "fair_forward_price", "fair_currency_forward_price", "forward_value_to_long",
    "futures_mtm_pnl",
    "yf_spot_price", "yf_dividend_yield_estimate", "yf_risk_free_rate", "yf_fx_forward_fair",
    "av_fx_spot", "fred_series_latest", "fred_risk_free_rate",
    "ContractRow",
]
