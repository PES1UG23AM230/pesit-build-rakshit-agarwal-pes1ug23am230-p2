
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
    expected_clean[col] = expected_clean[col].fillna("").astype(str).str.strip()
    collections_clean[col] = collections_clean[col].fillna("").astype(str).str.strip()

# Replace missing rider IDs
for df in [expected_clean, collections_clean]:
    df["rider_id"] = df["rider_id"].replace(
        ["", "nan", "NaN", "None", "null"], "Unknown"
    )

# Validate shipment IDs
for df in [expected_clean, collections_clean]:
    df["shipment_id"] = df["shipment_id"].replace(
        ["", "nan", "NaN", "None", "null"], "Unknown"
    )

expected_clean["expected_amount"] = pd.to_numeric(
    expected_clean["expected_amount"], errors="coerce"
)

collections_clean["amount"] = pd.to_numeric(
    collections_clean["amount"].astype(str).str.replace(
        ",", "", regex=False
    ),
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

# ---------------- RECONCILIATION ----------------

mismatches = []

# One mismatch row per expected shipment
for _, row in expected_clean.iterrows():

    shipment = row["shipment_id"]
    expected_rider = row["rider_id"]
    expected_amount = row["expected_amount"]

    records = collections_clean[
        collections_clean["shipment_id"] == shipment
    ]

    if records.empty:

        if expected_amount != 0:
            mismatches.append({
                "Shipment ID": shipment,
                "Expected Rider": expected_rider,
                "Recorded Rider": "-",
                "Expected Amount": expected_amount,
                "Collected Amount": 0,
                "Difference": expected_amount,
                "Reason": "Missing collection"
            })

        continue

    # Combine collections from ALL riders
    collected_amount = records["amount"].sum()

    recorded_riders = sorted(records["rider_id"].unique())

    wrong_riders = [
        rider for rider in recorded_riders
        if rider != expected_rider
    ]

    # Correct difference calculation
    difference = expected_amount - collected_amount

    reasons = []

    # Check rider mismatch
    if wrong_riders:

        wrong_text = ", ".join(wrong_riders)

        if expected_rider not in recorded_riders:
            reasons.append(
                f"Wrong rider ({wrong_text}); "
                f"assigned rider {expected_rider} has no collection"
            )
        else:
            reasons.append(
                f"Additional collection under wrong rider ({wrong_text})"
            )

    # Check amount mismatch
    if difference > 0:
        reasons.append("Short collection")

    elif difference < 0:
        reasons.append("Excess collection")

    # Check negative entries
    negative_records = records[
        records["amount"] < 0
    ]

    if not negative_records.empty:
        reasons.append("Negative collection amount recorded")

    if reasons:
        mismatches.append({
            "Shipment ID": shipment,
            "Expected Rider": expected_rider,
            "Recorded Rider": ", ".join(recorded_riders),
            "Expected Amount": expected_amount,
            "Collected Amount": collected_amount,
            "Difference": difference,
            "Reason": "; ".join(reasons)
        })


# ---------------- UNEXPECTED SHIPMENTS ----------------

expected_ids = set(expected_clean["shipment_id"])

unexpected = collections_clean[
    ~collections_clean["shipment_id"].isin(expected_ids)
]

for shipment, records in unexpected.groupby("shipment_id"):

    collected_amount = records["amount"].sum()

    recorded_riders = sorted(records["rider_id"].unique())

    reasons = ["Unexpected shipment"]

    if (records["amount"] < 0).any():
        reasons.append("Negative collection amount recorded")

    mismatches.append({
        "Shipment ID": shipment,
        "Expected Rider": "-",
        "Recorded Rider": ", ".join(recorded_riders),
        "Expected Amount": 0,
        "Collected Amount": collected_amount,
        "Difference": -collected_amount,
        "Reason": "; ".join(reasons)
    })


mismatch_report = pd.DataFrame(
    mismatches,
    columns=[
        "Shipment ID",
        "Expected Rider",
        "Recorded Rider",
        "Expected Amount",
        "Collected Amount",
        "Difference",
        "Reason"
    ]
)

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

rider_report = pd.DataFrame({
    "Rider ID": all_riders
})

rider_report["Total Expected"] = (
    rider_report["Rider ID"].map(expected_totals).fillna(0)
)

rider_report["Total Collected"] = (
    rider_report["Rider ID"].map(collected_totals).fillna(0)
)

rider_report["Difference"] = (
    rider_report["Total Expected"] -
    rider_report["Total Collected"]
)

# ---------------- DASHBOARD SUMMARY ----------------

total_expected = expected_clean["expected_amount"].sum()
total_collected = collections_clean["amount"].sum()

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

    st.write(
        "Negative collection records:",
        int((collections_clean["amount"] < 0).sum())
    )

    st.write(
        "Records with missing rider IDs:",
        int((collections_clean["rider_id"] == "Unknown").sum())
    )

st.caption("Rider COD Reconciliation | P2 Project")
