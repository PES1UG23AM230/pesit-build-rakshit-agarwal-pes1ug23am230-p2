# Rider COD Cash Reconciliation

## 1. How to Run
Install the dependencies using:

`pip install -r requirements.txt`

Run the application using:

`streamlit run app.py`

Open http://localhost:8501 in your browser.

## 2. Assumptions I Made
- Shipment ID uniquely identifies each shipment.
- Exact duplicate collection records are removed.
- Amounts containing commas are converted into numeric values.
- Difference is calculated as Expected Amount minus Collected Amount.
- A shipment with zero expected COD and no collection is not considered a mismatch.
- Rider-wise totals are calculated using the rider IDs recorded in the respective files.

## 3. One Thing the AI Got Wrong and How I Caught It
Initially, the AI treated a shipment with zero expected COD and no collection as a mismatch. I checked the output and corrected the logic to exclude this case.

## 4. One Bug I Hit and How I Fixed It
The application could not find the CSV files because their filenames contained `(1)`. I renamed them to match the filenames expected by the application.

## 5. What I Would Do With More Time
I would improve the interface, add downloadable reconciliation reports, and include more detailed validation and filtering options.
