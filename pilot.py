"""Small Irish noun lemmatization experiment. Run from the repository root."""
import argparse
from collections import Counter, defaultdict
import json
from pathlib import Path
import random
import time
from urllib.request import Request, urlopen

MODEL = "qwen2.5:7b"
URL = "http://127.0.0.1:11434/api"
ROOT = Path(__file__).resolve().parent


def nouns(split):
    rows = []
    for line in (ROOT / "data" / f"ga_idt-ud-{split}.conllu").read_text().splitlines():
        if line.startswith("# sent_id = "):
            sentence = line[12:]
        elif line.startswith("# text = "):
            context = line[9:]
        elif line and not line.startswith("#"):
            fields = line.split("\t")
            if fields[0].isdigit() and fields[3] == "NOUN" and fields[2] != "_":
                rows.append(dict(id=f"{sentence}/{fields[0]}", form=fields[1].lower(),
                                 lemma=fields[2].lower(), context=context))
    return rows


def completion(prompt, trace):
    body = dict(model=MODEL, prompt=prompt, stream=False, format="json",
                options=dict(temperature=0, seed=7, num_predict=150, num_ctx=4096))
    start = time.monotonic()
    with urlopen(Request(URL + "/generate", data=json.dumps(body).encode(),
                         headers={"Content-Type": "application/json"}), timeout=180) as response:
        result = json.load(response)
    trace.append(dict(prompt=prompt, response=result["response"], seconds=time.monotonic()-start,
                      input_tokens=result.get("prompt_eval_count"), output_tokens=result.get("eval_count")))
    try:
        value = json.loads(result["response"])
        return value if isinstance(value, dict) else {}
    except ValueError:
        return {}


def apply_rule(form, rule):
    old, new = rule
    return new + form[len(old):] if form.startswith(old) else form


def predict(form, lookup, rules):
    if form in lookup:
        return lookup[form]
    for rule in rules:
        prediction = apply_rule(form, rule)
        if prediction != form:
            return prediction
    return form


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--examples", type=int, default=30)
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=False)
    def save(name, value):
        (args.out / name).write_text(json.dumps(value, ensure_ascii=False, indent=2))
    seed = random.Random(7).sample(nouns("train"), 160)
    counts = defaultdict(Counter)
    for row in seed:
        counts[row["form"]][row["lemma"]] += 1
    lookup = {form: count.most_common(1)[0][0] for form, count in counts.items()}
    save("seed.json", seed)
    with urlopen(URL + "/tags") as response:
        installed = json.load(response)["models"]
    save("model.json", next(m for m in installed if m["name"] == MODEL))
    errors = [(r["form"], r["lemma"]) for r in seed if r["form"] != r["lemma"]]
    trace, rules = [], []
    feedback = []
    for step in range(6):
        prompt = ('Discover productive initial mutations from these Irish noun (form,lemma) examples. '
                  'Choose ONE new initial prefix replacement, as {"old":"prefix","new":"replacement"}, '
                  'or {"inspect":"prefix"} to examine seed examples, or {"stop":true}. Aim for multiple corrected lemmas and few regressions. '
                  'Previously tested proposals and their results: ' + json.dumps(feedback) +
                  '\nExamples: ' + json.dumps(errors, ensure_ascii=False))
        action = completion(prompt, trace)
        if action.get("stop") is True:
            break
        prefix = action.get("inspect")
        if isinstance(prefix, str) and prefix:
            matches = [(r["form"], r["lemma"]) for r in seed if r["form"].startswith(prefix)]
            feedback.append(dict(action=action, examples=matches[:8]))
            continue
        rule = action.get("old"), action.get("new")
        valid = all(isinstance(s, str) and len(s) <= 4 for s in rule) and bool(rule[0])
        if any(previous["action"] == action for previous in feedback):
            feedback.append(dict(action=action, status="repeated proposal, stopped"))
            break
        wins, losses = [], []
        if valid and rule not in rules:
            for r in seed:
                before = predict(r["form"], {}, rules)
                after = predict(r["form"], {}, rules + [rule])
                if before != after:
                    if after == r["lemma"]:
                        wins.append(r)
                    elif before == r["lemma"]:
                        losses.append(r)
            if len({r["lemma"] for r in wins}) >= 2 and len(wins) > len(losses):
                rules.append(rule)
        feedback.append(dict(action=action, corrected=len(wins), broken=len(losses),
                             accepted=rule in rules, evidence=[r["id"] for r in wins], counterexamples=[r["id"] for r in losses]))
        save("resource.json", dict(lookup=lookup, rules=rules, decisions=feedback))
        save("trace.json", trace)
    save("resource.json", dict(lookup=lookup, rules=rules, decisions=feedback))
    save("trace.json", trace)
    predictions = []
    # Only the evaluator reads development labels after freezing the resource.
    for r in random.Random(11).sample(nouns("dev"), args.examples):
        prompt = ('Return {"lemma":"..."} for this Irish noun in context. Give the dictionary form.\n'
                  + json.dumps({k:r[k] for k in ("form","context")}, ensure_ascii=False))
        direct = completion(prompt, trace).get("lemma")
        predictions.append(dict(**r, identity=r["form"], seed_lookup=predict(r["form"], lookup, []),
                                resource=predict(r["form"], lookup, rules),
                                direct=direct.lower().strip() if isinstance(direct,str) else None))
        save("predictions.json", predictions)
        save("trace.json", trace)
    scores = {k:sum(r[k] == r["lemma"] for r in predictions) for k in ("identity","seed_lookup","resource","direct")}
    summary = dict(n=len(predictions), correct=scores, rules=rules, model=MODEL)
    save("summary.json", summary)
    print(json.dumps(summary, ensure_ascii=False))


if __name__ == "__main__":
    main()
