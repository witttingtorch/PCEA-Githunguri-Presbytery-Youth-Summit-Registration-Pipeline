import gspread
from oauth2client.service_account import ServiceAccountCredentials

# === ABSOLUTE PATH TO YOUR SERVICE ACCOUNT JSON ===
CREDENTIALS_FILE = "/home/martin/Documents/presbytrey-analysis/credentials/service_account.json"

# === IMPORTANT ===
# THIS MUST BE A GOOGLE **SPREADSHEET** URL, NOT A GOOGLE FORM URL
SPREADSHEET_URL = "https://docs.google.com/spreadsheets/d/1MSgKTgz5LlEJJg9f1TEVcEmzxzEXXOrXAcuejMmIDAI/edit?gid=0#gid=0"

# === Authenticate ===
scope = [
    "https://spreadsheets.google.com/feeds",
    "https://www.googleapis.com/auth/drive"
]
creds = ServiceAccountCredentials.from_json_keyfile_name(CREDENTIALS_FILE, scope)
client = gspread.authorize(creds)

# === Open Spreadsheet ===
ss = client.open_by_url(SPREADSHEET_URL)

# === Print Worksheet Names ===
print("SUCCESS! Worksheets found:")
for ws in ss.worksheets():
    print(" -", ws.title)
