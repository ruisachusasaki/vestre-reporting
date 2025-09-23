import streamlit as st
import pandas as pd
import numpy as np
import gspread
import base64
import altair as alt
from google.oauth2.service_account import Credentials

st.set_page_config(page_title="Email Metrics Dashboard", layout="wide")

st.markdown(
    """
    <style>
      /* page background */
      .stApp { background:#ffea00; }
      /* make all text black */
      .stApp, .stApp * { color:#000000 !important; }
    </style>
    """,
    unsafe_allow_html=True
)

st.markdown("""
<style>
/* Header bar only */
.custom-header{
  background:#000;                 /* black header bar */
  padding:10px 14px;
  border-radius:8px;
  display:flex;
  align-items:center;
  justify-content:space-between;   /* title left, logo right */
  margin-bottom:10px;
}
.custom-header .header-title{
  color:#ffea00 !important;           /* white title text (overrides global black) */
  font-size:2rem;                /* similar to '##' */
  font-weight:600;
  margin:0;
}
.custom-header .header-logo{
  width:100px; height:100px;         /* 100x100 as requested */
  object-fit:contain;
}
</style>
""", unsafe_allow_html=True)

st.markdown("""
<style>
/* Scorecard style for top st.metric cards */
div[data-testid="stMetric"]{
  background:#FFFFA3;
  border:1px solid #E6DF6A;
  border-radius:10px;
  padding:16px;
}

/* Scorecard style for the 'Best Performing' items */
.scorecard{
  background:#FFFFA3;
  border:1px solid #E6DF6A;
  border-radius:10px;
  padding:12px 14px;
  margin-bottom:8px;
}
.scorecard .label{
  font-weight:600;
  font-size:0.9rem;
  margin-bottom:6px;
}
.scorecard .value{
  font-size:1.2rem;
}
</style>
""", unsafe_allow_html=True)

st.markdown("""
<style>
/* Best Performing section wrapper */
.bp-section{
  background:#B1CCE3;           /* section background */
  border-radius:10px;
  padding:14px 16px;
  margin:8px 0 12px 0;
}
.bp-title{
  font-weight:700;
  margin:0 0 10px 0;
}
/* 4-card grid */
.bp-grid{
  display:grid;
  grid-template-columns:repeat(4, minmax(0,1fr));
  gap:12px;
}
/* Scorecards inside this section ONLY */
.bp-section .scorecard{
  background:#E5FFFF;           /* card background */
  border:1px solid #9BDADA;
  border-radius:10px;
  padding:12px 14px;
}
.bp-section .label{
  font-weight:600;
  font-size:0.9rem;
  margin-bottom:6px;
}
.bp-section .value{
  font-size:1.2rem;
}
/* responsive: 2 columns on narrow screens */
@media (max-width: 900px){
  .bp-grid{ grid-template-columns:repeat(2, minmax(0,1fr)); }
}
</style>
""", unsafe_allow_html=True)

st.markdown("""
<style>
  /* Style the next Streamlit block after each anchor as a green card */
  .graph-card-anchor + div{
    background:#03CC00;
    border-radius:10px !important;
                 /* make inner chart respect rounded corners */
    padding:20px 16px 16px 22px;  /* ↑ more top + left space */
    margin:10px 0 12px 0;
  }
</style>
""", unsafe_allow_html=True)

st.markdown("""
<style>
  /* Style the Altair/Vega-Lite chart container directly */
  div[data-testid="stVegaLiteChart"],
  div[data-testid="stAltairChart"]{
    background-color:#179C60 !important;   /* rgb(23,156,96) */
    border-radius:10px !important;
    padding:20px 20px 22px 22px !important;   /* top right bottom left */
    overflow:hidden;                       /* make inner chart respect the radius */
  }
</style>
""", unsafe_allow_html=True)



# -------------------------------
# Google Sheets auth (read-only)
# -------------------------------
SCOPES = [
    "https://www.googleapis.com/auth/spreadsheets.readonly",
    "https://www.googleapis.com/auth/drive.readonly",
]

if "gcp_service_account" not in st.secrets:
    st.error("Missing gcp_service_account in secrets. Open Settings → Edit secrets and paste the template from README.")
    st.stop()

creds = Credentials.from_service_account_info(
    st.secrets["gcp_service_account"], scopes=SCOPES
)
gc = gspread.authorize(creds)

def get_sheet_url():
    # Accept top-level or inside [gcp_service_account], and both cases
    candidates = []
    # top-level
    candidates.append(st.secrets.get("SPREADSHEET_URL"))
    candidates.append(st.secrets.get("spreadsheet_url"))
    # nested under gcp_service_account
    if "gcp_service_account" in st.secrets:
        candidates.append(st.secrets["gcp_service_account"].get("SPREADSHEET_URL"))
        candidates.append(st.secrets["gcp_service_account"].get("spreadsheet_url"))
    # first non-empty wins
    for v in candidates:
        if v:
            return v
    return None

SPREADSHEET_URL = get_sheet_url()
if not SPREADSHEET_URL:
    st.error(
        "SPREADSHEET_URL not found in secrets.\n"
        "Add it either at the top level or inside [gcp_service_account]."
    )
    st.stop()


