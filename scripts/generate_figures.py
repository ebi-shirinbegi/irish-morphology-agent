"""generate publication figures for the ieee paper and word report from saved json outputs."""

from __future__ import annotations

import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch


root = Path(__file__).resolve().parent.parent
out_dir = root / "paper" / "figures"
docs_fig_dir = root / "docs" / "figures"
out_dir.mkdir(parents=True, exist_ok=True)
docs_fig_dir.mkdir(parents=True, exist_ok=True)

plt.rcParams.update(
    {
        "font.family": "serif",
        "font.serif": ["Georgia", "DejaVu Serif", "Times New Roman"],
        "axes.edgecolor": "#cbd5e1",
        "axes.linewidth": 0.8,
        "axes.grid": True,
        "grid.color": "#e2e8f0",
        "grid.linestyle": "--",
        "grid.linewidth": 0.6,
        "figure.facecolor": "white",
        "axes.facecolor": "#fcfdfb",
        "savefig.dpi": 300,
    }
)

moss = "#2d5a3d"
teal = "#0f766e"
amber = "#b45309"
slate = "#475569"
light_gray = "#94a3b8"
crimson = "#991b1b"


def _load_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def _save_both(fig: plt.Figure, stem: str) -> None:
    fig.savefig(out_dir / f"{stem}.pdf", bbox_inches="tight")
    fig.savefig(out_dir / f"{stem}.png", dpi=300, bbox_inches="tight")
    fig.savefig(docs_fig_dir / f"{stem}.png", dpi=300, bbox_inches="tight")
    plt.close(fig)


