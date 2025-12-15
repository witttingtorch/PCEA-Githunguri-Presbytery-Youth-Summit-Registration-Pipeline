# streamlit_app.py
import streamlit as st
import pandas as pd
import plotly.express as px
from wordcloud import WordCloud
import matplotlib.pyplot as plt
from pathlib import Path
import os
import json
from datetime import datetime

# sentiment
from vaderSentiment.vaderSentiment import SentimentIntensityAnalyzer
analyzer = SentimentIntensityAnalyzer()

st.set_page_config(page_title="PCEA Githunguri Youth Summit Dashboard", layout="wide")

# ------------------- DATA CANDIDATES -------------------
DATA_CANDIDATES = [
    Path("data/cleaned_master.csv"),
    Path("data/cleaned_responses.csv"),
    Path("data/responses.csv"),
]

# ------------------- OPTIONAL: fetch master if secrets -------------------
def fetch_master_if_missing():
    target = Path("data/cleaned_master.csv")
    if target.exists() and target.stat().st_size > 10:
        return target
    if "GSPREAD_SERVICE_ACCOUNT" not in st.secrets or "MASTER_SHEET_URL" not in st.secrets:
        return None
    try:
        import gspread
        from oauth2client.service_account import ServiceAccountCredentials
    except Exception as e:
        st.sidebar.error("Missing gspread/oauth2client in environment: " + str(e))
        return None

    sa = st.secrets["GSPREAD_SERVICE_ACCOUNT"]
    sa_json = sa if isinstance(sa, dict) else json.loads(sa)
    service_path = "/tmp/service_account.json"
    with open(service_path, "w") as f:
        json.dump(sa_json, f)

    CREDENTIALS_FILE = service_path
    MASTER_URL = st.secrets["MASTER_SHEET_URL"]

    scope = ['https://spreadsheets.google.com/feeds', 'https://www.googleapis.com/auth/drive']
    try:
        creds = ServiceAccountCredentials.from_json_keyfile_name(CREDENTIALS_FILE, scope)
        client = gspread.authorize(creds)
        sh = client.open_by_url(MASTER_URL)
        try:
            ws = sh.worksheet("Master")
        except Exception:
            ws = sh.get_worksheet(0)
        rows = ws.get_all_values()
        if not rows or len(rows) < 2:
            st.sidebar.warning("Master sheet had no data or only header.")
            return None
        df = pd.DataFrame(rows[1:], columns=[c.strip() for c in rows[0]])
        os.makedirs("data", exist_ok=True)
        df.to_csv(target, index=False)
        st.sidebar.success(f"Wrote {target}")
        return target
    except Exception as e:
        st.sidebar.error(f"Failed to fetch Master sheet: {e}")
        return None

fetched = fetch_master_if_missing()
if fetched:
    DATA_CANDIDATES.insert(0, Path(fetched))

# ------------------- DATA LOADER -------------------
@st.cache_data
def load_data():
    errors = []
    for path in DATA_CANDIDATES:
        try:
            if path.exists() and path.stat().st_size > 10:
                df = pd.read_csv(path, dtype=str)
                st.session_state["_data_source"] = str(path)
                return df
        except Exception as e:
            errors.append(f"Failed to read {path}: {e}")
    st.error("No readable data file found. Tried:\n" + "\n".join(str(p) for p in DATA_CANDIDATES))
    if os.path.exists("data"):
        st.sidebar.write("Files found in /data/:", os.listdir("data"))
    else:
        st.sidebar.write("Folder /data/ not found")
    for e in errors:
        st.sidebar.write(e)
    return pd.DataFrame()

df = load_data()
if df.empty:
    st.stop()