try:
    sh = gc.open_by_url(SPREADSHEET_URL)
except Exception as e:
    st.error(f"Could not open the spreadsheet: {e}")
    st.stop()

try:
    ws = sh.worksheet("Master Data")
except Exception:
    st.error('Worksheet "Master Data" not found in the spreadsheet.')
    st.stop()

records = ws.get_all_records()  # Assumes headers in row 1
if not records:
    st.warning("No rows found in 'Master Data'.")
    st.stop()

df = pd.DataFrame.from_records(records)

# -------------------------------
# Validate/normalize columns
# -------------------------------
expected_cols = [
    "MONTH",
    "NEW SUSBCRIBERS",
    "TOTAL SUBSCRIBERS",
    "UNSUBSCRIBES",
    "CONTACT GROWTH",
    "HIGHEST OPENED CAMPAIGN",
    "HIGHEST OPEN RATE",
    "HIGHEST CLICKED CAMPAIGN",
    "HIGHEST CLICK RATE",
    "TOTAL CONTACTS",
    "Sheet Name",
]
missing = [c for c in expected_cols if c not in df.columns]
if missing:
    st.error(f"Missing expected columns in 'Master Data': {missing}")
    st.stop()

num_cols = [
    "NEW SUSBCRIBERS",
    "TOTAL SUBSCRIBERS",
    "UNSUBSCRIBES",
    "TOTAL CONTACTS",
]
for c in num_cols:
    df[c] = pd.to_numeric(df[c], errors="coerce")

def _rate_to_float(x):
    """Accepts '0.5302', '53.02%', '53,02%', '53.02' → returns 0.5302 or NaN."""
    if x is None or (isinstance(x, float) and np.isnan(x)):
        return np.nan
    s = str(x).strip().replace(" ", "")
    had_pct = s.endswith("%")
    if had_pct:
        s = s[:-1]
    s = s.replace(",", ".")
    try:
        val = float(s)
    except:
        return np.nan
    # If it was a % string or a 0–100 percent number, convert to 0–1.
    # If it's already a fraction (<=1), keep as-is.
    if had_pct or val > 1:
        return val / 100.0
    return val

df["HIGHEST OPEN RATE"]  = df["HIGHEST OPEN RATE"].apply(_rate_to_float)
df["HIGHEST CLICK RATE"] = df["HIGHEST CLICK RATE"].apply(_rate_to_float)



# -------------------------------
# Month helpers (English + Spanish)
# -------------------------------
EN_MONTHS = ["January","February","March","April","May","June","July","August","September","October","November","December"]
ES_MONTHS = ["enero","febrero","marzo","abril","mayo","junio","julio","agosto","septiembre","octubre","noviembre","diciembre"]
month_map = {m: i+1 for i, m in enumerate(EN_MONTHS)}
month_map_es = {m: i+1 for i, m in enumerate(ES_MONTHS)}

def month_to_num(m):
    if m is None:
        return None
    s = str(m).strip()
    if s in month_map:
        return month_map[s]
    s_low = s.lower()
    if s_low in month_map_es:
        return month_map_es[s_low]
    return None

df["MONTH_NUM"] = df["MONTH"].apply(month_to_num)

# -------------------------------
# UI Filters
# -------------------------------
# -- Header with right-aligned logo (20x20) --
try:
    with open("assets/vestre_logo.png", "rb") as f:
        logo_b64 = base64.b64encode(f.read()).decode()
    st.markdown(
        f"""
        <div class="custom-header">
          <div class="header-title">Email Performance Dashboard</div>
          <img class="header-logo" src="data:image/png;base64,{logo_b64}" alt="Logo">
        </div>
        """,
        unsafe_allow_html=True
    )
except Exception:
    # Fallback: show header without logo if file isn't present
    st.markdown(
        """
        <div class="custom-header">
          <div class="header-title">Email Performance Dashboard</div>
        </div>
        """,
        unsafe_allow_html=True
    )


left, right = st.columns(2)
with left:
    # Options sorted by natural month order when possible
    month_opts = sorted(
        df["MONTH"].dropna().unique(),
        key=lambda x: (month_to_num(x) or 99, str(x))
    )
    months_selected = st.multiselect("MONTH", options=month_opts, default=month_opts)

with right:
    market_opts = sorted(df["Sheet Name"].dropna().unique())
    markets_selected = st.multiselect("MARKET", options=market_opts, default=market_opts)

flt = df.copy()
if months_selected:
    flt = flt[flt["MONTH"].isin(months_selected)]
if markets_selected:
    flt = flt[flt["Sheet Name"].isin(markets_selected)]

if flt.empty:
    st.warning("No rows match your filters.")
    st.stop()

# -------------------------------
# KPIs
# -------------------------------
new_subs = int(flt["NEW SUSBCRIBERS"].sum(skipna=True))
unsubs = int(flt["UNSUBSCRIBES"].sum(skipna=True))

# Last selected month (by natural order) among the months actually present in filtered data
if months_selected:
    present = [m for m in months_selected if m in flt["MONTH"].unique()]
    last_month = sorted(present, key=lambda x: (month_to_num(x) or 0))[-1] if present else None
