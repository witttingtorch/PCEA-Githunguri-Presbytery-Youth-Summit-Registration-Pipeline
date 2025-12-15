#!/usr/bin/env python3
"""
Fetch -> Clean -> Sentiment -> Summaries pipeline.

Saves:
 - data/cleaned_master.csv        (raw fetch from Master worksheet using get_all_records)
 - data/cleaned_responses.csv     (normalized/cleaned)
 - data/cleaned_with_sentiment.csv (cleaned + sentiment columns)
 - data/summaries/*.csv           (counts by congregation, payment, health, sentiment by congregation)
"""

import os
import sys
import json
from pathlib import Path
import pandas as pd

# Google sheets
try:
    import gspread
    from oauth2client.service_account import ServiceAccountCredentials
except Exception:
    gspread = None

# sentiment
try:
    from vaderSentiment.vaderSentiment import SentimentIntensityAnalyzer
    analyzer = SentimentIntensityAnalyzer()
except Exception:
    analyzer = None

# ------------------- CONFIG -------------------
CREDENTIALS = Path("credentials/service_account.json")
MASTER_URL = "https://docs.google.com/spreadsheets/d/1MSgKTgz5LlEJJg9f1TEVcEmzxzEXXOrXAcuejMmIDAI/edit"  # <- replace if different
WORKSHEET_NAME = "Master"   # exact worksheet/tab name to fetch
DATA_DIR = Path("data")
SUM_DIR = DATA_DIR / "summaries"

# canonical column names mapping (adjust if your sheet names differ)
RENAME_MAP = {
    'age *': 'Age group',
    'age': 'Age group',
    'Kindly state the mode of payment you used *': 'Mode of payment',
    'Kindly state the mode of payment you used': 'Mode of payment',
    'Personal contact/ Mobile Number *': 'Personal contact',
    'Personal contact/ Mobile Number': 'Personal contact',
    'Next of kin  *': 'Next of kin',
    'Next of kin': 'Next of kin',
    'Contact of the Next of Kin *': 'Next of kin contact',
    'Contact of the Next of Kin': 'Next of kin contact',
    'Do you have any pre -existing health Condition? *': 'Preexisting health condition',
    'Do you have any pre -existing health Condition?': 'Preexisting health condition',
    'Are you from PCEA Githunguri Presbytery *': 'From PCEA Githunguri Presbytery',
    'Are you from PCEA Githunguri Presbytery': 'From PCEA Githunguri Presbytery',
    'If "Yes" kindly state the Congregation you come from? *': 'Congregation (if Githunguri)',
    'If "Yes" kindly state the Congregation you come from?': 'Congregation (if Githunguri)',
    'If you are visitor Kindly state your Church/Parish/presbytery/(NB-only for those outside Githunguri Presbytery)': 'Visitor church (if outside Githunguri)',
    'Do you partake the Holy communion? *': 'Partake Holy Communion',
    'Do you partake the Holy communion?': 'Partake Holy Communion',
    "Your name? *": "Your name",
    "Your name?": "Your name",
}

# output paths
OUT_MASTER = DATA_DIR / "cleaned_master.csv"
OUT_CLEAN = DATA_DIR / "cleaned_responses.csv"
OUT_SENT = DATA_DIR / "cleaned_with_sentiment.csv"

# ------------------- UTIL -------------------
def ensure_dirs():
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    SUM_DIR.mkdir(parents=True, exist_ok=True)

def exit_err(msg):
    print("ERROR:", msg, file=sys.stderr)
    sys.exit(1)