# ------------------- COLUMN NAMES (adjust if your sheet differs) -------------------
COL_TIMESTAMP = "Timestamp"
COL_NAME = "Your name?"
COL_GENDER = "Gender"
COL_AGE = "age"
COL_PAYMENT = "Kindly state the mode of payment you used"
COL_CONTACT = "Personal contact/ Mobile Number"
COL_NEXT_OF_KIN = "Next of kin "
COL_NEXT_OF_KIN_CONTACT = "Contact of the Next of Kin"
COL_HEALTH = "Do you have any pre -existing health Condition?"
COL_FROM_PCEA = "Are you from PCEA Githunguri Presbytery"
COL_CONGREGATION = "If \"Yes\" kindly state the Congregation you come from?"
COL_VISITOR = "If you are visitor Kindly state your Church/Parish/presbytery/(NB-only for those outside Githunguri Presbytery)"
COL_COMMUNION = "Do you partake the Holy communion?"
COL_EXPECT = "What is your expectation from the Summit?"

# ------------------- DATE PARSING / RANGE (robust) -------------------
def parse_dates_col(series):
    try:
        return pd.to_datetime(series, dayfirst=True, errors="coerce")
    except Exception:
        return pd.to_datetime(series, errors="coerce")

if COL_TIMESTAMP in df.columns:
    df["__ts"] = parse_dates_col(df[COL_TIMESTAMP])
    df["__date"] = df["__ts"].dt.date
else:
    df["__ts"] = pd.to_datetime(pd.Series([pd.NaT] * len(df)))
    df["__date"] = pd.Series([pd.NaT] * len(df), dtype="object")

def safe_min_max_date(series):
    ser_dt = pd.to_datetime(series, errors="coerce")
    if ser_dt.isna().all():
        return (None, None)
    min_dt = ser_dt.min()
    max_dt = ser_dt.max()
    try:
        return (min_dt.date(), max_dt.date())
    except Exception:
        return (None, None)

min_date, max_date = safe_min_max_date(df["__ts"])

date_range = None
if min_date is not None and max_date is not None:
    try:
        date_range = st.sidebar.date_input("Date range (Attendance / Trends)",
                                           value=(min_date, max_date))
    except Exception:
        date_range = None

# ------------------- HELPERS -------------------
def apply_date_range(df_in, date_input):
    if not date_input or len(date_input) != 2:
        return df_in
    start, end = date_input
    if start is None or end is None:
        return df_in
    ser_dates = pd.to_datetime(df_in.get("__ts", pd.Series([pd.NaT]*len(df_in))), errors="coerce").dt.date
    try:
        mask = (ser_dates >= start) & (ser_dates <= end)
    except Exception:
        mask = ser_dates.apply(lambda d: (d is not pd.NaT and d is not None) and (start <= d <= end))
    return df_in.loc[mask.fillna(False)]

if COL_CONGREGATION in df.columns:
    df[COL_CONGREGATION] = df[COL_CONGREGATION].astype(str).str.strip().str.replace(r'\s+', ' ', regex=True).str.title()

st.sidebar.header("Navigation")
PAGE = st.sidebar.radio("Choose page", ["Overview", "Attendance", "Payment trends", "Health analytics", "Visitor vs Member", "Cross-filter (Gender vs Congregation)", "Expectations & Sentiment", "Gate Check"])

st.sidebar.header("Filters")
def opts(col):
    return sorted(df[col].dropna().astype(str).unique()) if col in df.columns else []

gender_sel = st.sidebar.multiselect("Gender", opts(COL_GENDER))
age_sel = st.sidebar.multiselect("Age group", opts(COL_AGE))
cong_sel = st.sidebar.multiselect("Congregation", opts(COL_CONGREGATION))
visitor_sel = st.sidebar.multiselect("Visitor church (outside)", opts(COL_VISITOR))
payment_sel = st.sidebar.multiselect("Mode of payment", opts(COL_PAYMENT))
health_sel = st.sidebar.multiselect("Health condition", opts(COL_HEALTH))
communion_sel = st.sidebar.multiselect("Partake Communion", opts(COL_COMMUNION))

filtered = df.copy()
def apply_filter(colname, sel):
    global filtered
    if sel and colname in filtered.columns:
        filtered = filtered[filtered[colname].astype(str).isin(sel)]

