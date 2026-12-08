"""
Step 2: run both evaluation scenarios and save the raw results.

Usage:
    python 02_run_experiments.py --data data_clean.pkl --seeds 3 --sample 400000

Scenario A: stratified random split, 70% train / 30% test.
Scenario B: leave-one-attack-family-out. For each family, train on benign
            traffic plus all the other families, test on benign traffic plus
            the held-out family.

Models: Random Forest, XGBoost, MLP, all with default settings.
Metrics: precision, recall, F1 and false positive rate, attack = positive class.

Results are written to results_raw.csv (one row per model/scenario/seed).
"""
import argparse, time, json
import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.neural_network import MLPClassifier
from sklearn.preprocessing import StandardScaler
from sklearn.model_selection import train_test_split
from sklearn.metrics import confusion_matrix
from xgboost import XGBClassifier

def metrics(y_true, y_pred):
    tn, fp, fn, tp = confusion_matrix(y_true, y_pred, labels=[0, 1]).ravel()
    P = tp / (tp + fp) if tp + fp else 0.0
    R = tp / (tp + fn) if tp + fn else 0.0
    F1 = 2 * P * R / (P + R) if P + R else 0.0
    FPR = fp / (fp + tn) if fp + tn else 0.0
    return dict(P=P, R=R, F1=F1, FPR=FPR, TP=int(tp), FP=int(fp), TN=int(tn), FN=int(fn))

def build(name, seed):
    if name == "RandomForest":
        return RandomForestClassifier(random_state=seed, n_jobs=-1)
    if name == "XGBoost":
        return XGBClassifier(random_state=seed, n_jobs=-1, tree_method="hist",
                             eval_metric="logloss")
    if name == "MLP":
        return MLPClassifier(random_state=seed, max_iter=60, early_stopping=True)
    raise ValueError(name)

MODELS = ["RandomForest", "XGBoost", "MLP"]

def fit_predict(name, Xtr, ytr, Xte, seed):
    if name == "MLP":
        sc = StandardScaler().fit(Xtr)          # scaler fitted on training data only
        Xtr, Xte = sc.transform(Xtr), sc.transform(Xte)
    m = build(name, seed)
    t0 = time.time()
    m.fit(Xtr, ytr)
    train_s = time.time() - t0
    t0 = time.time()
    pred = m.predict(Xte)
    pred_s = time.time() - t0
    return pred, train_s, pred_s

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default="data_clean.pkl")
    ap.add_argument("--seeds", type=int, default=3)
    ap.add_argument("--benign-cap", type=int, default=0,
                    help="if >0, keep at most this many benign rows and keep ALL "
                         "attack rows (report this number in the paper)")
    ap.add_argument("--sample", type=int, default=0,
                    help="if >0, use a stratified subsample of this many rows "
                         "(report this number in the paper)")
    ap.add_argument("--min-family", type=int, default=1000,
                    help="families with fewer rows than this are skipped in Scenario B")
    ap.add_argument("--out", default="results_raw.csv")
    args = ap.parse_args()

    df = pd.read_pickle(args.data)
    print(f"Loaded {len(df):,} rows")

    if args.benign_cap:
        ben = df[df["family"] == "BENIGN"]
        att = df[df["family"] != "BENIGN"]
        if len(ben) > args.benign_cap:
            ben = ben.sample(args.benign_cap, random_state=0)
        df = (pd.concat([ben, att])
                .sample(frac=1, random_state=0)
                .reset_index(drop=True))
        print(f"Benign rows capped at {args.benign_cap:,}: now {len(ben):,} benign "
              f"+ {len(att):,} attack = {len(df):,} rows (report this in the paper)")

    if args.sample and args.sample < len(df):
        df, _ = train_test_split(df, train_size=args.sample,
                                 stratify=df["family"], random_state=0)
        df = df.reset_index(drop=True)
        print(f"Stratified subsample: {len(df):,} rows "
              f"(report this in the paper)")

    feat = [c for c in df.columns if c not in ("label", "family", "is_attack")]
    X = df[feat].to_numpy(dtype="float32")
    y = df["is_attack"].to_numpy()
    fam = df["family"].to_numpy()
    print(f"{len(feat)} features, {y.sum():,} attack rows, {(y == 0).sum():,} benign rows")
    print("\nRows per family:")
    print(pd.Series(fam).value_counts().to_string())
    t_start = time.time()

    rows = []

    # ---------------- Scenario A ----------------
    for seed in range(args.seeds):
        Xtr, Xte, ytr, yte = train_test_split(
            X, y, test_size=0.30, stratify=y, random_state=seed)
        for name in MODELS:
            pred, ts, ps = fit_predict(name, Xtr, ytr, Xte, seed)
            r = metrics(yte, pred)
            r.update(scenario="A", family="all", model=name, seed=seed,
                     n_train=len(ytr), n_test=len(yte),
                     train_s=round(ts, 1), predict_s=round(ps, 1))
            rows.append(r)
            print(f"A seed={seed} {name:13s} F1={r['F1']:.4f} R={r['R']:.4f} FPR={r['FPR']:.5f}")

    # ---------------- Scenario B ----------------
    families = [f for f in pd.Series(fam).value_counts().index
                if f != "BENIGN" and (fam == f).sum() >= args.min_family]
    skipped = [f for f in pd.Series(fam).unique()
               if f != "BENIGN" and f not in families]
    print(f"\nScenario B families: {families}")
    if skipped:
        print(f"Skipped (fewer than {args.min_family} rows): {skipped}")

    benign_idx = np.where(fam == "BENIGN")[0]
    for seed in range(args.seeds):
        rng = np.random.default_rng(seed)
        perm = rng.permutation(benign_idx)
        cut = int(0.70 * len(perm))
        b_tr, b_te = perm[:cut], perm[cut:]
        for held in families:
            held_idx = np.where(fam == held)[0]
            other_idx = np.where((fam != "BENIGN") & (fam != held))[0]
            tr = np.concatenate([b_tr, other_idx])
            te = np.concatenate([b_te, held_idx])
            for name in MODELS:
                pred, ts, ps = fit_predict(name, X[tr], y[tr], X[te], seed)
                r = metrics(y[te], pred)
                r.update(scenario="B", family=held, model=name, seed=seed,
                         n_train=len(tr), n_test=len(te),
                         train_s=round(ts, 1), predict_s=round(ps, 1))
                rows.append(r)
                print(f"B seed={seed} held={held:13s} {name:13s} "
                      f"R={r['R']:.4f} F1={r['F1']:.4f} FPR={r['FPR']:.5f}")

    out = pd.DataFrame(rows)
    out.to_csv(args.out, index=False)
    print(f"\nSaved {len(out)} result rows to {args.out}")
    print(f"Total run time: {(time.time() - t_start) / 60:.1f} minutes")

if __name__ == "__main__":
    main()
