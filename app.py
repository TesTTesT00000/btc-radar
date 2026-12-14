"""Bitcoin Cycle Radar PRO: Streamlit entry point.

Run:  streamlit run app.py
"""
from __future__ import annotations

import os
from datetime import date, datetime, timezone

import pandas as pd
import streamlit as st

st.set_page_config(
    page_title="رادار دورة البيتكوين PRO · Bitcoin Cycle Radar",
    page_icon="₿",
    layout="wide",
    initial_sidebar_state="collapsed",
)

# Optional API keys in .streamlit/secrets.toml become environment variables for the fetchers.
try:
    for _key in ("COINGECKO_DEMO_API_KEY", "SOSOVALUE_API_KEY", "FRED_API_KEY"):
        if _key in st.secrets and not os.environ.get(_key):
            os.environ[_key] = str(st.secrets[_key])
except Exception:  # noqa: BLE001 - no secrets file is fine
    pass

from radar import config, cycles, feed, lab, risk, store, ui, ui_bonds, ui_cycles, ui_lab, ui_v51, v51  # noqa: E402
from radar.cache import DiskCache  # noqa: E402
from radar.collect import CORE_KEYS, CYCLE_KEYS, collect_all  # noqa: E402
from radar.engine import MATRIX, cycle_phase, decide  # noqa: E402
from radar.metrics import build_metrics  # noqa: E402

UTC = timezone.utc
DARK = dict(template="plotly_dark", paper_bgcolor="#0C121A", plot_bgcolor="#0C121A",
            font=dict(family="IBM Plex Sans Arabic, sans-serif", color="#EEF3F8"),
            margin=dict(l=10, r=10, t=56, b=10), hovermode="x unified", dragmode=False,
            hoverlabel=dict(bgcolor="#111A24", bordercolor="#F7931A", font=dict(color="#EEF3F8")),
            legend=dict(orientation="h", x=1, xanchor="right", y=1.0, yanchor="bottom", bgcolor="rgba(0,0,0,0)"))
# Touching a chart shows the values; it never zooms, pans or selects (a stray drag used to zoom into
# an empty range, which looked like the chart had disappeared).
CHART_CONFIG = {"displayModeBar": False, "scrollZoom": False, "doubleClick": False, "showTips": False,
                "responsive": True, "staticPlot": False}


@st.cache_resource
def get_cache() -> DiskCache:
    return DiskCache(config.CACHE_PATH)


def html(block: str) -> None:
    st.markdown(block, unsafe_allow_html=True)


def show(fig) -> None:
    fig.update_xaxes(fixedrange=True)
    fig.update_yaxes(fixedrange=True)
    try:
        st.plotly_chart(fig, width="stretch", theme=None, config=CHART_CONFIG)
    except TypeError:  # older Streamlit
        st.plotly_chart(fig, use_container_width=True, theme=None, config=CHART_CONFIG)


def _title(text: str) -> dict:
    return dict(text=text, x=1, xanchor="right", font=dict(size=16, color="#F3F6F9"))


# ------------------------------------------------------------------ charts
def price_chart(ctx: dict) -> None:
    hist: pd.Series | None = ctx.get("history")
    if hist is None or len(hist) < 30:
        html('<div class="rr rr-card"><h3>السعر والمتوسطات</h3><p class="cap">تاريخ الأسعار غير متاح الآن.</p></div>')
        return
    import plotly.graph_objects as go

    ma200d = hist.rolling(200).mean()
    weekly = hist.resample("W-SUN").last()
    ma200w = weekly.rolling(200).mean().reindex(hist.index, method="ffill")
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=hist.index, y=hist.values, name="السعر", mode="lines",
                             line=dict(color="#F3F6F9", width=1.7), hovertemplate="$%{y:,.0f}<extra>السعر</extra>"))
    fig.add_trace(go.Scatter(x=hist.index, y=ma200d.values, name="متوسط 200 يوم", mode="lines",
                             line=dict(color="#4DA3FF", width=1.5, dash="dot"), hovertemplate="$%{y:,.0f}<extra>200 يوم</extra>"))
    fig.add_trace(go.Scatter(x=hist.index, y=ma200w.values, name="متوسط 200 أسبوع", mode="lines",
                             line=dict(color="#2BD67B", width=2.4), hovertemplate="$%{y:,.0f}<extra>200 أسبوع</extra>"))
    start = hist.index[0]
    for stamp in config.KNOWN_HALVINGS.values():
        day = pd.Timestamp(stamp[:10])
        if day >= start:
            fig.add_vline(x=day, line=dict(color="#FFB020", width=1, dash="dash"))
            fig.add_annotation(x=day, y=1.02, yref="paper", text="تنصيف", showarrow=False, font=dict(color="#FFB020", size=12))
    fig.update_layout(**DARK, height=430, title=_title("سعر البيتكوين مع متوسط 200 يوم و200 أسبوع (لوغاريتمي)"),
                      xaxis=dict(gridcolor="#1F2B38"), yaxis=dict(type="log", gridcolor="#1F2B38", tickprefix="$", tickformat="~s"))
    show(fig)