apply_filter(COL_GENDER, gender_sel)
apply_filter(COL_AGE, age_sel)
apply_filter(COL_CONGREGATION, cong_sel)
apply_filter(COL_VISITOR, visitor_sel)
apply_filter(COL_PAYMENT, payment_sel)
apply_filter(COL_HEALTH, health_sel)
apply_filter(COL_COMMUNION, communion_sel)

def counts_df(series, category_name, order=None, top_n=None):
    s = series.fillna("Unknown").astype(str).str.strip()
    vc = s.value_counts(dropna=False)
    dfc = vc.reset_index()
    dfc.columns = [category_name, "count"]
    if order:
        ordered = [o for o in order if o in dfc[category_name].values]
        remaining = [v for v in dfc[category_name].tolist() if v not in ordered]
        dfc[category_name] = pd.Categorical(dfc[category_name], categories=ordered + remaining, ordered=True)
        dfc = dfc.sort_values(by=category_name)
    else:
        dfc = dfc.sort_values("count", ascending=False)
    if top_n:
        dfc = dfc.head(top_n)
    return dfc

def group_small_categories(series, pct_threshold=0.05, min_count=None, other_label="Other"):
    s = series.fillna("Unknown").astype(str).str.strip()
    vc = s.value_counts(dropna=False)
    total = vc.sum()
    small_labels = set()
    if pct_threshold is not None and total > 0:
        small_labels |= set(vc[vc / total < pct_threshold].index.tolist())
    if min_count is not None:
        small_labels |= set(vc[vc < min_count].index.tolist())
    def _map_val(v):
        return other_label if v in small_labels else v
    return s.map(_map_val)

st.title("📊 PCEA Githunguri Youth Summit — Dashboard")
st.caption(f"Loaded from: **{st.session_state.get('_data_source', 'local csv')}**")

def safe_count_unique_values(series):
    if series is None or series.empty:
        return pd.DataFrame(columns=["value", "count"])
    s = series.fillna("Unknown").astype(str).str.strip()
    vc = s.value_counts(dropna=False).reset_index()
    vc.columns = ["value", "count"]
    return vc

gender_counts = safe_count_unique_values(filtered[COL_GENDER]) if COL_GENDER in filtered.columns else pd.DataFrame()
communion_counts = safe_count_unique_values(filtered[COL_COMMUNION]) if COL_COMMUNION in filtered.columns else pd.DataFrame()

col_metric_1, col_metric_2, col_metric_3 = st.columns([1,1,2])
total_responses = len(filtered)
col_metric_1.metric("Total responses (filtered)", total_responses)
col_metric_2.metric("Unique congregations", filtered[COL_CONGREGATION].nunique() if COL_CONGREGATION in filtered.columns else 0)

with col_metric_3:
    st.markdown("#### Quick totals")
    if not gender_counts.empty:
        st.write("**Gender totals**")
        st.table(gender_counts.reset_index(drop=True).head(10))
    else:
        st.write("No Gender column found.")
    if not communion_counts.empty:
        st.write("**Holy Communion totals**")
        st.table(communion_counts.reset_index(drop=True).head(10))
    else:
        st.write("No Communion column found.")

# Overview
if PAGE == "Overview":
    col1, col2, col3 = st.columns([1,1,2])
    col1.metric("Total responses (filtered)", len(filtered))
    col2.metric("Unique congregations", filtered[COL_CONGREGATION].nunique() if COL_CONGREGATION in filtered.columns else 0)
    col3.write("### Quick sample of filtered rows")
    col3.dataframe(filtered.head(10), use_container_width=True)

    st.markdown("## Expectations (word cloud)")
    if COL_EXPECT in filtered.columns:
        txt = " ".join(filtered[COL_EXPECT].dropna().astype(str))
        if txt.strip():
            wc = WordCloud(width=900, height=400, background_color="white").generate(txt)
            fig, ax = plt.subplots(figsize=(12,4))
            ax.imshow(wc, interpolation="bilinear"); ax.axis("off")
            st.pyplot(fig)
        else:
            st.info("No expectation text available")

