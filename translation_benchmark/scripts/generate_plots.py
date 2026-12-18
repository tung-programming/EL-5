from textwrap import fill

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from sklearn.metrics import ConfusionMatrixDisplay

from ..common import LANGUAGES, arguments, dump, load, read

COLORS = ["#116B72", "#BC5026"]
QUALITY = ["bleu_scores", "chrf_scores", "ter_scores", "exact_match_accuracy", "mathematical_validity",
           "critical_error_rate", "human_simplicity", "human_weighted_score"]


def generate(out):
    ev = load(out / "evaluation.json")
    results = [ev["results"][l] for l in LANGUAGES]
    raw = read(out / "raw_translations.csv")
    folder = out / "plots"
    folder.mkdir(exist_ok=True)
    labels = ["Kannada", "Hindi"]
    saved, pending = [], {}
    plt.rcParams.update({"font.size": 11, "axes.spines.top": False, "axes.spines.right": False})

    def finish(fig, name):
        fig.tight_layout()
        for ext in ("png", "svg"):
            fig.savefig(folder / f"{name}.{ext}", dpi=300, bbox_inches="tight")
        plt.close(fig)
        saved.append(name)

    def skip(name, reason="Awaiting approved reviews or a defined denominator"):
        pending[name] = reason
        for ext in ("png", "svg"):
            (folder / f"{name}.{ext}").unlink(missing_ok=True)

    def bars(name, title, xticks, values, unit):
        if not any(x is not None for series in values for x in series):
            skip(name)
            return
        fig, ax = plt.subplots(figsize=(max(7.5, 1.85*len(xticks)), 5.3))
        for i, series in enumerate(values):
            xs = [(j, v) for j, v in enumerate(series) if v is not None]
            if not xs:
                continue
            rects = ax.bar([j + (i-.5)*.38 for j, _ in xs], [v for _, v in xs],
                           color=COLORS[i], label=labels[i], width=.36)
            ax.bar_label(rects, fmt="%.0f" if unit == "Flags" else "%.2f", padding=4, fontsize=9)
        ax.set_xticks(range(len(xticks)), [fill(t, 16) for t in xticks], fontsize=9)
        ax.set_ylabel(unit)
        ax.set_ylim(0, max(ax.get_ylim()[1]*1.15, 1))
        ax.grid(axis="y", alpha=.22)
        ax.set_axisbelow(True)
        ax.set_title(title, loc="left", pad=38, fontweight="bold")
        ax.legend(frameon=False, loc="lower left", bbox_to_anchor=(0, 1), ncol=2)
        finish(fig, name)

    for j, name in enumerate(QUALITY):
        title = results[0]["quality"][j]["metric"]
        bars(name, title, ["NLLB-200"], [[r["quality"][j]["value"]] for r in results], title)
    for key in ("accuracy", "precision", "recall", "f1_score"):
        bars(key, "Validator "+key.replace("_"," "), ["NLLB outputs", "Held-out challenge"],
             [[c.get(key) for c in r["classification"].values()] for r in results], "Fraction on decided cases")
    for name, title, ticks, keys, unit in [
        ("latency", "Translation latency", ["Mean", "Median", "95th percentile"], ["mean_ms","median_ms","p95_ms"], "ms per sentence"),
        ("memory_usage", "Peak memory", ["Process RAM", "GPU allocated", "GPU reserved"],
         ["peak_ram_mb","peak_vram_mb","reserved_vram_mb"], "MiB"),
        ("translation_success_rate", "Translation success rate", ["Non-truncated outputs"], ["success_rate"], "Fraction"),
    ]:
        bars(name, title, ticks, [[r["performance"][k] for k in keys] for r in results], unit)
    bars("preservation_rates", "Automatic preservation checks", ["Numbers", "Operations"],
         [[r["quality"][i]["value"] for i in (8,10)] for r in results], "Passes / applicable (%)")
    for table, name, title, field, measure in [
        ("category_validity", "category_wise_validity", "Human-reviewed mathematical validity", "category", "validity_pct"),
        ("error_distribution", "mathematical_error_distribution", "Reported errors by category", "error_category", "count"),
    ]:
        def key(row):
            return row[field].replace("_"," ") + (" ("+row["detection_source"]+")" if "detection_source" in row else "")
        items = ev["tables"][table]
        ticks = sorted({key(row) for row in items})
        bars(name, title, ticks, [[next((row[measure] for row in items if key(row)==k and row["language"]==l),
              None if field=="category" else 0) for k in ticks] for l in LANGUAGES],
              "Flags" if field!="category" else "Valid (%)")
    fig, ax = plt.subplots(figsize=(8,4))
    data = [[float(r["latency_ms"]) for r in raw if r["target_language"]==l and r["status"]=="success"]
            for l in LANGUAGES]
    if any(data):
        ax.hist(data, bins=20, label=labels, color=COLORS)
        ax.legend(frameon=False)
        ax.set(title="Successful translations", xlabel="Latency (ms)", ylabel="Sentences")
        finish(fig, "latency_distribution")
    else:
        plt.close(fig)
        skip("latency_distribution", "No successful translations")

    for index, prefix in [(0, ""), (1, "challenge_")]:
        cms = [list(r["matrices"].values())[index] for r in results]
        for suffix, kind in [("", "raw"), ("_normalized", "normalized"), ("_decided", "decided")]:
            for langs, name in [([0], prefix+"confusion_matrix_kannada"), ([1], prefix+"confusion_matrix_hindi"),
                                ([0,1], "challenge_confusion_matrices" if index else "confusion_matrices_combined")]:
                if not all(cms[i] for i in langs):
                    skip(name+suffix)
                    continue
                fig, axes = plt.subplots(1, len(langs), figsize=(5*len(langs),4), squeeze=False)
                for ax, i in zip(axes[0], langs):
                    cm = np.array(cms[i][kind], dtype=float)
                    if kind == "decided":
                        ConfusionMatrixDisplay(cm, display_labels=["Valid","Invalid"]).plot(
                            ax=ax, cmap="Blues", colorbar=False, values_format=".0f")
                    else:
                        ax.imshow(cm, cmap="Blues", vmin=0, vmax=1 if kind=="normalized" else max(1,cm.max()))
                        ax.set_xticks(range(3), ["Valid","Invalid","Unknown"])
                        ax.set_yticks(range(2), ["Valid","Invalid"])
                        for (y,x), v in np.ndenumerate(cm):
                            txt = "n/a" if np.isnan(v) else f"{v:.1%}" if kind=="normalized" else str(int(v))
                            ax.text(x,y,txt,ha="center",va="center",
                                    color="white" if v>ax.images[0].get_clim()[1]*.55 else "black")
                    ax.set(title=labels[i]+(" challenge" if index else " translations"), xlabel="Validator", ylabel="Human label")
                finish(fig, name+suffix)
    dump(folder / "index.json", dict(generated=saved, skipped=pending))
    print("Generated", saved)


if __name__ == "__main__":
    generate(arguments().output_dir)