def realized_chart(rows: list[dict]) -> None:
    rows = [r for r in rows if r.get("close") and r.get("mvrv")][-365:]
    if len(rows) < 20:
        return
    import plotly.graph_objects as go

    x = [r["date"] for r in rows]
    rp = [r["close"] / r["mvrv"] for r in rows]
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=x, y=[r["close"] for r in rows], name="الإغلاق اليومي", line=dict(color="#F3F6F9", width=1.8),
                             hovertemplate="$%{y:,.0f}<extra>الإغلاق</extra>"))
    fig.add_trace(go.Scatter(x=x, y=rp, name="السعر المحقق (MVRV = 1)", line=dict(color="#4DA3FF", width=2),
                             hovertemplate="$%{y:,.0f}<extra>المحقق</extra>"))
    fig.add_trace(go.Scatter(x=x, y=[v * v51.PLAN["mvrv_max"] for v in rp], name="خط الشرط ب (0.80)",
                             line=dict(color="#2BD67B", width=1.5, dash="dash"), hovertemplate="$%{y:,.0f}<extra>0.80</extra>"))
    fig.add_trace(go.Scatter(x=x, y=[v * v51.PLAN["thesis_mvrv"] for v in rp], name="خط موت الفرضية (0.70)",
                             line=dict(color="#FF5A5F", width=1.2, dash="dot"), hovertemplate="$%{y:,.0f}<extra>0.70</extra>"))
    fig.update_layout(**DARK, height=400, title=_title("الإغلاق مقابل السعر المحقق: خطا الشرط ب وموت الفرضية"),
                      xaxis=dict(gridcolor="#1F2B38"), yaxis=dict(gridcolor="#1F2B38", tickprefix="$", tickformat="~s"))
    show(fig)


def bars_chart(points: list, title: str, unit: str, line: float | None = None, scale: float = 1.0,
               red_below: float | None = None) -> None:
    if not points:
        return
    import plotly.graph_objects as go

    x = [d for d, _ in points]
    y = [v * scale for _, v in points]
    colors = ["#FF5A5F" if red_below is not None and v < red_below else "#4DA3FF" for v in y]
    fig = go.Figure(go.Bar(x=x, y=y, marker_color=colors, hovertemplate="%{y:,.1f}" + unit + "<extra></extra>"))
    if line is not None:
        fig.add_hline(y=line, line=dict(color="#FF5A5F", dash="dash"))
    fig.update_layout(**DARK, height=300, title=_title(title), showlegend=False,
                      xaxis=dict(gridcolor="#1F2B38"), yaxis=dict(gridcolor="#1F2B38"))
    show(fig)