# Attendance breakdown
elif PAGE == "Attendance":
    st.header("Attendance breakdown (by date)")
    if "__date" not in filtered.columns or filtered["__date"].isna().all():
        st.warning("No usable timestamps found (check Timestamp column).")
    else:
        df_time = apply_date_range(filtered, date_range) if date_range else filtered
        by_date = df_time.groupby("__date").size().reset_index(name="count").sort_values("__date")
        if by_date.empty:
            st.info("No rows in selected date range/filters.")
        else:
            fig = px.line(by_date, x="__date", y="count", title="Responses per day", markers=True)
            fig.update_traces(mode="lines+markers")
            st.plotly_chart(fig, use_container_width=True)
            by_date["cumulative"] = by_date["count"].cumsum()
            fig2 = px.area(by_date, x="__date", y="cumulative", title="Cumulative responses")
            st.plotly_chart(fig2, use_container_width=True)
            st.write("Top days")
            st.table(by_date.sort_values("count", ascending=False).head(10).reset_index(drop=True))

# Payment trends
elif PAGE == "Payment trends":
    st.header("Payment method trends over time")
    if COL_PAYMENT not in filtered.columns or "__date" not in filtered.columns:
        st.warning("Need timestamp and payment columns.")
    else:
        df_time = apply_date_range(filtered, date_range) if date_range else filtered
        grp = df_time.groupby(["__date", COL_PAYMENT]).size().reset_index(name="count")
        if grp.empty:
            st.info("No data in the selected date range/filters.")
        else:
            pivot = grp.pivot(index="__date", columns=COL_PAYMENT, values="count").fillna(0)
            fig = px.line(pivot.reset_index(), x="__date", y=pivot.columns.tolist(), title="Payment counts by date")
            st.plotly_chart(fig, use_container_width=True)
            totals = grp.groupby(COL_PAYMENT)["count"].sum().reset_index().sort_values("count", ascending=False)
            pay_series = group_small_categories(filtered[COL_PAYMENT], pct_threshold=0.03, min_count=2, other_label="Other")
            pay_counts = counts_df(pay_series, "Payment mode")
            total = pay_counts["count"].sum()
            pay_counts["pct"] = pay_counts["count"] / total * 100
            fig2 = px.bar(pay_counts, x="Payment mode", y="count",
                          hover_data=["count","pct"],
                          text=pay_counts["pct"].map(lambda v: f"{v:.1f}%"),
                          title="Payment modes (small -> Other)")
            fig2.update_traces(textposition="outside")
            st.plotly_chart(fig2, use_container_width=True)

