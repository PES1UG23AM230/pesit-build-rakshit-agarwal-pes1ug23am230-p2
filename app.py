
import streamlit as st
import pandas as pd
from pathlib import Path

# ---------------- PAGE SETTINGS ----------------

st.set_page_config(
    page_title="Rider COD Reconciliation",
    page_icon="💰",
    layout="wide"
)

st.title("Rider COD Cash Reconciliation")
st.caption("Daily reconciliation report | Expected vs Actual Collections")

# ---------------- LOAD CSV FILES ----------------

BASE_DIR = Path(__file__).resolve().parent

expected_file = BASE_DIR / "p2_expected_cod.csv"
collections_file = BASE_DIR / "p2_collections.csv"

if not expected_file.exists() or not collections_file.exists():
    st.error("Required CSV files are missing from the project folder.")
    st.stop()

expected = pd.read_csv(expected_file)
collections = pd.read_csv(collections_file)

# ---------------- CLEAN DATA ----------------

expected_clean = expected.copy()
collections_clean = collections.copy()

for col in ["shipment_id", "rider_id"]:
    expected_clean[col] = expected_clean[col].astype(str).str.strip()
    collections_clean[col] = collections_clean[col].astype(str).str.strip()

expected_clean["expected_amount"] = pd.to_numeric(
    expected_clean["expected_amount"], errors="coerce"
)

collections_clean["amount"] = pd.to_numeric(
    collections_clean["amount"].astype(str).str.replace(",", "", regex=False),
    errors="coerce"
)

if expected_clean["expected_amount"].isna().any():
    st.error("Invalid expected amounts found in the expected COD file.")
    st.stop()

if collections_clean["amount"].isna().any():
    st.error("Invalid collection amounts found in the collections file.")
    st.stop()

# Remove exact duplicate records only
original_count = len(collections_clean)
collections_clean = collections_clean.drop_duplicates()
duplicates_removed = original_count - len(collections_clean)

# ---------------- GROUP COLLECTIONS ----------------

collection_groups = (
    collections_clean
    .groupby(["shipment_id", "rider_id"], as_index=False)["amount"]
    .sum()
)

# ---------------- RECONCILIATION ----------------

mismatches = []

for _, row in expected_clean.iterrows():

    shipment = row["shipment_id"]
    expected_rider = row["rider_id"]
    expected_amount = row["expected_amount"]

    records = collection_groups[
        collection_groups["shipment_id"] == shipment
    ]

    correct_records = records[
        records["rider_id"] == expected_rider
    ]

    wrong_records = records[
        records["rider_id"] != expected_rider
    ]

    if correct_records.empty:

        if wrong_records.empty and expected_amount != 0:
            mismatches.append({
                "Shipment ID": shipment,
                "Expected Rider": expected_rider,
                "Recorded Rider": "-",
                "Expected Amount": expected_amount,
                "Collected Amount": 0,
                "Difference": expected_amount,
                "Reason": "Missing collection"
            })

    else:
        collected_amount = correct_records["amount"].sum()

        if collected_amount != expected_amount:
            reason = (
                "Short collection"
                if collected_amount < expected_amount
                else "Excess collection"
            )

            mismatches.append({
                "Shipment ID": shipment,
                "Expected Rider": expected_rider,
                "Recorded Rider": expected_rider,
                "Expected Amount": expected_amount,
                "Collected Amount": collected_amount,
                "Difference": expected_amount - collected_amount,
                "Reason": reason
            })

    # Wrong rider collections
    for _, wrong in wrong_records.iterrows():

        reason = (
            "Wrong rider; assigned rider has no collection"
            if correct_records.empty
            else "Additional collection under wrong rider"
        )

        if wrong["amount"] < 0:
            reason += "; negative amount"

        mismatches.append({
            "Shipment ID": shipment,
            "Expected Rider": expected_rider,
            "Recorded Rider": wrong["rider_id"],
            "Expected Amount": expected_amount,
            "Collected Amount": wrong["amount"],
            "Difference": 0 - wrong["amount"],
            "Reason": reason
        })

    # Negative collection under the correct rider
    if not correct_records.empty:
        if (correct_records["amount"] < 0).any():
            mismatches.append({
                "Shipment ID": shipment,
                "Expected Rider": expected_rider,
                "Recorded Rider": expected_rider,
                "Expected Amount": expected_amount,
                "Collected Amount": correct_records["amount"].sum(),
                "Difference": expected_amount - correct_records["amount"].sum(),
                "Reason": "Negative collection amount"
            })

