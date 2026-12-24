import hashlib
import json
import re
import shutil
from collections import Counter
from datetime import date
from html import escape
from pathlib import Path


def build_creative_preview(answer, path):
    fenced = re.search(
        r"^[ \t]*```(?:html)?[ \t]*\r?\n(.*?)^[ \t]*```[ \t]*\r?$",
        answer,
        re.I | re.M | re.S,
    )
    document = (fenced.group(1) if fenced else answer).strip()
    if not re.fullmatch(r"(?:<!doctype html>\s*)?<html\b.*</html>", document, re.I | re.S):
        return False

    policy = (
        "default-src 'none'; "
        "script-src 'unsafe-inline' https://cdn.jsdelivr.net https://unpkg.com; "
        "style-src 'unsafe-inline' https://fonts.googleapis.com; "
        "font-src https://fonts.gstatic.com; img-src data: blob:; base-uri 'none'; form-action 'none'"
    )
    # Place the policy before any model-provided markup. The iframe has an opaque origin.
    document = re.sub(r"^<!doctype html>\s*", "", document, flags=re.I)
    source = f'<!doctype html><meta http-equiv="Content-Security-Policy" content="{policy}">{document}'
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        '<!doctype html><html lang="ja"><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width, initial-scale=1">'
        '<meta name="referrer" content="no-referrer">'
        '<title>creative-01 | LLM Benchmark</title>'
        '<style>body{margin:0}iframe{display:block;border:0;width:100%;height:100dvh}</style>'
        f'<iframe title="creative-01 の生成結果" sandbox="allow-scripts" srcdoc="{escape(source, quote=True)}"></iframe>',
        encoding="utf-8",
    )
    return True


def measurement_date(run_id):
    prefix = re.match(r"^([0-9]{4}-[0-9]{2}-[0-9]{2})(?:-|$)", run_id)
    if prefix:
        try:
            return date.fromisoformat(prefix[1]).isoformat()
        except ValueError:
            return None
    return None


root = Path(__file__).resolve().parents[1]
out = root / "dist"
out.mkdir(exist_ok=True)
model_types = json.loads((root / "results/model-types.json").read_text(encoding="utf8"))
badge_css = (root / "site/model-type.css").read_text(encoding="utf8")

for name in ("garden.html", "garden.js", "index.html", "app.js", "run.html", "run.js", "assessment.js", "model.js",
             "compare-runs.html", "compare-runs.js", "comparison.js"):
    src = root / "site" / name
    if name in ("garden.html", "index.html", "compare-runs.html"):
        (out / name).write_text(src.read_text(encoding="utf8").replace("/*MODEL_TYPE*/", badge_css), encoding="utf8")
    else:
        shutil.copyfile(src, out / name)
comparison = root / "results/v0.2.0/creative-02"
comparison_file = comparison / "comparison.json"
record = json.loads(comparison_file.read_text(encoding="utf8")) if comparison_file.is_file() else None
if record:
    template = (root / "site/compare.html").read_text(encoding="utf8")
    template = template.replace("/*MODEL_TYPE*/", badge_css)
    for result in record["results"]:
        result["model_type"] = model_types[result["model"]]
    payload = json.dumps(record, ensure_ascii=False).replace("<", r"\u003c")
    (out / "compare.html").write_text(template.replace("/*DATA*/ null", payload), encoding="utf8")
    for result in record["results"]:
        filename = result["file"]
        if not re.fullmatch(r"[A-Za-z0-9_-]+[.]glb", filename):
            raise ValueError(f"Invalid model filename: {filename}")
        shutil.copyfile(comparison / filename, out / filename)

versions = sorted(p.name[1:] for p in (root / "benchmarks").glob("v*/manifest.json") for p in [p.parent])
default_version = (root / "VERSION").read_text(encoding="utf8").strip()
if default_version not in versions:
    raise ValueError("VERSION must reference an existing manifest")
versions.remove(default_version)
versions.insert(0, default_version)