# Health analytics
elif PAGE == "Health analytics":
    st.header("🏥 Health Condition Analytics")

    if COL_HEALTH not in filtered.columns:
        st.warning("No health-condition column found.")
    else:
        health_raw = filtered[COL_HEALTH].fillna("None").astype(str).str.strip()
        if COL_CONGREGATION in filtered.columns:
            congregation = filtered[COL_CONGREGATION].fillna("Unknown").astype(str).str.strip()
        elif COL_VISITOR in filtered.columns:
            congregation = filtered[COL_VISITOR].fillna("Unknown").astype(str).str.strip()
        else:
            congregation = pd.Series(["Unknown"] * len(health_raw))

        health = health_raw.str.replace(r'\s+', ' ', regex=True).str.title()
        congregation = congregation.str.replace(r'\s+', ' ', regex=True).str.title()

        st.sidebar.markdown("Health analytics options")
        pct_thr = st.sidebar.slider("Group conditions with < pct of responses into 'Other' (set 0 to show all)", 0.0, 0.10, 0.02, step=0.01, key="health_pct")
        min_count = st.sidebar.number_input("Minimum absolute count to keep a condition (0 to disable)", min_value=0, max_value=100, value=3, step=1, key="health_mincount")

        grouped_health = group_small_categories(health, pct_threshold=(None if pct_thr == 0 else pct_thr), min_count=(None if min_count == 0 else min_count), other_label="Other")

        st.subheader("Total counts per health condition")
        health_counts = counts_df(grouped_health, "Health Condition")
        total = health_counts["count"].sum()
        health_counts["pct"] = health_counts["count"] / total * 100
        st.dataframe(health_counts, use_container_width=True)

        fig = px.bar(health_counts, x="Health Condition", y="count", title="Health condition totals", text="count")
        fig.update_traces(textposition="outside")
        st.plotly_chart(fig, use_container_width=True)

        st.subheader("Condition → Congregation breakdown (full table)")

        df_hc = pd.DataFrame({
            "Health Condition": grouped_health,
            "Congregation": congregation
        })

        breakdown = (
            df_hc.groupby(["Health Condition", "Congregation"])
                 .size()
                 .reset_index(name="Count")
                 .sort_values(["Health Condition", "Count"], ascending=[True, False])
        )

        st.write("Full breakdown table (you can download):")
        st.dataframe(breakdown, use_container_width=True)

        csv_bytes = breakdown.to_csv(index=False).encode("utf-8")
        st.download_button("Download full condition-by-congregation CSV", csv_bytes, "condition_by_congregation.csv", "text/csv")

        pivot = breakdown.pivot(index="Congregation", columns="Health Condition", values="Count").fillna(0)

        st.subheader("Heatmap: Health conditions per Congregation")
        if pivot.shape[0] == 0 or pivot.shape[1] == 0:
            st.info("Not enough data to show heatmap.")
        else:
            pivot["__total"] = pivot.sum(axis=1)
            pivot = pivot.sort_values("__total", ascending=False).drop(columns="__total")
            fig2 = px.imshow(pivot, labels=dict(x="Health Condition", y="Congregation", color="Count"),
                             text_auto=True)
            fig2.update_layout(height=min(40 * pivot.shape[0] + 250, 2000), margin=dict(l=220, r=40, t=60, b=40))
            st.plotly_chart(fig2, use_container_width=True)

        st.subheader("Focus: show top congregations for a selected condition")
        all_conditions = ["All"] + sorted(health_counts["Health Condition"].astype(str).tolist())
        choice = st.selectbox("Select condition", all_conditions, index=0)
        if choice != "All":
            sub = breakdown[breakdown["Health Condition"] == choice].sort_values("Count", ascending=False)
            st.write(f"Top congregations affected by **{choice}**")
            st.dataframe(sub, use_container_width=True)
            if not sub.empty:
                fig3 = px.bar(sub.head(30), x="Count", y="Congregation", orientation="h", title=f"Top congregations for {choice}")
                fig3.update_layout(height=40 * min(len(sub.head(30)), 30) + 200, margin=dict(l=220, r=40, t=60, b=40))
                st.plotly_chart(fig3, use_container_width=True)

# Visitor vs Member
elif PAGE == "Visitor vs Member":
    st.header("Visitor vs Member analysis")
    if COL_FROM_PCEA not in filtered.columns:
        st.warning("No 'From PCEA' column found.")
    else:
        vm_series = group_small_categories(filtered[COL_FROM_PCEA], pct_threshold=0.01, min_count=1, other_label="Other")
        vm_counts = counts_df(vm_series, COL_FROM_PCEA)
        fig = px.pie(vm_counts, names=COL_FROM_PCEA, values="count", title="From PCEA? (small -> Other)")
        st.plotly_chart(fig, use_container_width=True)

        if COL_CONGREGATION in filtered.columns:
            st.subheader("Member counts by congregation (top)")
            all_grp = counts_df(filtered[COL_CONGREGATION], COL_CONGREGATION)
            max_choices = len(all_grp)
            default_n = min(20, max_choices)
            top_n = st.sidebar.slider("Top N congregations (member counts)", min_value=5, max_value=max_choices, value=default_n, key="member_topn")
            show = all_grp.head(top_n)
            fig2 = px.bar(show[::-1], x="count", y=COL_CONGREGATION, orientation="h",
                          title=f"Top {top_n} congregations by responses")
            fig2.update_layout(height=40 * len(show) + 200, margin=dict(l=220, r=40, t=60, b=40))
            st.plotly_chart(fig2, use_container_width=True)
            with st.expander("Show full congregation counts table"):
                st.dataframe(all_grp, use_container_width=True)

