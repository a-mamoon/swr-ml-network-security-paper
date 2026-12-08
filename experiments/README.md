# SWR experiments: ML-based network intrusion detection on CIC-IDS2017

Three scripts that produce the results of the paper.

## 1. Install

Install Python 3.11 or newer from python.org (tick "Add Python to PATH"), then:

    pip install pandas numpy scikit-learn xgboost matplotlib

## 2. Get the data

Download the CSV version of CIC-IDS2017 from the Canadian Institute for
Cybersecurity: https://www.unb.ca/cic/datasets/ids-2017.html
Fill the short form, download `MachineLearningCSV.zip` and unzip it. You get a
folder `MachineLearningCVE` with eight CSV files, one per capture day.

## 3. Run

    python 01_prepare.py --csv-dir "C:\path\to\MachineLearningCVE" --out data_clean.pkl
    python 02_run_experiments.py --data data_clean.pkl --seeds 3 --sample 400000
    python 03_make_report.py --results results_raw.csv

Step 1 prints every number the paper needs: rows before and after each cleaning
step, the class distribution and the family distribution. Copy them into the
paper.

Step 2 writes `results_raw.csv`, one row per model, scenario, held-out family
and seed.

Step 3 writes `table_results.tex`, `table_family.tex`, `fig_family.png` and
`summary.txt`.

## Notes

`--sample N` takes a stratified subsample of N rows, which keeps the memory use
low on a laptop with 8 GB of RAM. If you use it, say so in the paper: the
evaluation then runs on N flows, not on the full dataset. Start with 400000;
drop to 200000 if the machine runs out of memory, raise it or remove the option
if it finishes quickly.

`--min-family N` skips attack families with fewer than N rows in Scenario B.
Infiltration and Heartbleed have very few flows in CIC-IDS2017, so leaving them
out keeps the held-out recall meaningful. The script prints which families it
skipped; report that in the paper too.
