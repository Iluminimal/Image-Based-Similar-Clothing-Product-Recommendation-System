"""Харьцуулалтын үр дүнг дипломын ажилд хуулж болох markdown ба LaTeX хүснэгт болгох.

Тайланд байгаа хэсэг бүрт (зургаар хайх, текстээр хайх, тодруулга, ангилал таних, зардал) нэг
хүснэгт гарна. `*` = reference загвараас зөрүүгийн 95%-ийн paired-bootstrap завсар 0-г агуулахгүй.
"""

from collections.abc import Callable, Sequence
from dataclasses import dataclass
from typing import Any

from angel.ml.benchmark.retrieval import LEVELS

Report = dict[str, Any]

NA = "n/a"  # текст хэсэггүй загвар (ResNet-50) тэр ажлыг хийж чадахгүй


@dataclass(frozen=True)
class Table:
    title: str
    headers: list[str]
    rows: list[list[str]]
    note: str = ""


def _metric(report: Report, model: str, level: str, name: str, k: int) -> float:
    return float(report["models"][model]["metrics"][level][str(k)][name])


def _baseline(report: Report, level: str, name: str, k: int) -> float:
    return float(report["random_baseline"][level][str(k)][name])


def _significant(row: dict[str, float] | None) -> bool:
    if not row or row["n"] == 0:
        return False
    return row["ci_low"] > 0 or row["ci_high"] < 0


def _stars(report: Report, model: str, level: str) -> str:
    """Зургаар хайх mAP@K-ийн зөрүү статистикийн хувьд бодитой бол тэмдэг."""
    return "*" if _significant(report.get("significance", {}).get(model, {}).get(level)) else ""


def _star(report: Report, task: str, model: str, key: str) -> str:
    row = report.get("tests", {}).get(task, {}).get(model, {}).get(key)
    return "*" if _significant(row) else ""


def _latency(report: Report, model: str, batch: str = "32") -> str:
    latency = report["models"][model].get("latency", {}).get(batch)
    return f"{latency['per_image_ms']:.1f}" if latency else "-"


def _number(value: float | None, digits: int = 3) -> str:
    return "-" if value is None else f"{value:.{digits}f}"


def _image_table(report: Report, k: int) -> Table:
    rows = []
    for model, info in report["models"].items():
        rows.append(
            [
                model,
                str(info["dimension"]),
                f"{info['vision_params_m']:.1f}",
                _latency(report, model),
                *[
                    f"{_metric(report, model, lv, 'mAP', k):.3f}{_stars(report, model, lv)}"
                    for lv in LEVELS
                ],
                f"{_metric(report, model, 'category', 'P', k):.3f}",
                f"{_metric(report, model, 'category', 'nDCG', k):.3f}",
            ]
        )
    rows.append(
        [
            "random ranking",
            "-",
            "-",
            "-",
            *[f"{_baseline(report, lv, 'mAP', k):.3f}" for lv in LEVELS],
            f"{_baseline(report, 'category', 'P', k):.3f}",
            f"{_baseline(report, 'category', 'nDCG', k):.3f}",
        ]
    )
    return Table(
        "Image search (catalogue queries)",
        ["Model", "Dim", "Vision params (M)", "ms/image (batch 32)"]
        + [f"mAP@{k} {lv}" for lv in LEVELS]
        + [f"P@{k} category", f"nDCG@{k} category"],
        rows,
        f"`*` = the 95% paired-bootstrap interval of the mAP@{k} difference to "
        f"`{report['config']['reference']}` excludes 0. {report['config']['queries']} queries over "
        f"{report['config']['catalogue_size']} products.",
    )


def _image_other_metrics(report: Report, k: int) -> Table | None:
    if "image" not in report.get("tests", {}):
        return None
    pairs = [(lv, m) for lv in ("category", "strict") for m in ("P", "nDCG", "hit_rate")]
    rows = [
        [model]
        + [
            f"{_metric(report, model, lv, m, k):.3f}{_star(report, 'image', model, f'{lv}/{m}')}"
            for lv, m in pairs
        ]
        for model in report["models"]
    ]
    return Table(
        f"Image search: other metrics at K = {k}",
        ["Model"] + [f"{m.replace('hit_rate', 'hit')}@{k} {lv}" for lv, m in pairs],
        rows,
        "`*` = the paired-bootstrap interval of that metric's difference excludes 0.",
    )


