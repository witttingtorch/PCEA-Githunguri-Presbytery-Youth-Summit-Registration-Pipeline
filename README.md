# PCEA Githunguri Presbytery Youth Summit Registration Pipeline

> **Pro bono automated registration pipeline for 1,000+ youth delegates across PCEA Githunguri Presbytery — reducing check-in processing from hours to minutes.**

Built and maintained by **Moses Martin Njuguna Gikonyo**, Youth Chairman, PCEA Githunguri Presbytery.

---

## Overview

Every year, the PCEA Githunguri Presbytery Youth Summit brought together over 1,000 young delegates from congregations across the presbytery. Registration had historically been a manual, paper-based process that took hours to complete.

This pipeline was built as a community contribution — combining data engineering with grassroots leadership — to fully automate delegate registration, verification, and reporting. What used to take hours now runs in minutes.

---

## What the Pipeline Does

```
Google Forms (per congregation)
        ↓
Google Sheets (11 congregation spreadsheets)
        ↓
Google Apps Script → Master Sheet (combined responses)
        ↓
Python Pipeline (fetch → clean → verify → analyze → report)
        ↓
PDF Reports (per congregation) + Streamlit Dashboard
```

1. **Data Collection** — Each congregation submitted responses via Google Forms linked to their own Google Sheet
2. **Aggregation** — A Google Apps Script combined all 11 congregation sheets into a single Master sheet
3. **Fetching** — Python fetched the master data via the Google Sheets API (`gspread`)
4. **Cleaning** — Standardized names, payment status, health flags, and check-in data
5. **Verification** — Cross-referenced submissions against verified check-ins
6. **Sentiment Analysis** — NLP analysis on open-ended responses by congregation
7. **Reporting** — Auto-generated individual PDF reports per congregation
8. **Dashboard** — Streamlit app for live monitoring and summary statistics

---

## Project Structure

```
├── scripts/
│   ├── fetch_master.py          # Pull data from Google Sheets API
│   ├── clean_data.py            # Standardize and validate responses
│   ├── sentiment_analysis.py    # NLP on open-ended fields
│   ├── generate_reports.py      # Auto-generate per-congregation PDFs
│   ├── run_pipeline.py          # Run full pipeline end-to-end
│   └── analysis.py              # Summary statistics
├── src/
│   └── (supporting modules)
├── notebooks/
│   └── analysis.ipynb           # Exploratory analysis
├── reports/                     # Generated PDF reports (gitignored)
├── data/                        # Processed CSVs (gitignored)
├── streamlit_app.py             # Live dashboard
├── config/
│   └── config.yaml
└── requirements.txt
```

---

## Tech Stack

| Tool | Purpose |
|------|---------|
| Google Forms | Delegate data collection per congregation |
| Google Apps Script | Merge 11 congregation sheets into master |
| `gspread` + Google Sheets API | Fetch data into Python |
| `pandas` | Data cleaning and transformation |
| `nltk` / sentiment libraries | Sentiment analysis on responses |
| `reportlab` / PDF libraries | Auto-generate congregation reports |
| `Streamlit` | Live registration dashboard |
| `matplotlib` / `plotly` | Visualizations |

---

## Congregations Covered

The pipeline processed registrations from **26+ PCEA Githunguri Presbytery congregations** including:

Broomhill, Dr. George Kamau, Gathaithi, Gathangari, Gatina, Gatitu, GGM, Githiga, Gitwe, Hoswel, Ihiga, Ikinu, Iriani, Kahunira, Kamondo, Karuthi, Kibathithi, Magomano, Mathanja, Miumia Ngatho, Nathan Kamau, Neema, Rev. Ayub Kinyua, Riara Ridge, Township, Waingere, and Visitor Through the Parish.

---

## Setup

### Prerequisites
- Python 3.9+
- Google Cloud project with Sheets API enabled
- Service account credentials (see below)

### Installation

```bash
git clone https://github.com/witttingtorch/PCEA-Githunguri-Presbytery-Youth-Summit-Registration-Pipeline.git
cd PCEA-Githunguri-Presbytery-Youth-Summit-Registration-Pipeline
python -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

### Credentials Setup

1. Create a Google Cloud service account and download the JSON key
2. Place it at `credentials/service_account.json` (this file is gitignored — never commit it)
3. Share each congregation's Google Sheet with the service account email

### Run the Pipeline

```bash
# Full pipeline
python scripts/run_pipeline.py

# Individual steps
python scripts/fetch_master.py
python scripts/clean_data.py
python scripts/generate_reports.py
```

### Launch Dashboard

```bash
streamlit run streamlit_app.py
```

---

## Impact

- **1,000+ delegates** registered and verified
- **26+ congregations** covered across Githunguri Presbytery
- Processing time reduced from **hours → minutes**
- Individual PDF reports auto-delivered per congregation
- Built entirely **pro bono** as a community service

---

## Author

**Moses Martin Njuguna Gikonyo**
Youth Chairman, PCEA Githunguri Presbytery
Data Scientist

---

## License

This project was built for community use within PCEA Githunguri Presbytery — 2025 Cohort.