else:
    # Fallback: highest MONTH_NUM present in flt
    try:
        last_month = flt.loc[flt["MONTH_NUM"].idxmax(), "MONTH"]
    except Exception:
        last_month = None

if last_month is not None:
    total_subs_last = float(flt.loc[flt["MONTH"] == last_month, "TOTAL SUBSCRIBERS"].sum(skipna=True))
else:
    total_subs_last = float("nan")

# Subscriber Growth = (New - Unsub) / (Total_last - New)
den = total_subs_last - new_subs
growth = np.nan
if den != 0 and not np.isnan(den):
    growth = (new_subs - unsubs) / den

# Best performing (within filtered rows)
if flt["HIGHEST OPEN RATE"].notna().any():
    idx_open = flt["HIGHEST OPEN RATE"].idxmax()
    highest_open_rate = float(flt.loc[idx_open, "HIGHEST OPEN RATE"])
    highest_open_campaign = str(flt.loc[idx_open, "HIGHEST OPENED CAMPAIGN"])
else:
    highest_open_rate = np.nan
    highest_open_campaign = "—"

if flt["HIGHEST CLICK RATE"].notna().any():
    idx_click = flt["HIGHEST CLICK RATE"].idxmax()
    highest_click_rate = float(flt.loc[idx_click, "HIGHEST CLICK RATE"])
    highest_click_campaign = str(flt.loc[idx_click, "HIGHEST CLICKED CAMPAIGN"])
else:
    highest_click_rate = np.nan
    highest_click_campaign = "—"

# -------------------------------
# Layout
# -------------------------------
k1, k2, k3, k4 = st.columns(4)
k1.metric("NEW SUBSCRIBERS", f"{new_subs:,}")
k2.metric("UNSUBSCRIBES", f"{unsubs:,}")
k3.metric("TOTAL SUBSCRIBERS (last month)", f"{int(total_subs_last):,}" if not np.isnan(total_subs_last) else "—")
k4.metric("SUBSCRIBER GROWTH", f"{growth:.2%}" if not np.isnan(growth) else "—")

st.divider()

open_rate_str  = f"{highest_open_rate:.2%}"  if not np.isnan(highest_open_rate)  else "—"
click_rate_str = f"{highest_click_rate:.2%}" if not np.isnan(highest_click_rate) else "—"

st.markdown(f"""
<div class="bp-section">
  <div class="bp-title">Best Performing Market</div>
  <div class="bp-grid">
    <div class="scorecard">
      <div class="label">HIGHEST OPENED CAMPAIGN</div>
      <div class="value">{highest_open_campaign if highest_open_campaign else "—"}</div>
    </div>
    <div class="scorecard">
      <div class="label">HIGHEST OPEN RATE</div>
      <div class="value">{open_rate_str}</div>
    </div>
    <div class="scorecard">
      <div class="label">HIGHEST CLICKED CAMPAIGN</div>
      <div class="value">{highest_click_campaign if highest_click_campaign else "—"}</div>
    </div>
    <div class="scorecard">
      <div class="label">HIGHEST CLICK RATE</div>
      <div class="value">{click_rate_str}</div>
    </div>
  </div>
</div>
""", unsafe_allow_html=True)

# =======================
# Graphs (reflect filters)
# =======================

# Aggregate by month (within the filtered data)
monthly = (
    flt.groupby("MONTH", as_index=False)
       .agg({"NEW SUSBCRIBERS": "sum"})
)

# Natural month order
monthly["MONTH_NUM"] = monthly["MONTH"].apply(month_to_num)
monthly = monthly.sort_values("MONTH_NUM", kind="stable")

# Domain for x so months render left→right in natural order
domain = monthly["MONTH"].tolist()

# Title + green card background + rounded corners
st.markdown('<div class="graph-card-anchor"></div>', unsafe_allow_html=True)

# New Subscribers bar chart (Altair) — months horizontal, green background,
# title styled similar to .bp-title, bars black
chart = (
    alt.Chart(monthly)
      .mark_bar(color="black")
      .encode(
          x=alt.X(
              "MONTH:N",
              sort=domain,
              axis=alt.Axis(
                  title=None,
                  labelAngle=0,                 # months horizontal
                  labelColor="black",
                  tickColor="black",
                  domainColor="black"
              )
          ),
          y=alt.Y(
              "NEW SUSBCRIBERS:Q",
              axis=alt.Axis(
                  title="New Subscribers",
                  labelColor="black",
                  titleColor="black",
                  gridColor="rgba(0,0,0,0.25)"
              )
          )
      )
      .properties(
          title=alt.TitleParams(
              text="New Subscribers",
              fontWeight=700,
              fontSize=20,
              color="black",
              anchor="start",
              offset=10               # a little extra space under the title
          ),
          height=340
      )
      .configure(background="#179C60")  # let the card’s green show through
      .configure_view(stroke=None)
)


st.altair_chart(chart, use_container_width=True)

with st.expander("Show filtered rows"):
    st.dataframe(flt, use_container_width=True)