def _image_by_k(report: Report) -> Table | None:
    ks = report["config"].get("ks", [])
    if len(ks) < 2:
        return None
    rows = [
        [model]
        + [
            f"{_metric(report, model, lv, 'mAP', k):.3f}"
            for lv in ("category", "strict")
            for k in ks
        ]
        for model in report["models"]
    ]
    return Table(
        "Image search: mAP at each K",
        ["Model"] + [f"mAP@{k} {lv}" for lv in ("category", "strict") for k in ks],
        rows,
    )


def _image_by_master(report: Report, k: int) -> Table | None:
    first = next(iter(report["models"].values()))
    groups = first.get("by_master_category")
    if not groups:
        return None
    names = list(groups)
    rows = [
        [model] + [_number(info["by_master_category"][name]["mAP"]) for name in names]
        for model, info in report["models"].items()
    ]
    return Table(
        f"Image search by master category (mAP@{k} category)",
        ["Model"] + [f"{name} (n={groups[name]['queries']})" for name in names],
        rows,
    )


def _text_table(report: Report, k: int) -> Table | None:
    if not any("text" in info for info in report["models"].values()):
        return None
    rows = []
    for model, info in report["models"].items():
        if "text" not in info:
            rows.append([model] + [NA] * (2 * len(LEVELS)))
            continue
        cells = []
        for metric in ("mAP", "P"):
            for lv in LEVELS:
                star = _star(report, "text", model, f"{lv}/mAP") if metric == "mAP" else ""
                cells.append(f"{info['text'][lv][str(k)][metric]:.3f}{star}")
        rows.append([model, *cells])
    random = report.get("text_random")
    if random:
        rows.append(
            ["random ranking"]
            + [f"{random[lv][str(k)][metric]:.3f}" for metric in ("mAP", "P") for lv in LEVELS]
        )
    counts = report["config"].get("text_queries", {})
    return Table(
        "Text search (English label queries, no filters)",
        ["Model"] + [f"{metric}@{k} {lv}" for metric in ("mAP", "P") for lv in LEVELS],
        rows,
        "Queries: " + ", ".join(f"{lv} {counts.get(lv, '?')}" for lv in LEVELS) + ".",
    )


def _refine_tables(report: Report, k: int) -> list[Table]:
    if not any("refine" in info for info in report["models"].values()):
        return []
    weights = report["config"]["refine"]["weights"]
    app = f"{report['config']['refine']['app_weight']:g}"
    sweep, at_app = [], []
    for model, info in report["models"].items():
        if "refine" not in info:
            sweep.append([model] + [NA] * len(weights))
            at_app.append([model] + [NA] * 4)
            continue
        refine = info["refine"]
        sweep.append(
            [model]
            + [
                f"{refine[f'{w:g}']['both']['P']:.3f}"
                + (_star(report, "refine", model, "both/P") if f"{w:g}" == app else "")
                for w in weights
            ]
        )
        row = refine[app]
        at_app.append(
            [
                model,
                f"{row['both']['P']:.3f}{_star(report, 'refine', model, 'both/P')}",
                f"{row['both']['hit_rate']:.3f}",
                f"{row['type']['P']:.3f}",
                f"{row['colour']['P']:.3f}",
            ]
        )
    queries = report["config"]["refine"]["queries"]
    return [
        Table(
            f"Refine with a colour word: P@{k} of the same type in the requested colour",
            ["Model"] + [f"w = {w:g}" for w in weights],
            sweep,
            f"w = text weight in `combine_vectors` (0 = photo only, app uses {app}). "
            f"{queries} queries.",
        ),
        Table(
            f"Refine at the app weight {app}",
            [
                "Model",
                f"P@{k} type+colour",
                f"hit@{k} type+colour",
                f"P@{k} same type",
                f"P@{k} requested colour",
            ],
            at_app,
        ),
    ]