def make_architecture_figure() -> None:
    fig, ax = plt.subplots(figsize=(10.0, 4.35))
    ax.set_xlim(0, 128)
    ax.set_ylim(0, 56)
    ax.axis("off")

    def box(x: float, y: float, w: float, h: float, title: str, body: str, fc: str, ec: str, tc: str = "#1e293b", tsize: float = 8.4, bsize: float = 7.0) -> None:
        patch = FancyBboxPatch(
            (x, y),
            w,
            h,
            boxstyle="round,pad=0.35,rounding_size=1.2",
            facecolor=fc,
            edgecolor=ec,
            linewidth=1.3,
        )
        ax.add_patch(patch)
        ax.text(x + w / 2, y + h - 1.4, title, ha="center", va="top", fontsize=tsize, fontweight="bold", color=tc)
        ax.text(x + w / 2, y + h - 4.8, body, ha="center", va="top", fontsize=bsize, color="#334155", linespacing=1.32)

    def arrow(x1: float, y1: float, x2: float, y2: float) -> None:
        ax.annotate(
            "",
            xy=(x2, y2),
            xytext=(x1, y1),
            arrowprops=dict(arrowstyle="-|>,head_width=0.35,head_length=0.55", color=slate, lw=1.25),
        )

    # left inputs column
    box(
        1.5,
        29.5,
        24.5,
        23.5,
        "Low-Resource Inputs",
        "Labelled Seed (50 sents)\n367 nouns, 319 forms\nNo gold UD FEATS\n\nRaw Irish Corpus\n3,949 unlabelled sents\n12,680 surface types",
        "#f1f5f9",
        slate,
    )

    # stateful 3-stage agent loop top center
    outer = FancyBboxPatch((32.5, 28.5), 61.0, 25.0, boxstyle="round,pad=0.35,rounding_size=1.4", facecolor="#f4f8f4", edgecolor=moss, linewidth=1.4)
    ax.add_patch(outer)
    ax.text(63.0, 52.0, "Stateful 3-Stage Fieldwork Agent (qwen3:8b, zero cost)", ha="center", va="top", fontsize=8.8, fontweight="bold", color=moss)

    box(34.3, 30.2, 17.5, 17.5, "Stage 1", "Seed Prefix\nInduction\n(lenition &\neclipsis)", "#ffffff", moss, moss, 8.2, 7.0)
    box(54.2, 30.2, 17.5, 17.5, "Stage 2", "Unsupervised\nCorpus Scan\n(t-, n-, h,\nph, dt, sh)", "#ffffff", teal, teal, 8.2, 7.0)
    box(74.1, 30.2, 17.5, 17.5, "Stage 3", "Corpus-Checked\nSuffix Rules\n(slenderize &\nplurals)", "#ffffff", amber, amber, 8.2, 7.0)

    arrow(52.0, 39.0, 53.9, 39.0)
    arrow(71.9, 39.0, 73.8, 39.0)

    # tool api & dual-track validator bottom center
    box(
        32.5,
        2.5,
        61.0,
        19.8,
        "Tool API (FastAPI + MCP) & Dual-Track Validator",
        "Tools: seed_summary, residual_errors, mine_patterns, corpus_prefix_scan\nTrack A: net positive seed fixes and corpus plausibility (or rare attestation)\nTrack B: >= 8 corpus hits at >= 45% attestation (prefixes rare or missing in seed)\n1-turn brief + constrained schema + 1-retry feedback -> 0 invalid calls",
        "#fffbeb",
        amber,
        amber,
        8.4,
        6.8,
    )

    # right outputs column
    box(
        100.0,
        29.5,
        26.5,
        23.5,
        "Persisted Artefacts",
        "resource.json (v38)\n319 lexicon entries\n31 active rules (6 rej.)\n\ntrace.jsonl (112 events)\nFull audit & evidence IDs",
        "#eef6f0",
        moss,
        moss,
    )

    box(
        100.0,
        2.5,
        26.5,
        19.8,
        "Offline Lemmatizer",
        "Deterministic Pipeline:\n1. Lexicon lookup\n2. Prefix rule (longest)\n3. Second lexicon pass\n4. Suffix rule -> lemma\n<0.1s inference, $0",
        "#f0fdfa",
        teal,
        teal,
    )

    # clean connecting arrows with clear gap margins
    arrow(26.5, 41.2, 31.9, 41.2)
    ax.text(29.2, 42.8, "feed", ha="center", va="bottom", fontsize=6.9, color=slate, fontweight="bold")

    arrow(51.5, 28.0, 51.5, 22.8)
    ax.text(50.3, 25.4, "tool call", ha="right", va="center", fontsize=6.9, color=slate, fontweight="bold")

    arrow(74.5, 22.8, 74.5, 28.0)
    ax.text(75.7, 25.4, "brief + feedback", ha="left", va="center", fontsize=6.9, color=slate, fontweight="bold")

    arrow(94.0, 41.2, 99.4, 41.2)
    ax.text(96.7, 42.8, "save", ha="center", va="bottom", fontsize=6.9, color=slate, fontweight="bold")

    arrow(113.2, 29.0, 113.2, 22.8)
    ax.text(114.5, 25.9, "compile", ha="left", va="center", fontsize=6.9, color=slate, fontweight="bold")

    _save_both(fig, "fig_architecture")


def make_iterations_figure() -> None:
    iters = [
        ("v1\n8 tools", 55.8, "0 rules", (0, 8)),
        ("v2\nliteral ex.", 58.6, "2 rules", (0, 8)),
        ("v3\nReAct", 67.3, "8 rules", (0, 8)),
        ("v4\nfiltered", 70.2, "12 rules", (0, 8)),
        ("v5\n1-turn", 71.7, "16 rules", (0, -17)),
        ("v6\nraw regex", 71.2, "14 rules", (0, -17)),
        ("3-Stage\nGraph", 78.5, "31 rules", (-4, 8)),
    ]
    labels = [x[0] for x in iters]
    vals = [x[1] for x in iters]
    notes = [x[2] for x in iters]
    offsets = [x[3] for x in iters]

    fig, ax = plt.subplots(figsize=(3.85, 2.7))
    x = list(range(len(iters)))
    ax.axhline(68.1, color=light_gray, linestyle="--", linewidth=1.0, label="Naive prefix miner (68.1%)")
    ax.axhline(75.3, color=amber, linestyle=":", linewidth=1.2, label="Conditioned corpus miner (75.3%)")

    ax.plot(x, vals, marker="o", color=moss, linewidth=2.0, markersize=6, zorder=4)
    ax.scatter([x[-1]], [vals[-1]], color=moss, s=70, zorder=5)

    for xi, yi, note, off in zip(x, vals, notes, offsets):
        ax.annotate(
            f"{yi:.1f}%\n({note})",
            (xi, yi),
            textcoords="offset points",
            xytext=off,
            ha="center",
            fontsize=6.4,
            color="#1e293b",
            fontweight="bold" if xi == len(x) - 1 else "normal",
        )

    ax.set_xticks(x)
    ax.set_xticklabels(labels, fontsize=6.9)
    ax.set_ylim(51.0, 85.5)
    ax.set_xlim(-0.5, len(iters) - 0.35)
    ax.set_ylabel("Dev Full Accuracy (%)", fontsize=8.0)
    ax.set_title("Iterative Loop Engineering on Dev (n = 2,640)", fontsize=8.6, fontweight="bold", color="#1e293b", pad=7)
    ax.tick_params(axis="y", labelsize=7.5)
    ax.legend(loc="lower right", fontsize=6.4, framealpha=0.94)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)

    _save_both(fig, "fig_iterations")