def liquidity_chart(liq: dict, btc: list) -> None:
    net = liq.get("net") or []
    if len(net) < 20:
        return
    import plotly.graph_objects as go

    net = [p for p in net if p[0] >= cycles.shift(net[-1][0], -900)]
    at_btc = cycles._At(btc)
    x = [d for d, _ in net]
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=x, y=[v for _, v in net], name="السيولة الأمريكية الصافية", line=dict(color="#4DA3FF", width=2.2),
                             hovertemplate="$%{y:.2f}T<extra>السيولة</extra>"))
    fig.add_trace(go.Scatter(x=x, y=[at_btc(d) for d in x], name="البيتكوين", yaxis="y2", line=dict(color="#F7931A", width=1.6),
                             hovertemplate="$%{y:,.0f}<extra>BTC</extra>"))
    fig.update_layout(**DARK, height=380, title=_title("صافي السيولة الأمريكية (تريليون $) مقابل البيتكوين"),
                      xaxis=dict(gridcolor="#1F2B38"), yaxis=dict(gridcolor="#1F2B38", tickprefix="$", ticksuffix="T"),
                      yaxis2=dict(overlaying="y", side="left", type="log", showgrid=False, tickprefix="$", tickformat="~s"))
    show(fig)


def gold_chart(gld: dict) -> None:
    ratio = gld.get("ratio") or []
    if len(ratio) < 250:
        return
    import plotly.graph_objects as go

    ma = cycles.rolling_mean([v for _, v in ratio], 200)
    keep = [i for i, (d, _) in enumerate(ratio) if d >= cycles.shift(ratio[-1][0], -1460)]
    x = [ratio[i][0] for i in keep]
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=x, y=[ratio[i][1] for i in keep], name="أونصات ذهب لكل بيتكوين", line=dict(color="#E8C35A", width=1.8),
                             hovertemplate="%{y:.1f} أونصة<extra></extra>"))
    fig.add_trace(go.Scatter(x=x, y=[ma[i] for i in keep], name="متوسط 200 يوم", line=dict(color="#93A3B5", width=1.4, dash="dot"),
                             hovertemplate="%{y:.1f}<extra>200 يوم</extra>"))
    fig.update_layout(**DARK, height=360, title=_title("كم أونصة ذهب يشتري بيتكوين واحد"),
                      xaxis=dict(gridcolor="#1F2B38"), yaxis=dict(gridcolor="#1F2B38"))
    show(fig)


def miners_chart(mine: dict) -> None:
    days, ma30, ma60 = mine.get("days") or [], mine.get("ma30") or [], mine.get("ma60") or []
    if len(days) < 90:
        return
    import plotly.graph_objects as go

    keep = [i for i, d in enumerate(days) if d >= cycles.shift(days[-1], -365) and ma60[i] is not None]
    x = [days[i] for i in keep]
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=x, y=[ma60[i] / 1e6 for i in keep], name="متوسط 60 يوماً", line=dict(color="#93A3B5", width=1.6),
                             hovertemplate="%{y:,.0f} EH/s<extra>60 يوماً</extra>"))
    fig.add_trace(go.Scatter(x=x, y=[ma30[i] / 1e6 for i in keep], name="متوسط 30 يوماً", line=dict(color="#22D3A0", width=2),
                             hovertemplate="%{y:,.0f} EH/s<extra>30 يوماً</extra>"))
    fig.update_layout(**DARK, height=340, title=_title("أشرطة معدل التجزئة: 30 يوماً تحت 60 = استسلام المعدّنين"),
                      xaxis=dict(gridcolor="#1F2B38"), yaxis=dict(gridcolor="#1F2B38", ticksuffix=" EH/s"))
    show(fig)


def backtest_chart(bt: dict | None) -> None:
    if not bt or not bt.get("tranches"):
        return
    import plotly.graph_objects as go

    series = bt["series"]
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=[d for d, _ in series], y=[v for _, v in series], name="البيتكوين", mode="lines",
                             line=dict(color="#C9D4DF", width=1.3), hovertemplate="$%{y:,.0f}<extra></extra>"))
    groups = (("بعد سنة: ربح", "#22D3A0", lambda t: t["r365"] is not None and t["r365"] >= 0),
              ("بعد سنة: خسارة", "#FF5D6C", lambda t: t["r365"] is not None and t["r365"] < 0),
              ("لم تكتمل السنة", "#FFB020", lambda t: t["r365"] is None))
    for name, color, test in groups:
        ts = [t for t in bt["tranches"] if test(t)]
        if ts:
            fig.add_trace(go.Scatter(x=[t["date"] for t in ts], y=[t["price"] for t in ts], name=name, mode="markers",
                                     marker=dict(color=color, size=9, line=dict(color="#05080C", width=1)),
                                     hovertemplate="%{x}<br>$%{y:,.0f}<extra>دفعة</extra>"))
    fig.update_layout(**DARK, height=420, title=_title("كل دفعة كانت ستُصرف بقواعد دستورك منذ 2010"),
                      xaxis=dict(gridcolor="#1F2B38"), yaxis=dict(type="log", gridcolor="#1F2B38", tickprefix="$", tickformat="~s"))
    show(fig)