# Cross-filter: Gender vs Congregation
elif PAGE == "Cross-filter (Gender vs Congregation)":
    st.header("Cross-filter: Gender vs Congregation")
    if COL_GENDER not in filtered.columns or COL_CONGREGATION not in filtered.columns:
        st.warning("Need both Gender and Congregation columns for this view.")
    else:
        df_x = apply_date_range(filtered, date_range) if date_range else filtered
        pivot = df_x.pivot_table(index=COL_CONGREGATION, columns=COL_GENDER, values=COL_NAME, aggfunc="count", fill_value=0)
        if pivot.empty:
            st.info("No data for selected filters.")
        else:
            pivot["__total"] = pivot.sum(axis=1)
            pivot = pivot.sort_values("__total", ascending=False).drop(columns="__total")
            fig = px.imshow(pivot, labels=dict(x="Gender", y="Congregation", color="count"),
                            x=pivot.columns.tolist(), y=pivot.index.tolist(), text_auto=True)
            fig.update_layout(height=min(40 * len(pivot.index) + 200, 2000), margin=dict(l=200, r=40, t=60, b=40))
            st.plotly_chart(fig, use_container_width=True)
            st.subheader("Table: counts by congregation and gender")
            st.dataframe(pivot)

# Expectations & Sentiment
elif PAGE == "Expectations & Sentiment":
    st.header("Expectations — Wordcloud & Sentiment")
    if COL_EXPECT in filtered.columns:
        st.subheader("Word cloud")
        text = " ".join(filtered[COL_EXPECT].dropna().astype(str))
        if text.strip():
            wc = WordCloud(width=900, height=400, background_color="white").generate(text)
            fig, ax = plt.subplots(figsize=(12,4))
            ax.imshow(wc, interpolation="bilinear"); ax.axis("off")
            st.pyplot(fig)
        else:
            st.info("No expectation text available")

        @st.cache_data
        def compute_sentiment(series):
            rows = []
            for txt in series.fillna("").astype(str):
                if not txt.strip():
                    rows.append({"neg":0,"neu":1,"pos":0,"compound":0})
                else:
                    rows.append(analyzer.polarity_scores(txt))
            return pd.DataFrame(rows)

        sent_df = compute_sentiment(filtered[COL_EXPECT])
        filtered_sent = filtered.reset_index(drop=True).copy()
        filtered_sent["sent_compound"] = sent_df["compound"]
        filtered_sent["sent_pos"] = sent_df["pos"]
        filtered_sent["sent_neu"] = sent_df["neu"]
        filtered_sent["sent_neg"] = sent_df["neg"]

        st.subheader("Compound sentiment distribution")
        fig_hist = px.histogram(filtered_sent, x="sent_compound", nbins=25)
        st.plotly_chart(fig_hist, use_container_width=True)

        if COL_CONGREGATION in filtered_sent.columns:
            st.subheader("Average sentiment by congregation")
            filtered_sent[COL_CONGREGATION] = filtered_sent[COL_CONGREGATION].astype(str).str.strip().str.replace(r'\s+',' ', regex=True).str.title()
            grp = filtered_sent.groupby(COL_CONGREGATION)["sent_compound"].mean().reset_index()
            grp = grp.sort_values("sent_compound", ascending=False).reset_index(drop=True)

            max_choices = len(grp)
            default_n = min(20, max_choices)
            top_n = st.sidebar.slider("Show top N congregations (by avg sentiment)", min_value=5, max_value=max_choices, value=default_n)

            show_df = grp.head(top_n)
            fig_bar = px.bar(
                show_df[::-1],
                x="sent_compound",
                y=COL_CONGREGATION,
                orientation="h",
                title=f"Avg compound sentiment by Congregation (top {top_n})",
                labels={"sent_compound":"avg compound sentiment", COL_CONGREGATION:"Congregation"}
            )
            fig_bar.update_layout(height=40 * len(show_df) + 200, margin=dict(l=220, r=40, t=60, b=40))
            st.plotly_chart(fig_bar, use_container_width=True)

            with st.expander("Show full congregation sentiment table"):
                st.dataframe(grp, use_container_width=True)

        st.subheader("Most positive expectations")
        top_pos = filtered_sent.nlargest(3, "sent_compound")[[COL_NAME, COL_EXPECT, "sent_compound"]]
        st.table(top_pos)
        st.subheader("Most negative expectations")
        top_neg = filtered_sent.nsmallest(3, "sent_compound")[[COL_NAME, COL_EXPECT, "sent_compound"]]
        st.table(top_neg)
    else:
        st.info("No expectations column to analyze.")