def _zero_shot_table(report: Report) -> Table | None:
    if not any("zero_shot" in info for info in report["models"].values()):
        return None
    rows = []
    for model, info in report["models"].items():
        result = info.get("zero_shot")
        if not result:
            rows.append([model, NA, NA, NA])
            continue
        rows.append(
            [
                model,
                f"{result['top1']:.3f}{_star(report, 'zero_shot', model, 'top1')}",
                f"{result['top3']:.3f}",
                f"{result['macro_top1']:.3f}",
            ]
        )
    config = report["config"].get("zero_shot", {})
    return Table(
        "Zero-shot category (article type) from the photo",
        ["Model", "top-1", "top-3", "macro top-1"],
        rows,
        f'{config.get("labels", "?")} labels, prompt "{config.get("prompt", "")}".',
    )


def _cost_table(report: Report) -> Table | None:
    if not any("cost" in info for info in report["models"].values()):
        return None
    rows = []
    for model, info in report["models"].items():
        cost = info.get("cost")
        if not cost:
            continue
        text = cost.get("text_latency", {})
        device = report["config"]["device"]
        rows.append(
            [
                model,
                str(info["dimension"]),
                f"{info['vision_params_m']:.1f}",
                f"{cost['text_params_m']:.1f}" if cost.get("text_params_m") else NA,
                f"{cost['load_s']:.1f}",
                _latency(report, model, "1"),
                _latency(report, model, "32"),
                f"{cost['cpu_latency']['1']['per_image_ms']:.1f}" if "cpu_latency" in cost else "-",
                f"{text[device]['p50_ms']:.1f}" if device in text else NA,
                f"{text['cpu']['p50_ms']:.1f}" if "cpu" in text else NA,
                f"{info['catalogue_embeddings_mb']:.0f}",
                "yes" if cost["hnsw_vector_index"] else "halfvec",
            ]
        )
    device = report["config"]["device"]
    return Table(
        "Cost",
        [
            "Model",
            "Dim",
            "Vision (M)",
            "Text (M)",
            "Load (s)",
            f"Image {device} b1 (ms)",
            f"Image {device} b32 (ms/img)",
            "Image CPU b1 (ms)",
            f"Text {device} (ms)",
            "Text CPU (ms)",
            "Embeddings (MB)",
            "pgvector HNSW",
        ],
        rows,
        "Embeddings = catalogue vectors in float32. pgvector HNSW indexes `vector` up to 2000 "
        "dimensions; larger ones need `halfvec`.",
    )


def tables(report: Report, k: int = 10) -> list[Table]:
    """Тайланд байгаа хэсгүүдийн хүснэгт, дипломд оруулах дарааллаар."""
    image: list[Table | None] = []
    if "random_baseline" in report:  # зургаар хайхыг хэмжсэн
        image = [
            _image_table(report, k),
            _image_other_metrics(report, k),
            _image_by_k(report),
            _image_by_master(report, k),
        ]
    found: list[Table | None] = [
        *image,
        _text_table(report, k),
        *_refine_tables(report, k),
        _zero_shot_table(report),
        _cost_table(report),
    ]
    return [table for table in found if table is not None]


def markdown_table(table: Table) -> str:
    lines = [
        "| " + " | ".join(table.headers) + " |",
        "|" + "---|" * len(table.headers),
        *("| " + " | ".join(row) + " |" for row in table.rows),
    ]
    if table.note:
        lines += ["", table.note]
    return "\n".join(lines) + "\n"


def latex_table(table: Table) -> str:
    def cell(text: str) -> str:
        return text.replace("_", r"\_").replace("*", "$^{*}$").replace("n/a", "--")

    return "\n".join(
        [
            f"% {table.title}",
            rf"\begin{{tabular}}{{l{'r' * (len(table.headers) - 1)}}}",
            r"\toprule",
            " & ".join(cell(h) for h in table.headers) + r" \\",
            r"\midrule",
            *(" & ".join(cell(c) for c in row) + r" \\" for row in table.rows),
            r"\bottomrule",
            r"\end{tabular}",
            "",
        ]
    )


def _render(
    items: Sequence[Table], one: Callable[[Table], str], heading: Callable[[Table], str]
) -> str:
    if len(items) == 1:
        return one(items[0])
    return "\n".join(heading(table) + one(table) for table in items)


def render_markdown(report: Report, k: int = 10) -> str:
    return _render(tables(report, k), markdown_table, lambda t: f"### {t.title}\n\n")


def render_latex(report: Report, k: int = 10) -> str:
    return _render(tables(report, k), latex_table, lambda t: "")