@st.cache_resource
def _backtest_store() -> dict:
    return {}


def bond_chart(b: dict) -> None:
    c = b.get("curve") or {}
    if len(c.get("y10") or []) < 20:
        return
    import plotly.graph_objects as go

    end = c["y10"][-1][0]
    start = cycles.shift(end, -730)
    fig = go.Figure()
    lines = (("y2", "سنتان", "#4DA3FF", "solid"), ("y10", "10 سنوات", "#F7931A", "solid"), ("y30", "30 سنة", "#B48CFF", "solid"))
    for key, name, color, dash in lines:
        pts = [(d, v) for d, v in c.get(key) or [] if d >= start]
        if pts:
            fig.add_trace(go.Scatter(x=[d for d, _ in pts], y=[v for _, v in pts], name=name, mode="lines",
                                     line=dict(color=color, width=1.6, dash=dash), hovertemplate="%{y:.2f}%<extra>" + name + "</extra>"))
    for series, name, color in ((b.get("real_series"), "الحقيقي 10 سنوات", "#22D3A0"),
                                (b.get("be_series"), "التضخم المتوقع", "#93A3B5")):
        pts = [(d, v) for d, v in series or [] if d >= start]
        if pts:
            fig.add_trace(go.Scatter(x=[d for d, _ in pts], y=[v for _, v in pts], name=name, mode="lines",
                                     line=dict(color=color, width=1.3, dash="dot"), hovertemplate="%{y:.2f}%<extra>" + name + "</extra>"))
    fig.update_layout(**DARK, height=380, title=_title("عوائد الخزانة الأمريكية والعائد الحقيقي والتضخم المتوقع (%)"),
                      xaxis=dict(gridcolor="#1F2B38"), yaxis=dict(gridcolor="#1F2B38", ticksuffix="%"))
    show(fig)


def lab_chart(period: dict | None) -> None:
    if not period:
        return
    import plotly.graph_objects as go

    colors = {"dca": "#C9D4DF", "constitution": "#F7931A", "mvrv": "#22D3A0", "trend": "#4DA3FF",
              "voltarget": "#B48CFF", "takeprofit": "#FFB020", "bondbrake": "#FF5D6C", "realtilt": "#5EE6FF"}
    fig = go.Figure()
    for r in period["results"]:
        fig.add_trace(go.Scatter(x=[d for d, _ in r["index"]], y=[v for _, v in r["index"]], name=r["name"], mode="lines",
                                 line=dict(color=colors.get(r["key"], "#93A3B5"), width=1.8 if r["key"] == "constitution" else 1.3),
                                 hovertemplate="%{y:.2f}x<extra>" + r["name"] + "</extra>"))
    fig.update_layout(**DARK, height=420, title=_title("نمو دولار واحد بقي في كل استراتيجية (مقياس لوغاريتمي)"),
                      xaxis=dict(gridcolor="#1F2B38"), yaxis=dict(type="log", gridcolor="#1F2B38", ticksuffix="x"))
    show(fig)


def run_lab(data: dict) -> dict | None:
    long_rows = feed._payload(data, "btc_long")
    fng_all = feed._payload(data, "fng_all")
    if not long_rows:
        return None
    bond_inputs = {"real": feed._payload(data, "real_hist"), "credit": feed._payload(data, "credit"),
                   "move": feed._payload(data, "move")}
    stamp = tuple((v[-1][0], len(v)) if v else None for v in bond_inputs.values())
    key = ("lab", long_rows[-1][0], len(long_rows), fng_all[-1][0] if fng_all else None, stamp)
    store_ = _backtest_store()
    if key not in store_:
        for old in [k for k in store_ if k and k[0] == "lab"]:
            store_.pop(old)
        store_[key] = lab.lab(long_rows, fng_all or [], bond_inputs)
    return store_[key]


