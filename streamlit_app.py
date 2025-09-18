import streamlit as st
import pandas as pd
import numpy as np
import gspread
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
# -- Header with logo (right) --
h1, h2 = st.columns([0.8, 0.2])
with h1:
    st.markdown("## Email Performance Dashboard")
##with h2:
    ##st.image("assets/vestre_logo.png", use_column_width=True)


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
    markets_selected = st.multiselect("MARKET (Sheet Name)", options=market_opts, default=market_opts)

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

st.markdown("#### Best Performing Market")
c1, c2, c3, c4 = st.columns(4)
c1.markdown("**HIGHEST OPENED CAMPAIGN**")
c1.write(highest_open_campaign if highest_open_campaign else "—")
c2.markdown("**HIGHEST OPEN RATE**")
c2.write(f"{highest_open_rate:.2%}" if not np.isnan(highest_open_rate) else "—")
c3.markdown("**HIGHEST CLICKED CAMPAIGN**")
c3.write(highest_click_campaign if highest_click_campaign else "—")
c4.markdown("**HIGHEST CLICK RATE**")
c4.write(f"{highest_click_rate:.2%}" if not np.isnan(highest_click_rate) else "—")

with st.expander("Show filtered rows"):
    st.dataframe(flt, use_container_width=True)