# Unexpected shipments
expected_ids = set(expected_clean["shipment_id"])

unexpected = collection_groups[
    ~collection_groups["shipment_id"].isin(expected_ids)
]

for _, row in unexpected.iterrows():

    reason = "Unexpected shipment"

    if row["amount"] < 0:
        reason += "; negative amount"

    mismatches.append({
        "Shipment ID": row["shipment_id"],
        "Expected Rider": "-",
        "Recorded Rider": row["rider_id"],
        "Expected Amount": 0,
        "Collected Amount": row["amount"],
        "Difference": -row["amount"],
        "Reason": reason
    })

mismatch_report = pd.DataFrame(mismatches)

# ---------------- RIDER-WISE TOTALS ----------------

expected_totals = expected_clean.groupby("rider_id")[
    "expected_amount"
].sum()

collected_totals = collections_clean.groupby("rider_id")[
    "amount"
].sum()

all_riders = sorted(
    set(expected_totals.index) | set(collected_totals.index)
)

rider_report = pd.DataFrame({"Rider ID": all_riders})

rider_report["Total Expected"] = (
    rider_report["Rider ID"].map(expected_totals).fillna(0)
)

rider_report["Total Collected"] = (
    rider_report["Rider ID"].map(collected_totals).fillna(0)
)

rider_report["Difference"] = (
    rider_report["Total Expected"] - rider_report["Total Collected"]
)

# ---------------- DASHBOARD SUMMARY ----------------

total_expected = rider_report["Total Expected"].sum()
total_collected = rider_report["Total Collected"].sum()
overall_difference = total_expected - total_collected

st.header("Overall Summary")

c1, c2, c3, c4 = st.columns(4)

c1.metric("Total Expected", f"₹{total_expected:,.2f}")
c2.metric("Total Collected", f"₹{total_collected:,.2f}")
c3.metric("Difference", f"₹{overall_difference:,.2f}")
c4.metric("Mismatches", len(mismatch_report))

st.divider()

# ---------------- RIDER REPORT ----------------

st.header("Rider-wise Reconciliation")

st.dataframe(
    rider_report.style.format({
        "Total Expected": "₹{:,.2f}",
        "Total Collected": "₹{:,.2f}",
        "Difference": "₹{:,.2f}"
    }),
    use_container_width=True,
    hide_index=True
)

# ---------------- MISMATCH REPORT ----------------

st.header("Shipment Mismatch Details")

if mismatch_report.empty:
    st.success("No mismatched shipments found.")
else:
    rider_options = ["All Riders"] + all_riders

    selected_rider = st.selectbox(
        "Filter by expected rider",
        rider_options
    )

    filtered_report = mismatch_report.copy()

    if selected_rider != "All Riders":
        filtered_report = filtered_report[
            filtered_report["Expected Rider"] == selected_rider
        ]

    st.dataframe(
        filtered_report.style.format({
            "Expected Amount": "₹{:,.2f}",
            "Collected Amount": "₹{:,.2f}",
            "Difference": "₹{:,.2f}"
        }),
        use_container_width=True,
        hide_index=True
    )

# ---------------- DATA QUALITY INFORMATION ----------------

with st.expander("Data cleaning information"):
    st.write("Original collection records:", original_count)
    st.write("Exact duplicate records removed:", duplicates_removed)
    st.write("Final collection records:", len(collections_clean))
    st.write("Negative collection records:",
             int((collections_clean["amount"] < 0).sum()))

st.caption("Rider COD Reconciliation | P2 Project")