def sizing_tool(default_account: float | None, price: float | None) -> None:
    with st.expander("حاسبة حجم الصفقة (قاعدة المخاطرة الثابتة)"):
        a, b = st.columns(2)
        with a:
            account = st.number_input("حجم الحساب ($)", min_value=0.0, value=float(round(default_account or 10_000)),
                                      step=100.0, format="%.0f")
            entry = st.number_input("سعر الدخول ($)", min_value=0.0, value=float(round(price or 50_000)), step=100.0,
                                    format="%.0f")
        with b:
            risk_pct = st.number_input("المخاطرة في الصفقة (% من الحساب)", min_value=0.1, value=1.0, step=0.25,
                                       format="%.2f")
            stop = st.number_input("سعر وقف الخسارة ($)", min_value=0.0, value=float(round((price or 50_000) * 0.9)),
                                   step=100.0, format="%.0f")
        html(ui_lab.sizing_result(risk.position_size(account, risk_pct, entry, stop)))


def run_backtest(data: dict) -> dict | None:
    """The full replay takes a fraction of a second; it is kept until new history arrives."""
    long_rows = feed._payload(data, "btc_long")
    fng_all = feed._payload(data, "fng_all")
    if not long_rows:
        return None
    key = (long_rows[-1][0], len(long_rows), fng_all[-1][0] if fng_all else None, len(fng_all or []))
    store_ = _backtest_store()
    if key not in store_:
        for old in [k for k in store_ if k and k[0] != "lab"]:
            store_.pop(old)
        store_[key] = cycles.backtest(long_rows, fng_all or [])
    return store_[key]


# ------------------------------------------------------------------ portfolio (session + Secrets)
def bridge(mode: str, token: str = "") -> None:
    """Run the hidden script that keeps the portfolio on this phone (see radar/store.py)."""
    try:
        import streamlit.components.v1 as components

        components.html(store.bridge_html(mode, token), height=0)
    except Exception:  # noqa: BLE001 - the address still keeps the portfolio
        pass


def load_portfolio() -> dict | None:
    """This session's save, then the page address (?p=), then Secrets; else ask the phone for it."""
    if st.session_state.get("portfolio"):
        return st.session_state["portfolio"]
    token = st.query_params.get(store.PARAM)
    from_link = store.decode(token) if token else None
    if from_link:
        st.session_state["portfolio"] = from_link
        return from_link
    try:
        saved = st.secrets.get("portfolio")
    except Exception:  # noqa: BLE001 - no secrets file
        saved = None
    if saved:
        return {k: saved[k] for k in saved}
    bridge("restore")
    return None


def save_portfolio(new: dict) -> None:
    token = store.encode(new)
    st.session_state["portfolio"] = new
    st.query_params[store.PARAM] = token
    st.session_state["bridge_save"] = token


def clear_portfolio() -> None:
    st.session_state.pop("portfolio", None)
    if store.PARAM in st.query_params:
        del st.query_params[store.PARAM]
    st.session_state["bridge_clear"] = True


def _toml(p: dict) -> str:
    lines = ["[portfolio]"]
    for k in v51.PORTFOLIO_FIELDS:
        v = p.get(k)
        if v is None or v == "":
            continue
        if isinstance(v, bool):
            lines.append(f"{k} = {'true' if v else 'false'}")
        elif isinstance(v, (int, float)):
            lines.append(f"{k} = {v:g}")
        else:
            lines.append(f'{k} = "{v}"')
    return "\n".join(lines)


