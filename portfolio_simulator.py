import streamlit as st
import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
import matplotlib.ticker as mticker
import pycountry
from datetime import datetime
from io import BytesIO
from matplotlib.backends.backend_pdf import PdfPages

# ── Page config ──────────────────────────────────────────────────────────────
st.set_page_config(
    page_title="Portfolio Simulator",
    page_icon="📈",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ── Custom CSS ────────────────────────────────────────────────────────────────
st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=Playfair+Display:wght@400;700&family=DM+Sans:wght@300;400;500&family=Righteous&display=swap');

html, body, [class*="css"] {
    font-family: 'DM Sans', sans-serif;
}
h1, h2, h3 {
    font-family: 'Playfair Display', serif;
}

/* Sidebar */
section[data-testid="stSidebar"] {
    background: linear-gradient(160deg, #0f1923 0%, #1a2e45 100%);
    border-right: 1px solid #1e3a5a;
}
section[data-testid="stSidebar"] * {
    color: #d4e4f7 !important;
}
section[data-testid="stSidebar"] .stSelectbox label,
section[data-testid="stSidebar"] .stNumberInput label,
section[data-testid="stSidebar"] .stTextInput label,
section[data-testid="stSidebar"] .stRadio label {
    color: #8ab4d4 !important;
    font-size: 0.78rem;
    letter-spacing: 0.08em;
    text-transform: uppercase;
    font-weight: 500;
}
section[data-testid="stSidebar"] h2 {
    color: #1a1a1a !important;
    font-family: 'Righteous', sans-serif !important;
    font-size: 1.1rem;
    margin-top: 1.2rem;
    border-bottom: 1px solid #1e3a5a;
    padding-bottom: 0.4rem;
}

/* Main area */
.main { background: #f7f9fc; }

/* Metric cards */
.metric-card {
    background: white;
    border-radius: 16px;
    padding: 1.6rem 1.8rem;
    box-shadow: 0 2px 16px rgba(0,0,0,0.07);
    border-left: 5px solid;
    margin-bottom: 0.5rem;
}
.metric-card.total   { border-color: #1a5276; }
.metric-card.capital { border-color: #2e86c1; }
.metric-card.gains   { border-color: #1abc9c; }
.metric-label {
    font-size: 0.72rem;
    text-transform: uppercase;
    letter-spacing: 0.1em;
    color: #7f8c8d;
    font-weight: 600;
    margin-bottom: 0.3rem;
}
.metric-value {
    font-family: 'Playfair Display', serif;
    font-size: 2rem;
    font-weight: 700;
    color: #1a2e45;
    line-height: 1.1;
}
.metric-sub {
    font-size: 0.8rem;
    color: #95a5a6;
    margin-top: 0.3rem;
}

/* Client badge */
.client-badge {
    background: linear-gradient(135deg, #1a2e45, #1a5276);
    border-radius: 12px;
    padding: 1.2rem 1.6rem;
    color: white;
    margin-bottom: 1.5rem;
}
.client-badge .name {
    font-family: 'Playfair Display', serif;
    font-size: 1.4rem;
    font-weight: 700;
}
.client-badge .detail {
    font-size: 0.82rem;
    color: #8ab4d4;
    margin-top: 0.2rem;
}

/* Run button */
div.stButton > button {
    background: linear-gradient(135deg, #1a5276, #1abc9c);
    color: white;
    border: none;
    border-radius: 10px;
    padding: 0.65rem 2rem;
    font-family: 'DM Sans', sans-serif;
    font-weight: 600;
    font-size: 0.95rem;
    width: 100%;
    letter-spacing: 0.04em;
    transition: opacity 0.2s;
}
div.stButton > button:hover { opacity: 0.88; }
</style>
""", unsafe_allow_html=True)

# ── Country list ──────────────────────────────────────────────────────────────
country_list = sorted([c.name for c in pycountry.countries])

# ── Sidebar ───────────────────────────────────────────────────────────────────
with st.sidebar:
    st.markdown("## 👤 Client Information")
    col1, col2 = st.columns(2)
    with col1:
        first_name = st.text_input("First Name", placeholder="Jane")
    with col2:
        last_name  = st.text_input("Last Name",  placeholder="Doe")

    address = st.text_input("Address", placeholder="123 Main St, City")
    country = st.selectbox("Country of Origin", country_list,
                           index=country_list.index("France") if "France" in country_list else 0)

    st.markdown("## 💰 Investment Parameters")
    initial_capital = st.number_input(
        "Initial Capital (XOF)", min_value=0.0, value=10_000.0,
        step=500.0, format="%.2f"
    )

    st.markdown("**Periodic Contribution**")
    freq = st.radio(
        "Contribution Frequency",
        ["Monthly", "Quarterly", "Yearly"],
        horizontal=True,
        label_visibility="collapsed"
    )
    periodic_payment = st.number_input(
        f"{freq} Deposit (XOF)", min_value=0.0, value=500.0,
        step=100.0, format="%.2f"
    )

    annual_rate = st.number_input(
        "Annual Rate of Return (%)", min_value=0.0, max_value=100.0,
        value=7.0, step=0.1, format="%.2f"
    )
    years = st.number_input(
        "Investment Duration (Years)", min_value=1, max_value=50,
        value=20, step=1
    )

    st.markdown("---")
    run = st.button("▶  Run Simulation")

# ── FV helpers ────────────────────────────────────────────────────────────────
freq_map = {"Monthly": 12, "Quarterly": 4, "Yearly": 1}
n_per_year = freq_map[freq]

def compute_fv(pv, pmt, r_annual, n_per_yr, yrs):
    """Excel-style FV: FV = PV*(1+r)^n + PMT*[((1+r)^n-1)/r]"""
    r = r_annual / 100 / n_per_yr
    n = int(n_per_yr * yrs)
    if r == 0:
        return pv + pmt * n
    return pv * (1 + r) ** n + pmt * ((1 + r) ** n - 1) / r

def yearly_schedule(pv, pmt, r_annual, n_per_yr, yrs):
    r = r_annual / 100 / n_per_yr
    records = []
    balance = pv
    total_contributed = pv
    for yr in range(1, int(yrs) + 1):
        for _ in range(n_per_yr):
            balance = balance * (1 + r) + pmt if r != 0 else balance + pmt
            total_contributed += pmt
        records.append({
            "Year": yr,
            "Total Portfolio (XOF)": balance,
            "Capital Contributed (XOF)": total_contributed,
            "Investment Gains (XOF)": balance - total_contributed,
        })
    return pd.DataFrame(records)


def create_growth_figure(df):
    fig, ax = plt.subplots(figsize=(9, 4.5))
    fig.patch.set_facecolor("white")
    ax.set_facecolor("#f7f9fc")

    yrs_x = df["Year"].values
    cap = df["Capital Contributed (XOF)"].values
    port = df["Total Portfolio (XOF)"].values

    ax.fill_between(yrs_x, cap, alpha=0.25, color="#2e86c1", label="Capital Contributed")
    ax.fill_between(yrs_x, cap, port, alpha=0.35, color="#1abc9c", label="Investment Gains")
    ax.plot(yrs_x, port, color="#1a5276", linewidth=2.5, label="Total Portfolio")
    ax.plot(yrs_x, cap, color="#2e86c1", linewidth=1.8, linestyle="--")

    ax.yaxis.set_major_formatter(mticker.FuncFormatter(lambda x, _: f"XOF{x:,.0f}"))
    ax.set_xlabel("Year", fontsize=10, color="#7f8c8d")
    ax.set_ylabel("Value (XOF)", fontsize=10, color="#7f8c8d")
    ax.set_title("Portfolio Growth Over Time", fontsize=13,
                 fontfamily="serif", color="#1a2e45", pad=12)
    ax.tick_params(colors="#7f8c8d", labelsize=9)
    ax.spines[["top", "right"]].set_visible(False)
    ax.spines[["left", "bottom"]].set_color("#d0d8e0")
    ax.legend(fontsize=9, framealpha=0.7, loc="upper left")
    ax.grid(axis="y", linestyle="--", alpha=0.4, color="#c0cdd8")
    fig.tight_layout()
    return fig


def create_pie_figure(total_capital, total_gains):
    fig, ax = plt.subplots(figsize=(4, 4))
    fig.patch.set_facecolor("white")
    wedges, texts, autotexts = ax.pie(
        [total_capital, total_gains],
        labels=["Capital", "Gains"],
        colors=["#2e86c1", "#1abc9c"],
        explode=[0.03, 0.03],
        autopct="%1.1f%%",
        startangle=90,
        textprops={"fontsize": 10},
        wedgeprops={"linewidth": 1.5, "edgecolor": "white"},
    )
    for at in autotexts:
        at.set_color("white")
        at.set_fontweight("bold")
    ax.set_title("Portfolio\nBreakdown", fontsize=12,
                 fontfamily="serif", color="#1a2e45")
    fig.tight_layout()
    return fig


def create_pdf_summary(first_name, last_name, address, country, initial_capital,
                       periodic_payment, freq, annual_rate, years,
                       fv, total_capital, total_gains, df):
    buffer = BytesIO()
    with PdfPages(buffer) as pdf:
        summary_fig = plt.figure(figsize=(8.27, 11.69))
        summary_fig.patch.set_facecolor("white")
        summary_title = "Portfolio Simulation Summary"
        summary_fig.text(0.5, 0.94, summary_title,
                         ha="center", va="center", fontsize=22, weight="bold",
                         color="#1a2e45")

        summary_fig.text(0.05, 0.88, f"Nom: {first_name.strip().title()} {last_name.strip().upper()}", fontsize=12)
        summary_fig.text(0.05, 0.855, f"Adresse: {address.strip() or '—'}", fontsize=12)
        summary_fig.text(0.05, 0.83, f"Pays: {country}", fontsize=12)
        summary_fig.text(0.05, 0.79, "Paramètres d'investissement", fontsize=13, weight="bold")
        summary_fig.text(0.05, 0.765, f"Capital initial: XOF {initial_capital:,.2f}", fontsize=11)
        summary_fig.text(0.05, 0.745, f"Versement {freq}: XOF {periodic_payment:,.2f}", fontsize=11)
        summary_fig.text(0.05, 0.725, f"Taux annuel attendu: {annual_rate:.2f}%", fontsize=11)
        summary_fig.text(0.05, 0.705, f"Durée: {years} an{'s' if years > 1 else ''}", fontsize=11)

        summary_fig.text(0.05, 0.665, "Résultats de simulation", fontsize=13, weight="bold")
        summary_fig.text(0.05, 0.645, f"Valeur finale du portefeuille: XOF {fv:,.2f}", fontsize=11)
        summary_fig.text(0.05, 0.625, f"Capital total investi: XOF {total_capital:,.2f}", fontsize=11)
        summary_fig.text(0.05, 0.605, f"Gains: XOF {total_gains:,.2f}", fontsize=11)
        gain_pct = (total_gains / total_capital * 100) if total_capital > 0 else 0
        summary_fig.text(0.05, 0.585, f"Retour sur capital investi: {gain_pct:.1f}%", fontsize=11)

        summary_fig.text(0.05, 0.54, "Faits saillants annuels", fontsize=13, weight="bold")
        latest = df.iloc[-1]
        summary_fig.text(0.05, 0.515,
                         f"Après {years} ans, le portefeuille dépasse XOF {latest['Total Portfolio (XOF)']:,.2f}.", fontsize=11)
        summary_fig.text(0.05, 0.495,
                         f"Capital total investi: XOF {latest['Capital Contributed (XOF)']:,.2f}.", fontsize=11)
        summary_fig.text(0.05, 0.47,
                         "Ce rapport est basé sur un taux de rendement constant et est fourni à titre indicatif.", fontsize=10, color="#555555")

        pdf.savefig(summary_fig)
        plt.close(summary_fig)

        pdf.savefig(create_growth_figure(df))
        plt.close()

        pdf.savefig(create_pie_figure(total_capital, total_gains))
        plt.close()

        table_fig = plt.figure(figsize=(8.27, 11.69))
        table_fig.patch.set_facecolor("white")
        ax = table_fig.add_subplot(111)
        ax.axis("off")
        table_data = df.head(10).copy()
        table_data["Total Portfolio (XOF)"] = table_data["Total Portfolio (XOF)"].map(lambda x: f"XOF {x:,.2f}")
        table_data["Capital Contributed (XOF)"] = table_data["Capital Contributed (XOF)"].map(lambda x: f"XOF {x:,.2f}")
        table = ax.table(
            cellText=table_data.values,
            colLabels=table_data.columns,
            cellLoc="center",
            loc="center",
            colColours=["#f0f4f8"] * len(table_data.columns),
        )
        table.auto_set_font_size(False)
        table.set_fontsize(9)
        table.scale(1, 1.8)
        ax.set_title("Tableau année par année", pad=20, fontweight="bold", fontsize=14)
        pdf.savefig(table_fig)
        plt.close(table_fig)

    buffer.seek(0)
    return buffer.read()
# ── Main ──────────────────────────────────────────────────────────────────────
st.markdown("# Portfolio Simulator")
st.markdown("*Future Value projection with periodic contributions*")
st.markdown("---")

if not run:
    st.info("👈  Fill in the parameters in the sidebar and click **Run Simulation**.")
    st.stop()

if not first_name.strip() or not last_name.strip():
    st.warning("Please enter the client's first and last name.")
    st.stop()

# Compute results
fv            = compute_fv(initial_capital, periodic_payment, annual_rate, n_per_year, years)
n_total       = int(n_per_year * years)
total_capital = initial_capital + periodic_payment * n_total
total_gains   = fv - total_capital
df            = yearly_schedule(initial_capital, periodic_payment, annual_rate, n_per_year, years)

# Client badge
st.markdown(f"""
<div class="client-badge">
  <div class="name">{first_name.strip().title()} {last_name.strip().upper()}</div>
  <div class="detail">📍 {address.strip() or "—"}  &nbsp;·&nbsp;  🌍 {country}</div>
</div>
""", unsafe_allow_html=True)

# KPI cards
c1, c2, c3 = st.columns(3)
with c1:
    st.markdown(f"""
    <div class="metric-card total">
      <div class="metric-label">Final Portfolio Value</div>
      <div class="metric-value">XOF {fv:,.0f}</div>
      <div class="metric-sub">After {years} year{'s' if years > 1 else ''}</div>
    </div>""", unsafe_allow_html=True)
with c2:
    st.markdown(f"""
    <div class="metric-card capital">
      <div class="metric-label">Capital Contributed</div>
      <div class="metric-value">XOF {total_capital:,.0f}</div>
      <div class="metric-sub">Initial + {n_total:,} {freq.lower()} deposits</div>
    </div>""", unsafe_allow_html=True)
with c3:
    gain_pct = (total_gains / total_capital * 100) if total_capital > 0 else 0
    st.markdown(f"""
    <div class="metric-card gains">
      <div class="metric-label">Investment Gains</div>
      <div class="metric-value">XOF {total_gains:,.0f}</div>
      <div class="metric-sub">+{gain_pct:.1f}% return on contributed capital</div>
    </div>""", unsafe_allow_html=True)

st.markdown("---")

# Charts
col_chart, col_pie = st.columns([3, 1.4])

with col_chart:
    fig = create_growth_figure(df)
    st.pyplot(fig)
    plt.close(fig)

with col_pie:
    fig2 = create_pie_figure(total_capital, total_gains)
    st.pyplot(fig2)
    plt.close(fig2)

# Year-by-year table
st.markdown("### 📋 Year-by-Year Schedule")
display_df = df.copy()
for col in ["Total Portfolio (XOF)", "Capital Contributed (XOF)", "Investment Gains (XOF)"]:
    display_df[col] = display_df[col].apply(lambda x: f"XOF {x:,.2f}")
st.dataframe(display_df, use_container_width=True, hide_index=True)

# Download
csv = df.to_csv(index=False).encode("utf-8")
pdf_bytes = create_pdf_summary(
    first_name, last_name, address, country,
    initial_capital, periodic_payment, freq, annual_rate, years,
    fv, total_capital, total_gains, df
)

col_csv, col_pdf = st.columns(2)
with col_csv:
    st.download_button(
        "⬇  Download Schedule as CSV",
        data=csv,
        file_name=f"portfolio_{last_name.strip().lower()}_{first_name.strip().lower()}.csv",
        mime="text/csv",
    )
with col_pdf:
    st.download_button(
        "⬇  Télécharger le résumé PDF",
        data=pdf_bytes,
        file_name=f"simulation_resume_{last_name.strip().lower()}_{first_name.strip().lower()}.pdf",
        mime="application/pdf",
    )

st.markdown("---")
st.markdown(
    "<p style='text-align:center;color:#aab;font-size:0.78rem;'>"
    "Simulation based on constant rate of return — for illustrative purposes only.</p>",
    unsafe_allow_html=True,
)
