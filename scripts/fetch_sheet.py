from oauth2client.service_account import ServiceAccountCredentials
import gspread
import pandas as pd
import os

# ---- CONFIG ----
CREDENTIALS_FILE = "/home/martin/Documents/presbytrey-analysis/credentials/service_account.json"
MASTER_URL = "https://docs.google.com/spreadsheets/d/1MSgKTgz5LlEJJg9f1TEVcEmzxzEXXOrXAcuejMmIDAI/edit#gid=0"
OUTPUT_CSV = "data/cleaned_master.csv"

def fetch_master():
    print("Connecting to Google Sheets...")

    scope = [
        "https://spreadsheets.google.com/feeds",
        "https://www.googleapis.com/auth/drive"
    ]

    creds = ServiceAccountCredentials.from_json_keyfile_name(CREDENTIALS_FILE, scope)
    client = gspread.authorize(creds)

    print("Opening Master sheet...")
    sh = client.open_by_url(MASTER_URL)

    # Prefer sheet named "Master"
    try:
        ws = sh.worksheet("Master")
        print("Using worksheet: Master")
    except:
        ws = sh.get_worksheet(0)
        print("Master not found, using:", ws.title)

    print("Downloading data...")
    rows = ws.get_all_values()

    if not rows or len(rows) < 2:
        print("❗ WARNING: Master sheet is empty or missing data.")
        return

    df = pd.DataFrame(rows[1:], columns=rows[0])

    # Basic cleaning
    df.replace("", pd.NA, inplace=True)
    df.dropna(how="all", inplace=True)

    os.makedirs("data", exist_ok=True)
    df.to_csv(OUTPUT_CSV, index=False)

    print(f"✅ Saved cleaned file to {OUTPUT_CSV}")
    print("Rows:", len(df))
    print("Columns:", len(df.columns))
    print("Column names:", df.columns.tolist())

    return df

if __name__ == "__main__":
    fetch_master()