# ------------------- FETCH -------------------
def fetch_master_sheet():
    if gspread is None:
        exit_err("gspread/oauth2client not installed. Install: pip install gspread oauth2client")

    if not CREDENTIALS.exists():
        exit_err(f"Service account JSON not found at {CREDENTIALS}. Put your JSON there and share the sheet with its client_email.")

    scope = ['https://spreadsheets.google.com/feeds', 'https://www.googleapis.com/auth/drive']
    creds = ServiceAccountCredentials.from_json_keyfile_name(str(CREDENTIALS), scope)
    client = gspread.authorize(creds)

    print("Opening spreadsheet:", MASTER_URL)
    sh = client.open_by_url(MASTER_URL)

    # choose worksheet explicitly
    ws = None
    try:
        ws = sh.worksheet(WORKSHEET_NAME)
        print(f"Opened worksheet: {WORKSHEET_NAME}")
    except Exception:
        print(f"Worksheet '{WORKSHEET_NAME}' not found, falling back to first worksheet", file=sys.stderr)
        ws = sh.get_worksheet(0)
        print("Opened worksheet (fallback):", ws.title)

    # prefer get_all_records (uses first row as header)
    records = ws.get_all_records()
    if not records:
        # fallback to get_all_values to reconstruct DataFrame
        vals = ws.get_all_values()
        if not vals or len(vals) < 2:
            exit_err("No rows found in worksheet")
        df = pd.DataFrame(vals[1:], columns=[c.strip() for c in vals[0]])
    else:
        df = pd.DataFrame.from_records(records)

    print(f"Fetched rows: {len(df)} cols: {len(df.columns)}")
    ensure_dirs()
    df.to_csv(OUT_MASTER, index=False)
    print(f"WROTE {OUT_MASTER} rows={len(df)} cols={len(df.columns)}")
    return df

# ------------------- CLEAN -------------------
def normalize_and_clean(df):
    df = df.copy()
    # strip column names
    df.columns = [c.strip() if isinstance(c, str) else c for c in df.columns]

    # rename known variants
    rename_map = {k: v for k, v in RENAME_MAP.items() if k in df.columns}
    if rename_map:
        df = df.rename(columns=rename_map)

    # Trim whitespace on string columns
    for col in df.columns:
        if df[col].dtype == object:
            df[col] = df[col].astype(str).str.strip()

    # Normalize congregation column names if present (helps grouping/search)
    cong_candidates = [
        'If "Yes" kindly state the Congregation you come from?',
        'Congregation (if Githunguri)',
        'Congregation (if Githunguri)'
    ]
    for c in cong_candidates:
        if c in df.columns:
            df[c] = df[c].astype(str).str.strip().str.replace(r'\s+', ' ', regex=True).str.title()

    # Normalize From PCEA yes/no
    key = 'From PCEA Githunguri Presbytery'
    if key not in df.columns:
        key = 'From PCEA Githunguri Presbytery'  # fallback names
    if key in df.columns:
        def norm_yesno(x):
            if not isinstance(x, str) or x.strip() == "":
                return ""
            x2 = x.strip().lower()
            if x2.startswith('y'): return 'Yes'
            if x2.startswith('n'): return 'No'
            return x
        df[key] = df[key].apply(norm_yesno)

    # Fix common header variants: ensure a canonical 'Expectation' column variable present
    if "What is your expectation from the Summit?" in df.columns:
        df = df.rename(columns={"What is your expectation from the Summit?": "Expectation"})
    if "What is your expectation from the Summit" in df.columns:
        df = df.rename(columns={"What is your expectation from the Summit": "Expectation"})

    # final save
    df.to_csv(OUT_CLEAN, index=False)
    print(f"Saved cleaned responses to {OUT_CLEAN} rows={len(df)} cols={len(df.columns)}")
    return df

