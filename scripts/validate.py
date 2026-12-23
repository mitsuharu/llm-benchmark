import argparse
from datetime import datetime
import json
from pathlib import Path
import re
import subprocess


def validate_timestamp(value, field):
    assert isinstance(value, str) and re.fullmatch(
        r'\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:Z|[+-]\d{2}:\d{2})', value,
    ), f'{field} must include seconds and a time zone'
    datetime.fromisoformat(value.replace('Z', '+00:00'))


root = Path(__file__).resolve().parents[1]
parser = argparse.ArgumentParser()
parser.add_argument('--base-ref', help='Require assessments on result files added since this Git ref.')
args = parser.parse_args()
added = set()
if args.base_ref:
    diff = subprocess.check_output(
        ['git', 'diff', '--name-only', '--diff-filter=A', '-z', args.base_ref, '--', 'results'], cwd=root,
    )
    added = set(diff.decode('utf-8').split('\0'))
version = (root / "VERSION").read_text(encoding="utf-8").strip()
folder = root / "benchmarks" / ("v" + version)
manifest = json.loads((folder / "manifest.json").read_text(encoding="utf-8"))
assert manifest["version"] == version
cases = manifest["cases"]
maintenance = manifest.get("maintenance_cases", [])
if maintenance:
    assert sum(c["max_score"] for c in maintenance) == 100
    occupied = {c["id"] for c in cases + manifest.get("agent_cases", [])}
    for c in maintenance:
        assert c["id"] not in occupied and c["weight"] == 0
        occupied.add(c["id"])
        assert c["folder"] == "maintenance/" + c["id"]
        assert len(set(c["files"])) == len(c["files"]) >= 2
        for name in c["files"]:
            assert re.fullmatch(r"[a-z_]+[.]py", name) and not name.startswith("test_")
        for name in [*c["files"], "test_legacy.py", "task.md"]:
            assert (folder/c["folder"]/name).read_text(encoding="utf8").strip()
        assert (root/"tests/maintenance"/(c["id"]+".py")).is_file()
knowledge = manifest.get("knowledge_cases", [])
if knowledge:
    refs = root / "references/knowledge"
    facts = json.loads((refs / "facts.json").read_text("utf8"))
    sources = json.loads((refs / "sources.json").read_text("utf8"))
    assert [c["id"] for c in knowledge] == [f"knowledge-{i:02}" for i in range(1,31)]
    assert set(facts) == {c["id"] for c in knowledge}
    assert set(facts).isdisjoint(c["id"] for c in cases + maintenance +
                                 manifest.get("lean_cases", []) + manifest.get("agent_cases", []))
    assert sum(c["max_score"] for c in knowledge) == 100
    for i,c in enumerate(knowledge):
        assert c["weight"] == 0 and c["time_limit_seconds"] == 300
        assert c["prompt"] == "knowledge/" + c["id"] + ".md"
        assert (folder/c["prompt"]).read_text("utf8").strip()
        f = facts[c["id"]]
        assert f["kind"] == ("回答" if i < 20 else "誤前提" if i < 25 else "特定不能")
        assert f["evidence"] and (f["sources"] or i >= 25)
        assert len(f["aliases"]) == (2 if i < 20 else 0) and all(f["aliases"])
        for ref in f["sources"]:
            entry = sources[ref]
            assert entry["revision"].isdigit() and entry["permalink"].endswith("oldid="+entry["revision"])
lean = manifest.get("lean_cases", [])
if lean:
    assert [c["id"] for c in lean] == [f"lean-{n:02}" for n in range(1, 9)]
    assert sum(c["max_score"] for c in lean) == 100
    assert {c["id"] for c in lean}.isdisjoint(
        c["id"] for c in cases + maintenance + manifest.get("agent_cases", []))
    for c in lean:
        assert c["weight"] == 0 and c["time_limit_seconds"] == 300
        assert c["folder"] == "lean/" + c["id"]
        assert len(set(c["files"])) == len(c["files"]) == 2
        for name in c["files"] + ["Shared.lean", "task.md"]:
            assert re.fullmatch(r"[A-Z][a-z]+[.]lean|task[.]md", name)
            text = (folder/c["folder"]/name).read_text(encoding="utf8")
            assert text.strip()
            if name in c["files"]:
                assert text.startswith("import Shared") and text.count("  -- PROOF") == 1
agent_cases = manifest.get("agent_cases", [])
assert len({c["id"] for c in cases + agent_cases}) == len(cases + agent_cases)
for c in agent_cases:
    assert c["weight"] == 0 and c["max_score"] == 100
    assert (folder / c["prompt"]).read_text(encoding="utf-8").strip()
    assert re.fullmatch(r"[0-9a-f]{40}", c["reference_git_blob"])
    assert c["id"] in (root / "rubrics" / f"v{version}.md").read_text(encoding="utf-8")
assert len({c["id"] for c in cases}) == len(cases)
assert (root / "rubrics" / f"v{version}.md").is_file()
assert sum(c["weight"] for c in cases) == 100
skill = (root / "skills/llm-benchmark/SKILL.md").read_text(encoding="utf-8")
for c in cases:
    prompt = (folder / c["prompt"]).read_text(encoding="utf-8").strip()
    assert prompt and prompt in skill, c["id"]
    assert c["weight"] >= 0
    assert c["time_limit_seconds"] is None or c["time_limit_seconds"] > 0
