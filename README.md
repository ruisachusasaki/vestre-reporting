# Streamlit Dashboard (Google Sheets → Email KPIs)

Reads your Google Sheet (tab **"Master Data"**) and shows a shareable dashboard with filters and KPIs:
1) New Subscribers
2) Unsubscribers
3) **Total Subscribers (last month selected)**
4) Subscriber Growth = (New − Unsub) / (Total_last_month − New)
5) Highest Opened Campaign + Highest Open Rate
6) Highest Clicked Campaign + Highest Click Rate

## Sheet requirements (do not change your data)
- Tab name: **Master Data**
- Headers (exact):
  MONTH, NEW SUSBCRIBERS, TOTAL SUBSCRIBERS, UNSUBSCRIBES, CONTACT GROWTH,
  HIGHEST OPENED CAMPAIGN, HIGHEST OPEN RATE, HIGHEST CLICKED CAMPAIGN,
  HIGHEST CLICK RATE, TOTAL CONTACTS, Sheet Name

## Deploy on Streamlit Community Cloud

### 1) Create GitHub repo (web only)
- Go to GitHub → New repository → name it (e.g., `email-kpi-dashboard`) → Public → Create.
- Click **Add file → Create new file**:
  - Name: `app.py` → paste the `app.py` code → **Commit**.
  - Repeat for `requirements.txt` and `README.md`.

### 2) Service account (Google)
- In Google Cloud Console:
  - Create project → Enable **Google Sheets API** and **Google Drive API**.
  - Create **Service Account** → create **JSON key** (download).
- Copy the **service account email** (`…@….iam.gserviceaccount.com`) and **share your Google Sheet** with it as **Viewer**.

### 3) Deploy
- Go to https://share.streamlit.io → Sign in with GitHub → **New app**.
- Select your repo, branch (`main`), and **main file** (`app.py`) → Deploy.
- Open app **Settings → Edit secrets**, paste:

```toml
[gcp_service_account]
type = "service_account"
project_id = "YOUR_PROJECT_ID"
private_key_id = "YOUR_PRIVATE_KEY_ID"
private_key = "-----BEGIN PRIVATE KEY-----\nYOUR_KEY_WITH_\\n_LINE_BREAKS\n-----END PRIVATE KEY-----\n"
client_email = "YOUR_SERVICE_ACCOUNT_EMAIL"
client_id = "YOUR_CLIENT_ID"
token_uri = "https://oauth2.googleapis.com/token"

SPREADSHEET_URL = "https://docs.google.com/spreadsheets/d/YOUR_SHEET_ID/edit"