def make_test_comparison_figure() -> None:
    rep = root / "examples" / "final_test_v1" / "reports"

    full_specs = [
        ("Identity baseline", rep / "identity_test_full.json", light_gray),
        ("Seed lookup", rep / "seed_lookup_test_full.json", light_gray),
        ("Naive prefix miner", rep / "naive_prefix_miner_test_full.json", slate),
        ("Agent (no corpus)", rep / "agent_qwen3_8b_no_corpus_test_full.json", amber),
        ("Cond. prefix miner", rep / "conditioned_prefix_miner_test_full.json", slate),
        ("Cond. corpus miner", rep / "conditioned_corpus_miner_test_full.json", teal),
        ("Control (no LLM)", root / "examples" / "always_accept_control" / "agent_always_accept_test_full.json", "#5c7a67"),
        ("Agent qwen3:8b (full)", rep / "agent_qwen3_8b_full_test_full.json", moss),
    ]

    slice_specs = [
        ("Seed lookup", rep / "seed_lookup_test_common_slice.json", light_gray),
        ("Direct qwen3:8b (0-shot)", rep / "direct_qwen3_8b_zero_shot_test_common_slice.json", crimson),
        ("Naive prefix miner", rep / "naive_prefix_miner_test_common_slice.json", slate),
        ("Cond. prefix miner", rep / "conditioned_prefix_miner_test_common_slice.json", slate),
        ("Cond. corpus miner", rep / "conditioned_corpus_miner_test_common_slice.json", teal),
        ("Agent qwen3:8b (full)", rep / "agent_qwen3_8b_full_test_common_slice.json", moss),
        ("Direct gpt-5.4 (0-shot)", rep / "direct_gpt-5.4_zero_shot_test_common_slice.json", "#1d4ed8"),
    ]

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(7.4, 3.2))

    for ax, specs, title in [
        (ax1, full_specs, "(a) Frozen Held-Out Full Test (n = 2,603)"),
        (ax2, slice_specs, "(b) Common Held-Out Test Slice (n = 219)"),
    ]:
        names = [s[0] for s in specs]
        colors = [s[2] for s in specs]
        accs, err_lo, err_hi = [], [], []
        for _, fpath, _ in specs:
            d = _load_json(fpath)
            p = d["token_accuracy"] * 100.0
            ci = d["bootstrap_ci_95"]
            accs.append(p)
            err_lo.append(p - ci[0] * 100.0)
            err_hi.append(ci[1] * 100.0 - p)

        y = list(range(len(names)))
        ax.barh(y, accs, color=colors, xerr=[err_lo, err_hi], error_kw={"ecolor": "#334155", "elinewidth": 0.9}, capsize=2.2, height=0.62)
        for yi, val, hi in zip(y, accs, err_hi):
            ax.text(val + hi + 0.9, yi, f"{val:.1f}%", va="center", fontsize=6.9, fontweight="bold" if val >= 82.0 else "normal", color="#1e293b")
        ax.set_yticks(y)
        ax.set_yticklabels(names, fontsize=7.2)
        ax.set_xlim(40, 106)
        ax.set_xlabel("Token Accuracy (%) with 95% Bootstrap CI", fontsize=7.5)
        ax.set_title(title, fontsize=8.3, fontweight="bold", color="#1e293b", pad=6)
        ax.tick_params(axis="x", labelsize=7.2)
        ax.spines["top"].set_visible(False)
        ax.spines["right"].set_visible(False)

    ax2.annotate(
        "+23.7 pts\n(zero cost)",
        xy=(68.5, 1.0),
        xytext=(84.0, 0.35),
        fontsize=6.8,
        fontweight="bold",
        color=moss,
        bbox=dict(boxstyle="round,pad=0.25", facecolor="#eef6f0", edgecolor=moss, lw=0.8),
        arrowprops=dict(arrowstyle="<-", color=moss, lw=1.0, connectionstyle="arc3,rad=-0.25"),
    )

    fig.tight_layout(w_pad=2.4)
    _save_both(fig, "fig_test_comparison")