def portfolio_form(current: dict | None) -> None:
    p = dict(current or {})

    def f(key, default=0.0):
        value = v51.num(p.get(key))
        return default if value is None else value

    def d(key):
        value = p.get(key)
        return date.fromisoformat(value) if v51.is_day(str(value or "")) else None

    with st.expander("تعديل محفظتي وبواباتي", expanded=not current):
        with st.form("portfolio_form"):
            st.markdown("**بوابات البقاء**")
            gates_text = ("صفر ديون استهلاكية ولا رافعة مالية", "درع طوارئ من 3 إلى 6 أشهر في حساب منفصل",
                          "المبلغ فائض حقيقي يمكن أن يصل إلى صفر", "دخل ثابت وتحققت من أهلية dagpenger لدى NAV",
                          "سجل القرارات جاهز وأكتب فيه قبل كل عملية")
            gates = [st.checkbox(f"البوابة {i}: {t}", value=v51.boolish(p.get(f"g{i}")), key=f"g{i}")
                     for i, t in enumerate(gates_text, 1)]
            st.markdown("**الخطة**")
            c1, c2, c3 = st.columns(3)
            start = c1.date_input("تاريخ بدء الدستور", value=d("start_date"))
            monthly = c2.number_input("الشراء الدوري الشهري ($)", min_value=0.0, value=f("monthly", 175.0), step=5.0)
            tranche = c3.number_input("قيمة الدفعة المشروطة ($)", min_value=0.0, value=f("tranche", 300.0), step=10.0)
            c1, c2, c3 = st.columns(3)
            total = c1.number_input("عدد الدفعات المشروطة", min_value=0, value=int(f("tranches_total", 3)), step=1)
            done = c2.number_input("الدفعات المنفذة", min_value=0, value=int(f("tranches_done", 0)), step=1)
            last = c3.date_input("تاريخ آخر دفعة مشروطة", value=d("last_tranche"))
            assets = {}
            for k, name in (("btc", "BTC"), ("eth", "ETH"), ("link", "LINK"), ("sol", "SOL")):
                st.markdown(f"**{name}**")
                c1, c2, c3 = st.columns(3)
                levels = [0, 2, 3, 5]
                assets[k] = (
                    c1.number_input(f"عدد وحدات {name}", min_value=0.0, value=f(f"{k}_units"), step=0.0001, format="%.6f"),
                    c2.number_input(f"التكلفة الإجمالية لـ {name} ($)", min_value=0.0, value=f(f"{k}_cost"), step=10.0),
                    c3.selectbox(f"آخر مستوى خروج نفذته في {name}", levels, index=levels.index(int(f(f"{k}_done"))) if int(f(f"{k}_done")) in levels else 0,
                                 format_func=lambda x: "لا شيء بعد" if x == 0 else f"{x}x"),
                )
            st.markdown("**خانة عالية المخاطر**")
            c1, c2, c3, c4 = st.columns(4)
            hr_value = c1.number_input("قيمتها الحالية ($)", min_value=0.0, value=f("hr_value"), step=5.0)
            hr_cost = c2.number_input("تكلفتها ($)", min_value=0.0, value=f("hr_cost"), step=5.0)
            hr_cash = c3.number_input("النقد المتراكم لها ($)", min_value=0.0, value=f("hr_cash"), step=5.0)
            hr_done = c4.selectbox("بيع 50% عند 2x", [0, 2], index=1 if f("hr_done") >= 2 else 0,
                                   format_func=lambda x: "نُفذ" if x else "لم يُنفذ")
            saved = st.form_submit_button("احفظ محفظتي", use_container_width=True)
        if saved:
            new = {"start_date": start.isoformat() if start else "", "monthly": monthly, "tranche": tranche,
                   "tranches_total": int(total), "tranches_done": int(done), "last_tranche": last.isoformat() if last else "",
                   "hr_value": hr_value, "hr_cost": hr_cost, "hr_cash": hr_cash, "hr_done": hr_done}
            for i, g in enumerate(gates, 1):
                new[f"g{i}"] = bool(g)
            for k, (units, cost, lvl) in assets.items():
                new.update({f"{k}_units": units, f"{k}_cost": cost, f"{k}_done": lvl})
            save_portfolio(v51.stamp_portfolio(p, new, datetime.now(UTC).date().isoformat()))
            st.rerun()
        if current:
            if st.button("امسح محفظتي من هذا الهاتف", key="clear_portfolio"):
                clear_portfolio()
                st.rerun()
            st.caption("تُحفظ محفظتك في هذا الهاتف وفي رابط الصفحة فقط، ولا تُرسل إلى أي خادم. لا تشارك رابطاً فيه ‎?p= مع أحد. "
                       "للحفظ على كل أجهزتك: الصق هذا النص في Settings ← Secrets في Streamlit Cloud.")
            st.code(_toml(current), language="toml")


