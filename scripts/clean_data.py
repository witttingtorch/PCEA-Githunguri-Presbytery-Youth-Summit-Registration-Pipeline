#!/usr/bin/env python3
"""
Robust cleaner for the presbytrey project.

Behavior:
 - Chooses input from a list of candidate CSVs (master first).
 - Tries multiple pandas read strategies to handle malformed CSVs.
 - Attempts to auto-detect the header row if the first row is not a header.
 - Prints diagnostics (which file, which read method, shape, columns, empty rows).
 - Normalizes column names and cleans basic fields.
 - Writes cleaned CSV to data/cleaned_responses.csv
"""
import pandas as pd
import os
from pathlib import Path
import sys
import csv
import io

CANDIDATES = [
    Path("data/cleaned_master.csv"),
    Path("data/cleaned_responses.csv"),
    Path("data/responses.csv"),
    Path("data/responses_sample.csv"),
]

OUTPUT_PATH = Path("data/cleaned_responses.csv")


def find_input():
    for p in CANDIDATES:
        if p.exists() and p.stat().st_size > 0:
            return p
    return None


def _sniff_delimiter(path, sample_bytes=4096):
    """Try to guess delimiter using csv.Sniffer"""
    try:
        with open(path, "r", encoding="utf-8", errors="replace") as f:
            sample = f.read(sample_bytes)
        sniffer = csv.Sniffer()
        dialect = sniffer.sniff(sample)
        delim = dialect.delimiter
        return delim
    except Exception:
        return ","


def _find_header_row(path, candidates=None, max_rows=10):
    """
    Return index (0-based) of the row that looks like a header.
    Heuristic: row contains known column label like 'Timestamp' or 'name' or 'Gender'.
    """
    keywords = candidates or ["Timestamp", "Your name", "Your name?", "Gender", "age", "Expect"]
    try:
        with open(path, "r", encoding="utf-8", errors="replace") as f:
            for idx in range(max_rows):
                line = f.readline()
                if not line:
                    break
                line_lower = line.lower()
                for kw in keywords:
                    if kw.lower() in line_lower:
                        return idx
    except Exception:
        pass
    return 0


def _try_reads(path):
    """
    Yield (df, meta) for different read attempts until one succeeds.
    meta contains method description for logging.
    """
    methods = []

    delim = _sniff_delimiter(path)
    header_guess = _find_header_row(path)

    methods.append(("pandas_default", {"engine": "c", "sep": delim, "header": header_guess}))
    methods.append(("python_engine", {"engine": "python", "sep": delim, "header": header_guess, "quoting": csv.QUOTE_MINIMAL}))
    methods.append(("python_no_quote", {"engine": "python", "sep": delim, "header": header_guess, "quoting": csv.QUOTE_NONE, "error_bad_lines": False if hasattr(pd, 'read_csv') else None}))
    # fallback reading whole file and using read_table
    methods.append(("read_table_try", {"engine": "python", "sep": None, "header": header_guess}))

    for name, kwargs in methods:
        try:
            # Clean None kwargs for Py compatibility
            clean_kwargs = {k: v for k, v in kwargs.items() if v is not None}
            df = pd.read_csv(path, dtype=str, **clean_kwargs)
            # If dataframe loaded and has columns, yield
            if df is not None and df.shape[1] > 0:
                yield df, name, clean_kwargs
        except Exception as e:
            # yield failure info as None so caller can continue
            print(f"[read attempt failed] {name}: {e}", file=sys.stderr)
            continue

    # As a last resort read raw and try to split by newline and commas conservatively
    try:
        with open(path, "r", encoding="utf-8", errors="replace") as f:
            raw = f.read()
        # try pandas from string
        try:
            df = pd.read_csv(io.StringIO(raw), dtype=str)
            if df.shape[1] > 0:
                yield df, "from_string_io", {}
        except Exception as e:
            print(f"[final fallback failed] from_string_io: {e}", file=sys.stderr)
    except Exception as e:
        print(f"[final fallback open failed] {e}", file=sys.stderr)


def load(path):
    path = Path(path)
    print(f"Loading input CSV: {path}", file=sys.stderr)
    for df, method, kwargs in _try_reads(path):
        print(f"Successfully read using: {method}; kwargs: {kwargs}", file=sys.stderr)
        return df, method
    raise RuntimeError(f"All read attempts failed for {path}")


def normalize_columns(df):
    # Standardize and rename common variants to canonical column names
    df = df.rename(columns=lambda c: c.strip() if isinstance(c, str) else c)
    rename_map = {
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
    intersection_map = {k: v for k, v in rename_map.items() if k in df.columns}
    if intersection_map:
        df = df.rename(columns=intersection_map)
    return df


def clean(df):
    df = df.copy()
    # Trim whitespace and standardize capitalization on string columns
    for col in df.columns:
        if df[col].dtype == object:
            df[col] = df[col].astype(str).str.strip()
    # Normalize Yes/No fields if present
    key = 'From PCEA Githunguri Presbytery'
    if key in df.columns:
        def norm_yesno(x):
            if not isinstance(x, str) or x.strip() == "":
                return ""
            x2 = x.strip().lower()
            if x2.startswith('y'):
                return 'Yes'
            if x2.startswith('n'):
                return 'No'
            return x
        df[key] = df[key].apply(norm_yesno)
    return df


def save(df, path=OUTPUT_PATH):
    os.makedirs(path.parent, exist_ok=True)
    df.to_csv(path, index=False)
    print(f"Saved cleaned data to {path}", file=sys.stderr)


def main():
    inp = find_input()
    if not inp:
        print("No input CSV found. Searched candidates:")
        for p in CANDIDATES:
            print(" -", p)
        sys.exit(1)

    try:
        df, method = load(inp)
    except Exception as e:
        print("Failed to load input CSV:", e)
        sys.exit(2)

    # diagnostics
    print("Initial shape:", df.shape, file=sys.stderr)
    print("Columns:", list(df.columns), file=sys.stderr)
    print("First row (sample):")
    try:
        print(df.head(3).to_string(), file=sys.stderr)
    except Exception:
        print(df.head(3), file=sys.stderr)
    empty_rows = int(df.isnull().all(axis=1).sum())
    print("Rows entirely empty:", empty_rows, file=sys.stderr)

    # If many different column counts appear in raw file, warn user
    # (quick CSV row-length check)
    try:
        counts = {}
        with open(inp, "r", encoding="utf-8", errors="replace") as f:
            for i, line in enumerate(f):
                # rudimentary split by comma to count columns (not perfect but useful)
                c = len(list(csv.reader([line.strip()] ))[0])
                counts.setdefault(c, 0)
                counts[c] += 1
                if i > 5000:
                    break
        if len(counts) > 1:
            print("Warning: file has multiple row column-counts (sample):", counts, file=sys.stderr)
    except Exception:
        pass

    # Normalize and clean
    df = normalize_columns(df)
    df = clean(df)

    # diagnostics after cleaning
    print("After normalize/clean shape:", df.shape, file=sys.stderr)
    print("Columns (post-clean):", list(df.columns), file=sys.stderr)

    save(df)


if __name__ == "__main__":
    main()
