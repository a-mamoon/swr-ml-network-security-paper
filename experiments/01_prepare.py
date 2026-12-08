"""
Step 1: load the CIC-IDS2017 CSV files, clean them and save one compact file.

Usage:
    python 01_prepare.py --csv-dir "C:\\path\\to\\MachineLearningCVE" --out data_clean.pkl

What it does (this matches the Preprocessing subsection of the paper):
  1. concatenates the daily CSV files and cleans the column names
  2. removes identifier columns (IP addresses, ports, timestamps, flow id)
  3. replaces infinite values by missing values and drops rows with missing values
  4. removes exact duplicate rows
  5. keeps the original label, adds an attack family and a binary label
  6. stores the features as 32-bit floats to save memory

It prints every number you need for the paper (rows before/after each step,
class distribution, family distribution).
"""
import argparse, glob, os, sys
import numpy as np
import pandas as pd

ID_PATTERNS = ["flow id", "source ip", "src ip", "destination ip", "dst ip",
               "source port", "src port", "destination port", "dst port",
               "timestamp", "unnamed", "fwd header length.1"]

def family_of(label: str) -> str:
    """Group the original CIC-IDS2017 labels into attack families."""
    s = str(label).strip().lower()
    if s == "benign":
        return "BENIGN"
    if "portscan" in s or "port scan" in s:
        return "PortScan"
    if "ddos" in s or s.startswith("dos"):
        return "DoS/DDoS"
    if "patator" in s or ("brute force" in s and "web" not in s):
        return "BruteForce"
    if "web attack" in s:
        return "WebAttack"
    if "bot" in s:
        return "Botnet"
    if "infiltration" in s:
        return "Infiltration"
    if "heartbleed" in s:
        return "Heartbleed"
    return "Other"

def main():
    p = argparse.ArgumentParser()
    p.add_argument("--csv-dir", required=True, help="folder with the CIC-IDS2017 CSV files")
    p.add_argument("--out", default="data_clean.pkl")
    args = p.parse_args()

    files = sorted(glob.glob(os.path.join(args.csv_dir, "*.csv")))
    if not files:
        sys.exit(f"No CSV files found in {args.csv_dir}")
    print(f"Found {len(files)} CSV files:")
    for f in files:
        print("   ", os.path.basename(f))

    frames = []
    for f in files:
        df = pd.read_csv(f, low_memory=False, encoding="latin-1")
        df.columns = [c.strip() for c in df.columns]
        frames.append(df)
        print(f"  loaded {os.path.basename(f)}: {len(df):,} rows")
    data = pd.concat(frames, ignore_index=True)
    del frames
    n0 = len(data)
    print(f"\n[1] concatenated: {n0:,} rows, {data.shape[1]} columns")

    # label column (its name differs slightly between files)
    label_col = next((c for c in data.columns if c.strip().lower() == "label"), None)
    if label_col is None:
        sys.exit("No 'Label' column found.")
    labels = data[label_col].astype(str).str.strip()

    # [2] drop identifier columns
    drop = [c for c in data.columns
            if any(pat in c.lower() for pat in ID_PATTERNS) or c == label_col]
    X = data.drop(columns=drop)
    print(f"[2] dropped {len(drop)} identifier/label columns -> {X.shape[1]} features")
    print("    dropped:", ", ".join(drop))
    del data

    # keep only numeric features
    X = X.apply(pd.to_numeric, errors="coerce")

    # [3] inf -> NaN, drop NaN rows
    X = X.replace([np.inf, -np.inf], np.nan)
    keep = X.notna().all(axis=1)
    X, labels = X[keep], labels[keep]
    print(f"[3] after dropping rows with inf/NaN: {len(X):,} rows "
          f"({n0 - len(X):,} removed)")

    X = X.astype("float32")

    # [4] drop exact duplicates (features + label together)
    tmp = X.copy()
    tmp["__label__"] = labels.values
    before = len(tmp)
    tmp = tmp.drop_duplicates()
    print(f"[4] after dropping exact duplicates: {len(tmp):,} rows "
          f"({before - len(tmp):,} removed)")
    labels = tmp["__label__"]
    X = tmp.drop(columns="__label__")
    del tmp

    # [5] family + binary label
    out = X.reset_index(drop=True)
    out["label"] = labels.reset_index(drop=True).values
    out["family"] = out["label"].map(family_of)
    out["is_attack"] = (out["family"] != "BENIGN").astype("int8")

    print("\nClass distribution (binary):")
    print(out["is_attack"].value_counts().rename({0: "benign", 1: "attack"}).to_string())
    print("\nFamily distribution:")
    print(out["family"].value_counts().to_string())
    print("\nOriginal labels:")
    print(out["label"].value_counts().to_string())

    out.to_pickle(args.out)
    print(f"\nSaved {len(out):,} rows x {out.shape[1]} columns to {args.out}")

if __name__ == "__main__":
    main()