html(ui.CSS)
html(ui_v51.CSS)
html(ui_cycles.CSS)
html(ui_lab.CSS)
for _flag, _mode in (("bridge_save", "save"), ("bridge_clear", "clear")):
    if st.session_state.get(_flag):
        bridge(_mode, st.session_state.pop(_flag) if _mode == "save" else "")
        st.session_state.pop(_flag, None)


@st.fragment(run_every=config.TICKER_SECONDS)
def price_bar() -> None:
    data = collect_all(get_cache(), keys=["coins"], wait=5)
    coins = data["coins"]
    html(ui_v51.ticker(coins.payload or {}, coins if coins.ok else None))


TABS = (("today", "اليوم"), ("account_balance_wallet", "محفظتي"), ("cycle", "الدورات"), ("account_balance", "السندات"),
        ("science", "مختبر الاستراتيجيات"), ("history", "اختبار تاريخي"), ("map", "خريطة الأسعار"),
        ("insights", "مؤشرات المحترفين"), ("show_chart", "الرسوم"), ("database", "المصادر"))


def tab_labels() -> list[str]:
    """Tab names with a Material icon each; plain names on a Streamlit too old to draw icons in labels."""
    try:
        major, minor = (int(x) for x in str(getattr(st, "__version__", "0.0")).split(".")[:2])
        icons = (major, minor) >= (1, 36)
    except ValueError:
        icons = False
    return [f":material/{icon}: {name}" if icons else name for icon, name in TABS]