def make_categories_figure() -> None:
    rep = root / "examples" / "final_test_v1" / "reports"
    naive = _load_json(rep / "naive_prefix_miner_test_full.json")["by_category"]
    corp = _load_json(rep / "conditioned_corpus_miner_test_full.json")["by_category"]
    agent = _load_json(rep / "agent_qwen3_8b_full_test_full.json")["by_category"]

    cats = [
        ("identity", "Identity"),
        ("prefix_lenition", "Lenition"),
        ("prefix_eclipsis", "Eclipsis"),
        ("prefix_t_prothesis", "t-Prothesis"),
        ("prefix_h_prothesis", "h-Prothesis"),
        ("suffix_inflection", "Suffix Infl."),
        ("mutation_plus_inflection", "Mut.+Infl."),
        ("stem_or_irregular", "Stem/Irreg."),
    ]

    x = list(range(len(cats)))
    w = 0.26
    naive_v = [naive[k]["accuracy"] * 100.0 for k, _ in cats]
    corp_v = [corp[k]["accuracy"] * 100.0 for k, _ in cats]
    agent_v = [agent[k]["accuracy"] * 100.0 for k, _ in cats]
    xlabels = [f"{lbl}\n(n={agent[k]['total']})" for k, lbl in cats]

    fig, ax = plt.subplots(figsize=(7.2, 2.85))
    ax.bar([i - w for i in x], naive_v, width=w, color=light_gray, label="Naive prefix miner (69.5%)")
    b2 = ax.bar(x, corp_v, width=w, color=teal, label="Conditioned corpus miner (79.7%)")
    b3 = ax.bar([i + w for i in x], agent_v, width=w, color=moss, label="Agent qwen3:8b full (82.6%)")

    for bars, col in [(b2, "#0f5b55"), (b3, moss)]:
        for bar in bars:
            h = bar.get_height()
            if h >= 5.0:
                ax.text(bar.get_x() + bar.get_width() / 2, h + 1.4, f"{h:.0f}", ha="center", va="bottom", fontsize=6.2, color=col, fontweight="bold")

    ax.set_xticks(x)
    ax.set_xticklabels(xlabels, fontsize=7.0)
    ax.set_ylim(0, 114)
    ax.set_ylabel("Token Accuracy (%)", fontsize=7.8)
    ax.set_title("Held-Out Test Accuracy by Morphological Category (n = 2,603)", fontsize=8.5, fontweight="bold", color="#1e293b", pad=7)
    ax.tick_params(axis="y", labelsize=7.2)
    ax.legend(loc="upper right", fontsize=6.8, framealpha=0.94)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)

    fig.tight_layout()
    _save_both(fig, "fig_categories")


def main() -> None:
    make_architecture_figure()
    make_iterations_figure()
    make_test_comparison_figure()
    make_categories_figure()
    print("Generated all figures in", out_dir)


if __name__ == "__main__":
    main()