for p in (root / "results").glob("v*/*/result.json"):
    data = json.loads(p.read_text(encoding="utf-8"))
    assessment = data.get('assessment')
    if 'measured_at' in data:
        validate_timestamp(data['measured_at'], f'{p}: measured_at')
    if 'verification_order' in data:
        assert type(data['verification_order']) is int and data['verification_order'] > 0, p
    if p.relative_to(root).as_posix() in added:
        assert (p.parent.parent / 'overview.json').is_file(), f'{p}: update the version overview'
        baseline = data.get('baseline_run_id')
        if baseline:
            assert baseline not in ('.', '..', p.parent.name) and re.fullmatch(r'[A-Za-z0-9._-]+', baseline), p
            source = p.parent.parent / baseline / 'result.json'
            assert source.is_file(), f'{p}: baseline_run_id must refer to a result in the same benchmark version'
            assert isinstance(data.get('retest_reason'), str) and data['retest_reason'].strip(), f'{p}: retest_reason is required'
            assert 'measured_at' in data or 'verification_order' in data, f'{p}: record when the retest was run'
        else:
            assert assessment is not None, f'{p}: a new baseline requires assessment'
    if assessment is not None:
        assert isinstance(assessment, dict), f'{p}: assessment must be an object'
        for key in ('summary', 'development', 'design', 'notes'):
            value = assessment.get(key)
            assert isinstance(value, str) and value.strip(), f'{p}: assessment.{key} is required'
        validate_timestamp(assessment.get('assessed_at'), f'{p}: assessment.assessed_at')
        if 'analysis' in assessment:
            assert isinstance(assessment['analysis'], str) and assessment['analysis'].strip(), f'{p}: assessment.analysis is empty'
        recommendations = assessment.get('recommendations', [])
        assert isinstance(recommendations, list), f'{p}: recommendations must be a list'
        for item in recommendations:
            for key in ('purpose', 'settings', 'evidence'):
                assert isinstance(item.get(key), str) and item[key].strip(), f'{p}: recommendations.{key} is required'
    assert data["benchmark_version"] == p.parent.parent.name[1:]
    m = json.loads((root / "benchmarks" / p.parent.parent.name / "manifest.json").read_text(encoding="utf-8"))
    ids = {c["id"] for c in m["cases"]}
    assert data["model"] and isinstance(data["cases"], list)
    assert len({row["case_id"] for row in data["cases"]}) == len(data["cases"])
    weights = {c["id"]: c["weight"] for c in m["cases"]}
    for row in data["cases"]:
        score = row.get("score")
        assert score is None or (type(score) in (int, float) and 0 <= score <= (weights[row["case_id"]] or 100))
        if score is not None:
            assert row.get("evaluation_type") in ("self", "independent")
        speed = row.get("generation_tokens_per_second")
        assert speed is None or (type(speed) in (int, float) and speed >= 0)
        assert row["case_id"] in ids
        for key in ("elapsed_seconds", "ttft_seconds", "input_tokens", "output_tokens"):
            v = row[key]
            assert v is None or (type(v) in (int, float) and v >= 0)
model_types = json.loads((root / "results/model-types.json").read_text(encoding="utf8"))
assert set(model_types.values()) <= {"オープンウェイト", "フロンティア"}, "Invalid model type"
run_types = {}
for result in (root / "results").glob("v*/*/result.json"):
    model = json.loads(result.read_text(encoding="utf8"))["model"]
    assert model in model_types, f"{result}: register {model} in results/model-types.json"
    run_types[result.parent] = model_types[model]

for p in (root / 'results').glob('v*/overview.json'):
    overview = json.loads(p.read_text(encoding='utf-8'))
    run_ids = {result.parent.name for result in p.parent.glob('*/result.json')}
    assert type(overview.get('reviewed_runs')) is int and overview['reviewed_runs'] == len(run_ids), (
        f'{p}: reviewed_runs must match all {len(run_ids)} published results'
    )
    validate_timestamp(overview.get('assessed_at'), f'{p}: assessed_at')
    assert isinstance(overview.get('notes'), str) and overview['notes'].strip(), p
    assert isinstance(overview.get('sections'), list) and overview['sections'], p
    for section in overview['sections']:
        assert isinstance(section.get('label'), str) and section['label'].strip(), p
        assert isinstance(section.get('items'), list) and section['items'], p
        for item in section['items']:
            for key in ('title', 'text'):
                assert isinstance(item.get(key), str) and item[key].strip(), f'{p}: missing {key}'
            sources = item.get('run_ids')
            assert isinstance(sources, list) and sources and all(ref in run_ids for ref in sources), (
                f'{p}: recommendation sources must be published results in this version'
            )
            assert run_types[p.parent / sources[0]] == "オープンウェイト", (
                f"{p}: first run must be an open-weight model: {item['title']}"
            )
print("Validation passed")