@st.fragment(run_every=config.REFRESH_SECONDS)
def dashboard() -> None:
    head, action = st.columns([5, 1], vertical_alignment="bottom")
    with action:
        force = st.button("تحديث الآن ↻", key="refresh", help="يطلب كل المصادر من جديد")

    if force:
        with st.spinner("جلب البيانات من جديد…"):
            data = collect_all(get_cache(), force=True, keys=CORE_KEYS, background=CYCLE_KEYS)
    else:
        data = collect_all(get_cache(), keys=CORE_KEYS, background=CYCLE_KEYS)
    now = datetime.now(UTC)
    metrics, ctx = build_metrics(data, now)
    signal = decide(metrics)
    phase = cycle_phase(ctx)

    portfolio = load_portfolio()
    rows = feed.daily_rows(data)
    stables = feed.stablecoins(data)
    prices = feed.prices(data)
    btc = {"price": ctx.get("price"), "ma200": ctx.get("ma200d"), "ma200w": ctx.get("ma200w")}
    alts_daily = data.get("alts")
    res = v51.evaluate(rows, feed.cpi_months(data), stables, portfolio, prices, btc, now,
                       alts_daily.payload if alts_daily and alts_daily.ok and isinstance(alts_daily.payload, dict) else None)
    derivs_f = data.get("derivs")
    derivs = derivs_f.payload if derivs_f and derivs_f.ok else None
    cyc = cycles.build(data, ctx, res["feed"], stables, feed.cpi_months(data), prices)
    bt = run_backtest(data)
    lab_out = run_lab(data)
    alts_f = data.get("alts")
    weights, w_source, left_out = risk.weights_from(res["holdings"] if portfolio else None)
    port_value = res["summary"].get("value_usd") if portfolio else None
    rk = risk.analyse(cyc["btc"], alts_f.payload if alts_f and alts_f.ok else None, weights,
                      port_value, res["summary"].get("usdnok"))
    loading = [k for k in CYCLE_KEYS if data.get(k) is not None and data[k].error == "still loading"]

    with head:
        html(ui.header(data, now))

    tabs = st.tabs(tab_labels())
    with tabs[0]:
        html(ui_v51.rule_card(res["rules"], res["feed"], ctx.get("price")))
        html(ui_cycles.strip(cyc["compass"]))
        left, right = st.columns([1, 1.25], gap="medium")
        with left:
            html(ui_v51.conditions_card(res["rules"], res["feed"]))
        with right:
            html(ui_v51.buy_card(res["dca"]))
        html(ui_v51.switches_card(res["rules"], res["feed"], stables))
        html(ui_v51.manual_card(res["rules"], bool(portfolio)))
        if portfolio and st.button("✓ راجعت الفحوص اليدوية اليوم", key="manual_checked", use_container_width=True):
            save_portfolio({**portfolio, "manual_check": now.date().isoformat()})
            st.rerun()
    with tabs[1]:
        html(ui_v51.portfolio_card(res["summary"], res["holdings"], res["feed"], bool(portfolio), res["rules"]))
        portfolio_form(portfolio)
        html(ui_lab.risk_card(rk, w_source, left_out))
        sizing_tool(port_value, ctx.get("price"))
    with tabs[2]:
        if loading:
            st.caption(f"ما زالت {len(loading)} من مصادر الدورات تُحمّل للمرة الأولى، وتظهر تلقائياً خلال دقيقتين.")
        html(ui_cycles.compass_card(cyc["compass"]))
        html(ui_cycles.clock_card(cyc["clock"], cyc["economy"]))
        html(ui_cycles.liquidity_card(cyc["liquidity"]))
        liquidity_chart(cyc["liquidity"], cyc["btc"])
        left, right = st.columns(2, gap="medium")
        with left:
            html(ui_cycles.economy_card(cyc["economy"]))
        with right:
            html(ui_cycles.risk_card(cyc["risk"]))
        html(ui_cycles.gold_card(cyc["gold"]))
        gold_chart(cyc["gold"])
        html(ui_cycles.miners_card(cyc["miners"]))
        miners_chart(cyc["miners"])
    with tabs[3]:
        html(ui_bonds.bond_card(cyc["bonds"]))
        bond_chart(cyc["bonds"])
    with tabs[4]:
        html(ui_lab.lab_intro())
        if lab_out:
            starts = list(lab_out)
            pick = st.radio("الفترة", starts, index=0, horizontal=True, key="lab_period",
                            format_func=lambda k: lab_out[k]["label"])
            html(ui_lab.lab_results(lab_out.get(pick)))
            html(ui_bonds.lab_verdict(lab_out.get(pick)))
            lab_chart(lab_out.get(pick))
        else:
            html(ui_lab.lab_results(None))
        html(ui_lab.evidence())
    with tabs[6]:
        html(ui_v51.levels_card(res["levels"]))
    with tabs[7]:
        html(ui_v51.pro_kpis(res["feed"], ctx, stables, derivs))
        left, right = st.columns(2, gap="medium")
        with left:
            html(ui.slider("valuation", signal.valuation))
        with right:
            html(ui.slider("weather", signal.weather))
        left, right = st.columns([1.15, 1], gap="medium")
        with left:
            html(ui.matrix(signal, MATRIX))
        with right:
            html(ui.cycle_card(ctx, phase))
        html(ui.data_table(metrics, now))
    with tabs[5]:
        html(ui_cycles.backtest_card(bt))
        backtest_chart(bt)
        if bt:
            with st.expander(f"كل الدفعات ({len(bt['tranches'])})"):
                html(ui_cycles.tranche_table(bt))
    with tabs[8]:
        realized_chart(rows)
        price_chart(ctx)
        fng = data.get("fng_hist")
        bars_chart((fng.payload or [])[-120:] if fng and fng.ok else [], "الخوف والطمع اليومي (الأحمر تحت 15، حد الشرط أ)",
                   "", line=v51.PLAN["fng_max"], red_below=v51.PLAN["fng_max"])
        etf = data.get("etf")
        bars_chart((etf.payload or [])[-90:] if etf and etf.ok else [], "صافي تدفق صناديق BTC الفورية اليومي (مليون $)",
                   "M$", scale=1e-6, red_below=0)
    with tabs[9]:
        html(ui_v51.feed_sources(res["feed"], data))
        html(ui_cycles.cycle_sources(data))
        with st.expander("كيف تُحسب الإشارة · Methodology"):
            html(ui.methodology())
        failures = [f for f in data.values() if f.error]
        if failures:
            with st.expander(f"سجل أخطاء المصادر ({len(failures)})"):
                for fetched in failures:
                    st.code(f"[{fetched.key}] {fetched.status}: {fetched.error}", language=None)
    html(ui.footer())


html(ui.title())
price_bar()
dashboard()
