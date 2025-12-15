from oauth2client.service_account import ServiceAccountCredentials
import gspread
import pandas as pd
import os

CREDENTIALS_FILE = "/home/martin/Documents/presbytrey-analysis/credentials/service_account.json"
MASTER_URL = "https://docs.google.com/spreadsheets/d/1MSgKTgz5LlEJJg9f1TEVcEmzxzEXXOrXAcuejMmIDAI/edit#gid=0"
OUTPUT_CSV = "../data/cleaned_master.csv"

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

    try:
        ws = sh.worksheet("Master")
        print("Using worksheet: Master")
    except:
        ws = sh.get_worksheet(0)
        print("Master tab not found, using:", ws.title)

    print("Downloading rows...")
    rows = ws.get_all_values()

    if len(rows) < 2:
        print("❗ No data found in sheet.")
        return

    df = pd.DataFrame(rows[1:], columns=rows[0])

    os.makedirs("../data", exist_ok=True)
    df.to_csv(OUTPUT_CSV, index=False)

    print("✅ Saved cleaned Master data to:", OUTPUT_CSV)
    print("Rows:", len(df), "Columns:", len(df.columns))
    return df

if __name__ == "__main__":
    fetch_master()