def separate_results(path, benchmark, manifest, model):
    """Use explicit links: the same model can have multiple token limits and dates."""
    link_file = path.parents[1] / "site-links.json"
    links = json.loads(link_file.read_text(encoding="utf8")) if link_file.exists() else {}
    linked = links.get(path.parent.name, {})
    sections = []
    for key, title in (("knowledge", "知識・ハルシネーション"), ("lean", "Lean"),
                       ("maintenance", "保守開発"), ("agent", "3Dモデリング")):
        questions = {c["id"]: c for c in manifest.get(key + "_cases", [])}
        if not questions:
            continue
        summary = dict(id=key, title=title, count=len(questions))
        rows = []
        metrics = {}
        if key in linked and key != "agent":
            source = path.parents[1] / key / linked[key] / "result.json"
            data = json.loads(source.read_text(encoding="utf8"))
            if data["model"] != model or data["benchmark_version"] != manifest["version"]:
                raise ValueError(f"Incorrect site link: {source}")
            summary["date"] = measurement_date(source.parent.name)
            metrics = data.get("metrics", {})
            answers = {}
            answers_file = source.with_name("answers.json")
            if answers_file.is_file():
                answers = json.loads(answers_file.read_text(encoding="utf8"))
            for row in data["cases"]:
                case = questions[row["case_id"]]
                prompt = case["prompt"] if "prompt" in case else case["folder"] + "/task.md"
                rows.append({**row, "answers": answers.get(row["case_id"], {}),
                             "category": row.get("category") or case.get("category"),
                             "max_score": row.get("max_score") or case["max_score"],
                             "prompt": (benchmark / prompt).read_text(encoding="utf8")})
            graded = [r for r in rows if r.get("score") is not None]
            summary.update(tested=len(rows), graded=len(graded),
                           score=sum(r["score"] for r in graded),
                           maximum=sum(r["max_score"] for r in graded))
        elif key == "maintenance" and "maintenance_pilot" in linked:
            if linked["maintenance_pilot"] != model:
                raise ValueError(f"Incorrect maintenance pilot link: {path}")
            pilot = path.parents[1] / "maintenance/pilot"
            prompts = json.loads((pilot / "prompts.json").read_text(encoding="utf8"))
            answers = json.loads((pilot / model / "answers.json").read_text(encoding="utf8"))
            summary["pilot"] = True
            for case_id, trials in answers.items():
                rows.append(dict(case_id=case_id, category=questions[case_id]["category"],
                                 prompt=prompts[case_id], answers=trials))
        elif key == "agent":
            if benchmark.name == "v0.2.0" and record:
                summary["comparison"] = True
                for result in record["results"]:
                    if result["related_run"] == path.parent.name and result["model"] == model:
                        summary.update(date=result["date"], tested=1, graded=0)
                        if result.get("score") is not None:
                            summary.update(graded=1, score=result["score"], maximum=100)
            for case in questions.values():
                rows.append(dict(case_id=case["id"], category=case["category"],
                                 prompt=(benchmark / case["prompt"]).read_text(encoding="utf8")))
        sections.append(dict(summary=summary, cases=rows, metrics=metrics))
    return sections


runs = []
gardens = []


def add_garden(run_dir, path, condition, number):
    digest = hashlib.sha256(path.read_text(encoding="utf8").encode()).hexdigest()
    cover = root / "site/gardens" / f"{digest}.jpg"
    image = None
    if cover.is_file():
        image = f"gardens/{cover.name}"
        (out / "gardens").mkdir(exist_ok=True)
        shutil.copyfile(cover, out / image)
    gardens.append(dict(id=run_dir.name, version=run_dir.parent.name[1:], condition=condition, image=image,
                        number=number, path=path.relative_to(out).as_posix(), digest=digest))


