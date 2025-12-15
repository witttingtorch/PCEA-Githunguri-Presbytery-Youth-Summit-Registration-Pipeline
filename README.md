# Parish Analysis - VS Code Project

This is a starter project to analyze responses collected from multiple Google Forms (parishes/congregations).

## Structure
- `data/responses_sample.csv` — sample CSV (replace with exported Master sheet `responses.csv`)
- `scripts/clean_data.py` — data cleaning utilities
- `scripts/analysis.py` — basic analysis and plots
- `notebooks/analysis.ipynb` — starter Jupyter notebook
- `requirements.txt` — Python dependencies

## Quick start
1. Create a Python virtual environment and install dependencies:
   ```
   python -m venv venv
   source venv/bin/activate   # macOS / Linux
   venv\Scripts\activate    # Windows
   pip install -r requirements.txt
   ```

2. Replace `data/responses_sample.csv` with your exported `responses.csv` (download from Google Sheets).

3. Run cleaning and analysis:
   ```
   python scripts/clean_data.py
   python scripts/analysis.py
   ```

4. Or open `notebooks/analysis.ipynb` in VS Code/Jupyter for interactive work.