# ------------------- Gate Check (RESTORED SIMPLE VERSION) -------------------
elif PAGE == "Gate Check":
    st.header("Gate Check — Verify & Confirm Entry (restored)")

    if COL_NAME not in df.columns:
        st.warning(f"No '{COL_NAME}' column found in the data.")
    else:
        st.write("Type a name (partial match allowed) and optionally a congregation. Select a match and press 'Confirm entry' to record attendance for this session.")
        name_q = st.text_input("Name (partial)", value="", placeholder="e.g. John")
        cong_q = st.text_input("Congregation (optional)", value="", placeholder="e.g. Riara Parish")

        # search full dataset (not filtered) so gate sees everyone registered
        search_df = df.copy()
        if name_q.strip():
            mask_name = search_df[COL_NAME].fillna("").astype(str).str.lower().str.contains(name_q.strip().lower())
            search_df = search_df.loc[mask_name]
        if cong_q.strip() and COL_CONGREGATION in search_df.columns:
            mask_cong = search_df[COL_CONGREGATION].fillna("").astype(str).str.lower().str.contains(cong_q.strip().lower())
            search_df = search_df.loc[mask_cong]

        st.write(f"Matches found: {len(search_df)}")
        display_cols = [c for c in [COL_TIMESTAMP, COL_NAME, COL_CONGREGATION, COL_CONTACT] if c in search_df.columns]
        if not search_df.empty:
            st.dataframe(search_df[display_cols].head(50), use_container_width=True)
        else:
            st.info("No matches found.")

        # initialize session confirmed store
        if "confirmed_entries" not in st.session_state:
            st.session_state["confirmed_entries"] = []

        if not search_df.empty:
            st.subheader("Select a match to confirm")
            # prepare readable options "index — Name — Congregation"
            options = [f"{idx} — {row.get(COL_NAME,'')} — {row.get(COL_CONGREGATION,'')}" for idx, row in search_df.iterrows()]
            sel = st.selectbox("Matches", options)
            if sel:
                sel_idx = int(sel.split(" — ")[0])
                selected_row = search_df.loc[sel_idx].to_dict()
                st.write("Selected row:")
                st.json({k: selected_row.get(k) for k in selected_row.keys() if pd.notna(selected_row.get(k))})

                if st.button("Confirm entry for this person"):
                    confirm_record = {
                        "confirmed_at": datetime.now().isoformat(),
                        "row_index": int(sel_idx),
                        "name": selected_row.get(COL_NAME, ""),
                        "congregation": selected_row.get(COL_CONGREGATION, ""),
                        "contact": selected_row.get(COL_CONTACT, "")
                    }
                    st.session_state["confirmed_entries"].append(confirm_record)
                    st.success(f"Confirmed: {confirm_record['name']}")

        st.subheader("Confirmed entries (this session)")
        confirmed_df = pd.DataFrame(st.session_state.get("confirmed_entries", []))
        if not confirmed_df.empty:
            st.dataframe(confirmed_df, use_container_width=True)
            csv_bytes = confirmed_df.to_csv(index=False).encode("utf-8")
            st.download_button("Download confirmed entries CSV", csv_bytes, "confirmed_entries.csv", "text/csv")
        else:
            st.info("No entries confirmed this session.")

# ------------------- DOWNLOAD -------------------
st.markdown("---")
st.write("Download the filtered dataset:")
csv = filtered.to_csv(index=False).encode("utf-8")
st.download_button("Download CSV", csv, "filtered_responses.csv", "text/csv")