for p in sorted((root / "results").glob("v*/*/result.json")):
    d = json.loads(p.read_text(encoding="utf-8"))
    benchmark = root / "benchmarks" / ("v" + d["benchmark_version"])
    manifest = json.loads((benchmark / "manifest.json").read_text(encoding="utf-8"))
    weights = {c["id"]: c["weight"] for c in manifest["cases"]}
    # Only independently evaluated scores enter the quality summary.
    scored = [c for c in d["cases"] if c.get("evaluation_type") == "independent" and c.get("score") is not None and weights[c["case_id"]] > 0]
    creative = [c["score"] for c in d["cases"] if c["case_id"] == "creative-01" and c.get("evaluation_type") == "independent" and c.get("score") is not None]
    speeds = [c["generation_tokens_per_second"] for c in d["cases"] if isinstance(c.get("generation_tokens_per_second"), (float, int))]
    detected = (d.get("environment") or {}).get("detected_nvidia_gpus") or []
    counts = Counter(gpu["name"] for gpu in detected if gpu.get("name"))
    detected_gpus = ", ".join(f"{name} ×{count}" if count > 1 else name for name, count in counts.items())
    gpu_label = d.get("gpu") or (f"{detected_gpus}（検出）" if detected_gpus else None)
    run_dir = out / "runs" / p.parent.parent.name / p.parent.name
    run_dir.mkdir(parents=True, exist_ok=True)
    start = len(gardens)
    experiments = p.parent / "experiments.json"
    if experiments.exists():
        for index, trial in enumerate(json.loads(experiments.read_text(encoding="utf8"))):
            if trial.get("case_id") != "creative-01":
                continue
            for rep in trial["repetitions"]:
                number = int(rep["number"])
                path = run_dir / "creative-01" / f"extra-{index}-{number}.html"
                if build_creative_preview(rep.get("answer") or "", path):
                    add_garden(run_dir, path, trial["condition"], number)
    detail_path = (run_dir / "detail.json").relative_to(out).as_posix()
    answers_path = p.with_name("answers.json")
    answers = json.loads(answers_path.read_text(encoding="utf-8")) if answers_path.is_file() else {}
    questions = {case["id"]: case for case in manifest["cases"]}
    details = []
    for row in d["cases"]:
        case = questions[row["case_id"]]
        case_answers = answers.get(case["id"], {})
        previews = {}
        if case["id"] == "creative-01":
            for number, answer in case_answers.items():
                if re.fullmatch(r"[1-9][0-9]*", number):
                    path = run_dir / "creative-01" / f"{number}.html"
                    if build_creative_preview(answer, path):
                        add_garden(run_dir, path, None, number)
                        previews[number] = path.relative_to(out).as_posix()
        details.append({
            **row,
            "category": case["category"],
            "max_score": case["weight"] or 100,
            "prompt": (benchmark / case["prompt"]).read_text(encoding="utf-8"),
            "answers": case_answers,
            **({"previews": previews} if previews else {}),
        })
    # Preserve the manifest's first appearance of each problem family.
    families = list(dict.fromkeys(q.split("-")[0] for q in questions))
    details.sort(key=lambda row: (families.index(row["case_id"].split("-")[0]), row["case_id"]))
    sections = separate_results(p, benchmark, manifest, d["model"])
    detail = {
        "sections": sections,
        "model": d["model"], "runtime": d.get("runtime"), "runtime_version": d.get("runtime_version"),
        "quantization": d.get("quantization"), "gpu": d.get("gpu"), "backend": d.get("backend"),
        "environment": d.get("environment"), "environment_scope": d.get("environment_scope"),
        "settings": d.get("settings"), "evaluation_notes": (d.get("evaluation") or {}).get("notes"),
        "cases": details,
    }
    (out / detail_path).write_text(json.dumps(detail, ensure_ascii=False), encoding="utf-8")
    settings = d.get("settings") or {}
    settings = {"repetition_penalty": (settings.get("request_overrides") or {}).get("repetition_penalty"), **settings}
    runs.append(dict(has_garden=len(gardens) > start, version=d["benchmark_version"], id=p.parent.name, measured_date=measurement_date(p.parent.name), model=d["model"], quantization=d.get("quantization"), gpu=gpu_label, runtime=d.get("runtime"), scored=len(scored), total=sum(w>0 for w in weights.values()), score=sum(c["score"] for c in scored) if scored else None, creative=creative[0] if creative else None, speed=sum(speeds)/len(speeds) if speeds else None, detail=detail_path,
        conditions={key: settings.get(key) for key in (
            "reasoning_budget", "reasoning_budget_mode", "max_tokens", "timeout_seconds",
            "creative_timeout_seconds", "temperature", "context_length", "speculative_decoding",
            "enable_thinking_requested", "reasoning_effort", "repetition_penalty", "top_p",
        )},
        sections=[section["summary"] for section in sections],
        case_ids=[row["case_id"] for row in details], case_count=len(questions),
        baseline_run_id=d.get("baseline_run_id"),
        measured_at=d.get("measured_at"),
        verification_order=d.get("verification_order"),
        retest_reason=d.get("retest_reason"),
        status_counts=Counter(rep["status"] for row in details for rep in row.get("repetitions") or [] if rep.get("status")),
        assessment=d.get("assessment"),
        model_name=d.get("model_name"),
        model_type=model_types[d["model"]],
        runtime_version=d.get("runtime_version"),
        scored_points=sum(weights[row["case_id"]] for row in scored),
        case_outcomes={
            row["case_id"]: {
                "repeat": row.get("repeat"),
                "empty": sum(
                    item.get("status") in ("truncated", "timeout")
                    and "ttft_seconds" in item and item["ttft_seconds"] is None
                    for item in row["repetitions"]
                ),
                "answered": sum(bool(answer.strip()) for answer in row["answers"].values()),
                "completed": sum(item.get("status") == "completed" for item in row.get("repetitions") or []),
            }
            for row in details if row.get("repetitions") and answers_path.is_file()
        },
    ))
overviews = {}
for version in versions:
    path = root / "results" / f"v{version}" / "overview.json"
    if path.is_file():
        overviews[version] = json.loads(path.read_text(encoding="utf-8"))
(out / "data.json").write_text(json.dumps(dict(default_version=default_version, versions=versions, runs=runs, overviews=overviews), ensure_ascii=False), encoding="utf-8")

(out / "gardens.json").write_text(json.dumps(gardens), encoding="utf8")
