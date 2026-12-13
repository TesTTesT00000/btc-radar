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

from radar import config, feed, ui, ui_v51, v51  # noqa: E402
from radar.cache import DiskCache  # noqa: E402
from radar.collect import collect_all  # noqa: E402
from radar.engine import MATRIX, cycle_phase, decide  # noqa: E402
from radar.metrics import build_metrics  # noqa: E402

UTC = timezone.utc
DARK = dict(template="plotly_dark", paper_bgcolor="#0D131A", plot_bgcolor="#0D131A",
            font=dict(family="IBM Plex Sans Arabic, sans-serif", color="#F3F6F9"),
            margin=dict(l=12, r=12, t=56, b=12), hovermode="x unified",
            legend=dict(orientation="h", x=1, xanchor="right", y=1.0, yanchor="bottom", bgcolor="rgba(0,0,0,0)"))


@st.cache_resource
def get_cache() -> DiskCache:
    return DiskCache(config.CACHE_PATH)


def html(block: str) -> None:
    st.markdown(block, unsafe_allow_html=True)


def show(fig) -> None:
    try:
        st.plotly_chart(fig, width="stretch", config={"displayModeBar": False})
    except TypeError:  # older Streamlit
        st.plotly_chart(fig, use_container_width=True, config={"displayModeBar": False})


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


# ------------------------------------------------------------------ portfolio (session + Secrets)
def load_portfolio() -> dict | None:
    if "portfolio" in st.session_state:
        return st.session_state["portfolio"]
    try:
        saved = st.secrets.get("portfolio")
    except Exception:  # noqa: BLE001 - no secrets file
        saved = None
    return {k: saved[k] for k in saved} if saved else None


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
            saved = st.form_submit_button("احفظ محفظتي")
        if saved:
            new = {"start_date": start.isoformat() if start else "", "monthly": monthly, "tranche": tranche,
                   "tranches_total": int(total), "tranches_done": int(done), "last_tranche": last.isoformat() if last else "",
                   "hr_value": hr_value, "hr_cost": hr_cost, "hr_cash": hr_cash, "hr_done": hr_done}
            for i, g in enumerate(gates, 1):
                new[f"g{i}"] = bool(g)
            for k, (units, cost, lvl) in assets.items():
                new.update({f"{k}_units": units, f"{k}_cost": cost, f"{k}_done": lvl})
                if p.get(f"{k}_peak") is not None:
                    new[f"{k}_peak"] = p[f"{k}_peak"]
            st.session_state["portfolio"] = new
            st.success("تم الحفظ لهذه الجلسة، وكل القواعد تُحسب من جديد.")
            st.rerun(scope="fragment")
        if current:
            st.markdown("لحفظ محفظتك بشكل دائم: افتح إعدادات التطبيق في Streamlit Cloud ← **Secrets**، والصق هذا النص ثم احفظ:")
            st.code(_toml(current), language="toml")


html(ui.CSS)
html(ui_v51.CSS)


@st.fragment(run_every=config.REFRESH_SECONDS)
def dashboard() -> None:
    head, action = st.columns([5, 1], vertical_alignment="bottom")
    with action:
        force = st.button("تحديث الآن ↻", help="يتجاوز الذاكرة المؤقتة ويطلب كل المصادر من جديد")

    with st.spinner("جلب البيانات المباشرة…"):
        data = collect_all(get_cache(), force=force)
    now = datetime.now(UTC)
    metrics, ctx = build_metrics(data, now)
    signal = decide(metrics)
    phase = cycle_phase(ctx)

    portfolio = load_portfolio()
    rows = feed.daily_rows(data)
    stables = feed.stablecoins(data)
    prices = feed.prices(data)
    btc = {"price": ctx.get("price"), "ma200": ctx.get("ma200d"), "ma200w": ctx.get("ma200w")}
    res = v51.evaluate(rows, feed.cpi_months(data), stables, portfolio, prices, btc, now)
    derivs_f = data.get("derivs")
    derivs = derivs_f.payload if derivs_f and derivs_f.ok else None

    with head:
        html(ui.header(data, now))

    tabs = st.tabs(["اليوم", "محفظتي", "خريطة الأسعار", "مؤشرات المحترفين", "الرسوم", "المصادر"])
    with tabs[0]:
        html(ui_v51.rule_card(res["rules"], res["feed"], ctx.get("price")))
        left, right = st.columns([1, 1.25], gap="medium")
        with left:
            html(ui_v51.conditions_card(res["rules"]))
        with right:
            html(ui_v51.buy_card(res["dca"]))
        html(ui_v51.switches_card(res["rules"], res["feed"], stables))
    with tabs[1]:
        html(ui_v51.portfolio_card(res["summary"], res["holdings"], res["feed"], bool(portfolio)))
        portfolio_form(portfolio)
    with tabs[2]:
        html(ui_v51.levels_card(res["levels"]))
    with tabs[3]:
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
    with tabs[4]:
        realized_chart(rows)
        price_chart(ctx)
        fng = data.get("fng_hist")
        bars_chart((fng.payload or [])[-120:] if fng and fng.ok else [], "الخوف والطمع اليومي (الأحمر تحت 15، حد الشرط أ)",
                   "", line=v51.PLAN["fng_max"], red_below=v51.PLAN["fng_max"])
        etf = data.get("etf")
        bars_chart((etf.payload or [])[-90:] if etf and etf.ok else [], "صافي تدفق صناديق BTC الفورية اليومي (مليون $)",
                   "M$", scale=1e-6, red_below=0)
    with tabs[5]:
        html(ui_v51.feed_sources(res["feed"], data))
        with st.expander("كيف تُحسب الإشارة · Methodology"):
            html(ui.methodology())
        failures = [f for f in data.values() if f.error]
        if failures:
            with st.expander(f"سجل أخطاء المصادر ({len(failures)})"):
                for fetched in failures:
                    st.code(f"[{fetched.key}] {fetched.status}: {fetched.error}", language=None)
    html(ui.footer())


dashboard()