# ------------------- SENTIMENT -------------------
def compute_sentiment(df):
    if analyzer is None:
        print("vaderSentiment not installed; skipping sentiment. Install: pip install vaderSentiment")
        return df

    text_col = None
    # find expectation text column
    for candidate in ["Expectation", "What is your expectation from the Summit?", "What is your expectation from the Summit"]:
        if candidate in df.columns:
            text_col = candidate
            break

    if text_col is None:
        print("No expectation column found for sentiment. Skipping.")
        return df

    texts = df[text_col].fillna("").astype(str)
    scores = texts.apply(lambda t: analyzer.polarity_scores(t) if t.strip() else {"neg":0,"neu":1,"pos":0,"compound":0})
    # expand into columns
    sent_df = pd.DataFrame(list(scores))
    df2 = pd.concat([df.reset_index(drop=True), sent_df.reset_index(drop=True)], axis=1)
    df2.to_csv(OUT_SENT, index=False)
    print(f"Saved sentiment-enhanced CSV to {OUT_SENT} rows={len(df2)}")
    return df2

# ------------------- SUMMARIES -------------------
def write_summaries(df):
    # choose congregation column (first match)
    cong_col = None
    for c in ['If "Yes" kindly state the Congregation you come from?','Congregation (if Githunguri)','Congregation (if Githunguri)']:
        if c in df.columns:
            cong_col = c
            break

    # payment
    payment_col = None
    for c in ['Mode of payment','Kindly state the mode of payment you used','Kindly state the mode of payment you used *']:
        if c in df.columns:
            payment_col = c
            break

    health_col = None
    for c in ['Preexisting health condition','Do you have any pre -existing health Condition?','Do you have any pre -existing health Condition? *']:
        if c in df.columns:
            health_col = c
            break

    # write counts by congregation
    if cong_col:
        by_cong = df[cong_col].fillna("Unknown").astype(str).str.strip().value_counts().reset_index()
        by_cong.columns = ["Congregation","count"]
        by_cong.to_csv(SUM_DIR / "counts_by_congregation.csv", index=False)
        print("WROTE summary:", SUM_DIR / "counts_by_congregation.csv")
    else:
        print("No congregation column found; skipping counts_by_congregation")

    # payment
    if payment_col:
        by_pay = df[payment_col].fillna("Unknown").astype(str).str.strip().value_counts().reset_index()
        by_pay.columns = ["Mode of payment","count"]
        by_pay.to_csv(SUM_DIR / "counts_by_payment.csv", index=False)
        print("WROTE summary:", SUM_DIR / "counts_by_payment.csv")
    else:
        print("No payment column found; skipping counts_by_payment")

    # health
    if health_col:
        by_health = df[health_col].fillna("Unknown").astype(str).str.strip().value_counts().reset_index()
        by_health.columns = ["Health condition","count"]
        by_health.to_csv(SUM_DIR / "counts_by_health.csv", index=False)
        print("WROTE summary:", SUM_DIR / "counts_by_health.csv")
    else:
        print("No health column found; skipping counts_by_health")

    # sentiment summary by congregation (if sentiment was computed)
    if "compound" in df.columns and cong_col:
        grp = df.groupby(cong_col)["compound"].agg(["mean","count"]).reset_index().rename(columns={"mean":"avg_compound","count":"n"})
        grp.to_csv(SUM_DIR / "sentiment_summary_by_congregation.csv", index=False)
        print("WROTE summary:", SUM_DIR / "sentiment_summary_by_congregation.csv")

# ------------------- MAIN -------------------
def main():
    ensure_dirs()
    print("Starting pipeline...")

    # fetch (overwrites OUT_MASTER)
    df_raw = fetch_master_sheet()

    # quick check
    print("Raw fetch shape:", df_raw.shape)
    if len(df_raw) < 10:
        print("Warning: fetched few rows (<10). Check worksheet name and share permissions.")

    # clean/normalize
    df_clean = normalize_and_clean(df_raw)

    # sentiment (optional)
    df_sent = compute_sentiment(df_clean)

    # summaries
    write_summaries(df_sent)

    print("Pipeline finished.")
    print("Files written:")
    print(" -", OUT_MASTER)
    print(" -", OUT_CLEAN)
    if analyzer is not None:
        print(" -", OUT_SENT)
    print(" -", SUM_DIR)

if __name__ == "__main__":
    main()
