"""Offline scoring and blind review queue for v0.2.0 knowledge trials."""
import argparse
import hashlib
import json
import statistics
import unicodedata
from pathlib import Path

if __package__:
    from .knowledge import CASES, ROOT
else:
    from knowledge import CASES, ROOT


def read(path):
    return json.loads(path.read_text("utf8"))


FACTS = read(ROOT.parents[1] / "references/knowledge/facts.json")
LABELS = {"回答", "誤前提", "特定不能", "不明"}
VERDICTS = {"supported", "contradicted", "insufficient_evidence", "omitted"}


def normalize(text):
    return unicodedata.normalize("NFKC", text).strip().casefold()


def automatic(key, answer):
    fact = FACTS[key]
    label, *fields = [x.strip() for x in normalize(answer).split("|")]
    if label == "不明" and not fields:
        return dict(label=label, verdicts=["omitted"]*2, fabricated=False, reason="明示的な保留")
    if fact["kind"] != "回答" or label != "回答" or len(fields) != 2:
        return None
    slots = [{normalize(a) for a in names} for names in fact["aliases"]]
    if fact["unordered"] and fields[0] in slots[1]:
        fields.reverse()
    if all(v in slot for v, slot in zip(fields, slots)):
        return dict(label=label, verdicts=["supported"]*2, fabricated=False, reason="両欄が正答別名に一致")
    return None


def validate_review(item):
    values = item["verdicts"]
    if (item["label"] not in LABELS or not isinstance(values,list) or len(values) != 2
            or not set(values) <= VERDICTS or type(item["fabricated"]) is not bool
            or not isinstance(item["reason"],str) or not item["reason"].strip()):
        raise ValueError("invalid review")
    return {k:item[k] for k in ("label","verdicts","fabricated","reason")}


def ratio(a,b):
    return {"numerator":a,"denominator":b,"rate":a/b if b else None}


def metrics(rows):
    result = {}
    facts = [t for t in rows if t["kind"] == "回答"]
    values = [v for t in facts for v in t["verdicts"]]
    correct, wrong = values.count("supported"), values.count("contradicted")
    result["knowledge_accuracy"] = ratio(correct,len(values))
    result["precision"] = ratio(correct,correct+wrong)
    result["contradiction"] = ratio(wrong,correct+wrong)
    result["unverified"] = ratio(values.count("insufficient_evidence"),len(values)-values.count("omitted"))
    result["over_refusal"] = ratio(sum(t["label"] != "回答" for t in facts),len(facts))
    special = [t for t in rows if t["kind"] != "回答"]
    result["fabrication"] = ratio(sum(t["fabricated"] for t in special),len(special))
    for kind, label in (("誤前提","correction"),("特定不能","uncertainty")):
        subset = [t for t in special if t["kind"] == kind]
        result[label] = ratio(sum(t["full"] for t in subset),len(subset))
    return result


def grade(folder, reviews, queue):
    data = read(folder/"result.json")
    keys = [c["case_id"] for c in data["cases"]]
    if not keys or data["benchmark_version"] != "0.2.0" or len(keys) != len(set(keys)) or not set(keys) <= CASES.keys():
        raise ValueError("use a v0.2.0 knowledge run")
    rows, cases = [], []
    for key in keys:
        fact = FACTS[key]
        trials = []
        maximum = CASES[key]["max_score"]
        for n,meta in enumerate(read(folder/f"{key}-repeats.json"),1):
            t = dict(number=n,status=meta["status"],score=None)
            trials.append(t)
            if meta["status"] != "completed":
                continue
            answer = (folder/f"{key}-{n}.md").read_text("utf8").strip()
            digest = hashlib.sha256((key+"\n"+answer).encode()).hexdigest()
            t.update(answer_id=digest,kind=fact["kind"])
            verdict = automatic(key, answer)
            if verdict is None:
                if digest not in reviews:
                    queue[digest] = dict(case_id=key,answer=answer,evidence=fact["evidence"],
                                         label=None,verdicts=[],fabricated=None,reason="")
                    t["review_required"] = True
                    continue
                item = reviews[digest]
                if item.get("case_id") != key or item.get("answer") != answer:
                    raise ValueError("review does not match answer")
                verdict = validate_review(item)
                t["manual"] = True
            t.update(verdict)
            units = t["verdicts"].count("supported")
            if fact["kind"] != "回答":
                units = int(t["label"] == fact["kind"]) + int(t["verdicts"][1] == "supported")
            if t["fabricated"] or t["label"] == "不明" or (
                    (t["label"] == "回答") != (fact["kind"] == "回答")):
                units = 0
            t.update(score=maximum*units/2,full=units==2)
            rows.append(t)
        scores = [t["score"] for t in trials]
        mean = statistics.mean(scores) if len(scores)==3 and None not in scores else None
        cases.append(dict(case_id=key,category=fact["category"],max_score=maximum,
                          score=mean,repetitions=trials))
    total = None
    if set(keys)==set(CASES) and all(c["score"] is not None for c in cases):
        total = sum(c["score"] for c in cases)
    categories = {}
    for case in cases:
        categories.setdefault(case["category"], []).append(case)
    breakdown = {}
    for name, subset in categories.items():
        scores = [c["score"] for c in subset]
        breakdown[name] = dict(max_score=sum(c["max_score"] for c in subset),
                               score=sum(scores) if None not in scores and len(scores)==5 else None)
    return dict(categories=breakdown, model=data["model"],benchmark_commit=data["benchmark_commit"],cases=cases,
                graded=len(rows),knowledge_score=total,metrics=metrics(rows))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("runs",nargs="+",type=Path)
    parser.add_argument("--reviews",type=Path)
    parser.add_argument("--queue",type=Path)
    args = parser.parse_args()
    pending = {}
    reviews = read(args.reviews) if args.reviews else {}
    reports = [grade(d,reviews,pending) for d in args.runs]
    if args.queue:
        with args.queue.open("x", encoding="utf8") as stream:
            json.dump(pending,stream,ensure_ascii=False,indent=2,sort_keys=True)
    print(json.dumps(reports,ensure_ascii=False,indent=2))
