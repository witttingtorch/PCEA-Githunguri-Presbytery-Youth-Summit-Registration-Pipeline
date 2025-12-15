import pandas as pd
from vaderSentiment.vaderSentiment import SentimentIntensityAnalyzer
from pathlib import Path

DATA = Path("data/cleaned_responses.csv")
OUT_SENT = Path("data/cleaned_with_sentiment.csv")
OUT_SUMMARY = Path("data/sentiment_summary_by_congregation.csv")

def main():
    if not DATA.exists():
        print("ERROR: cleaned_responses.csv not found.")
        return

    df = pd.read_csv(DATA)
    analyzer = SentimentIntensityAnalyzer()

    # find expectation column
    exp_col = None
    for c in df.columns:
        if "expect" in c.lower():
            exp_col = c
            break
    if exp_col is None:
        print("ERROR: No expectation column found.")
        return

    print(f"Using expectation column: {exp_col}")

    def score(text):
        if not isinstance(text, str) or not text.strip():
            return None
        return analyzer.polarity_scores(text)["compound"]

    df["sentiment_compound"] = df[exp_col].astype(str).apply(score)
    df["sentiment_label"] = df["sentiment_compound"].apply(
        lambda v: "positive" if v is not None and v > 0.05 else
                  "negative" if v is not None and v < -0.05 else
                  "neutral" if v is not None else None
    )

    OUT_SENT.parent.mkdir(exist_ok=True)
    df.to_csv(OUT_SENT, index=False)

    group_col = None
    for c in ["Congregation (if Githunguri)", "Visitor church (if outside Githunguri)", "From PCEA Githunguri Presbytery"]:
        if c in df.columns:
            group_col = c
            break
    if group_col is None:
        group_col = df.columns[0]

    summary = df.groupby(group_col).agg(
        total=("sentiment_label", "count"),
        avg_compound=("sentiment_compound", "mean"),
        positive=("sentiment_label", lambda s: (s=="positive").sum()),
        neutral=("sentiment_label", lambda s: (s=="neutral").sum()),
        negative=("sentiment_label", lambda s: (s=="negative").sum()),
    ).reset_index()

    summary.to_csv(OUT_SUMMARY, index=False)
    print("Wrote:", OUT_SENT, "and", OUT_SUMMARY)

if __name__ == "__main__":
    main()
