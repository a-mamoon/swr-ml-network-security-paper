"""
Step 3: turn results_raw.csv into the table and the figure for the paper.

Usage:
    python 03_make_report.py --results results_raw.csv

Produces:
    table_results.tex   LaTeX table (mean +- std per model and scenario)
    table_family.tex    LaTeX table of recall per held-out family
    fig_family.png      bar chart of recall per held-out family
    summary.txt         the numbers written out in plain sentences
"""
import argparse
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

MODELS = ["RandomForest", "XGBoost", "MLP"]
PRETTY = {"RandomForest": "Random Forest", "XGBoost": "XGBoost", "MLP": "MLP"}

def ms(df, col):
    return df[col].mean(), df[col].std(ddof=0)

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--results", default="results_raw.csv")
    args = ap.parse_args()
    df = pd.read_csv(args.results)

    # ---- main table: scenario A, and scenario B averaged over families ----
    lines = [r"\begin{table}[t]",
             r"\caption{Results of both evaluation scenarios, mean $\pm$ standard deviation}",
             r"\begin{center}",
             r"\begin{tabular}{|l|c|c|c|c|c|}", r"\hline",
             r"\textbf{Model} & \textbf{Scen.} & \textbf{P} & \textbf{R} & "
             r"\textbf{F1} & \textbf{FPR} \\", r"\hline"]
    summary = []
    for model in MODELS:
        for sc in ["A", "B"]:
            sub = df[(df.model == model) & (df.scenario == sc)]
            if sub.empty:
                continue
            cells = []
            for c in ["P", "R", "F1", "FPR"]:
                m, s = ms(sub, c)
                d = 4 if c == "FPR" else 3
                cells.append(f"{m:.{d}f} $\\pm$ {s:.{d}f}")
            lines.append(f"{PRETTY[model]} & {sc} & " + " & ".join(cells) + r" \\")
            lines.append(r"\hline")
            summary.append(f"{PRETTY[model]} scenario {sc}: "
                           + ", ".join(f"{c}={ms(sub,c)[0]:.4f}+-{ms(sub,c)[1]:.4f}"
                                       for c in ["P","R","F1","FPR"]))
    lines += [r"\end{tabular}", r"\label{tab:results}", r"\end{center}", r"\end{table}"]
    open("table_results.tex", "w").write("\n".join(lines) + "\n")

    # ---- gap between the scenarios ----
    summary.append("")
    for model in MODELS:
        a = df[(df.model == model) & (df.scenario == "A")]["F1"]
        b = df[(df.model == model) & (df.scenario == "B")]["F1"]
        if len(a) and len(b):
            summary.append(f"{PRETTY[model]}: F1 drops from {a.mean():.4f} (A) "
                           f"to {b.mean():.4f} (B), a drop of {a.mean()-b.mean():.4f}")

    # ---- ranking (RQ3) ----
    summary.append("")
    for sc in ["A", "B"]:
        rank = (df[df.scenario == sc].groupby("model")["F1"].mean()
                .sort_values(ascending=False))
        summary.append(f"Ranking by F1 in scenario {sc}: "
                       + " > ".join(f"{PRETTY[m]} ({v:.4f})" for m, v in rank.items()))

    # ---- per-family table and figure ----
    b = df[df.scenario == "B"]
    if not b.empty:
        piv = b.pivot_table(index="family", columns="model", values="R", aggfunc="mean")
        piv = piv[[m for m in MODELS if m in piv.columns]]
        fl = [r"\begin{table}[t]",
              r"\caption{Recall on each held-out attack family (Scenario B)}",
              r"\begin{center}",
              r"\begin{tabular}{|l|" + "c|" * len(piv.columns) + "}", r"\hline",
              r"\textbf{Held-out family} & "
              + " & ".join(rf"\textbf{{{PRETTY[c]}}}" for c in piv.columns) + r" \\",
              r"\hline"]
        for fam, row in piv.iterrows():
            fl.append(f"{fam} & " + " & ".join(f"{v:.3f}" for v in row) + r" \\")
            fl.append(r"\hline")
        fl += [r"\end{tabular}", r"\label{tab:family}", r"\end{center}", r"\end{table}"]
        open("table_family.tex", "w").write("\n".join(fl) + "\n")

        ax = piv.plot(kind="bar", figsize=(7, 3.5), rot=20)
        ax.set_ylabel("Recall on the held-out family")
        ax.set_xlabel("")
        ax.set_ylim(0, 1)
        ax.legend([PRETTY[c] for c in piv.columns], fontsize=8)
        plt.tight_layout()
        plt.savefig("fig_family.png", dpi=200)
        summary.append("")
        summary.append("Recall per held-out family (mean over seeds):")
        summary.append(piv.round(4).to_string())

    open("summary.txt", "w").write("\n".join(summary) + "\n")
    print("\n".join(summary))
    print("\nWrote table_results.tex, table_family.tex, fig_family.png, summary.txt")

if __name__ == "__main__":
    main()
