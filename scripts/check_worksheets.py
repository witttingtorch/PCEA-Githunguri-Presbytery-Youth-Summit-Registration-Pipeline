#!/usr/bin/env python3
# scripts/check_worksheets.py
import os, sys, json
from pathlib import Path

try:
    import gspread
    from oauth2client.service_account import ServiceAccountCredentials
except Exception as e:
    print("Missing gspread/oauth2client. Install with: pip install gspread oauth2client", file=sys.stderr)
    raise

CREDENTIALS_JSON = Path("credentials/service_account.json")
MASTER_URL = "https://docs.google.com/spreadsheets/d/1MSgKTgz5LlEJJg9f1TEVcEmzxzEXXOrXAcuejMmIDAI/edit"  # replace if different

if not CREDENTIALS_JSON.exists():
    print("Service account json not found at", CREDENTIALS_JSON, file=sys.stderr)
    sys.exit(2)

scope = ['https://spreadsheets.google.com/feeds', 'https://www.googleapis.com/auth/drive']
creds = ServiceAccountCredentials.from_json_keyfile_name(str(CREDENTIALS_JSON), scope)
client = gspread.authorize(creds)

print("Opening spreadsheet:", MASTER_URL)
sh = client.open_by_url(MASTER_URL)

works = sh.worksheets()
print(f"Found {len(works)} worksheets:")
for ws in works:
    title = ws.title
    vals = ws.get_all_values()
    rows = len(vals)
    cols = len(vals[0]) if vals else 0
    print(f" - Worksheet: '{title}' rows={rows} cols={cols}")
    if rows > 0:
        # show last 3 non-empty rows
        sample = vals[-3:] if rows >= 3 else vals
        print("   last rows (sample):")
        for r in sample:
            print("   ", r)
    print()
