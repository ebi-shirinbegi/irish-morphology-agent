"""Measure the frozen resource and deterministic prefix mining on development nouns."""
import argparse
from collections import Counter
import json
from pathlib import Path
from pilot import nouns, predict


def mine(seed):
    # For each labelled pair, remove its shared ending to obtain a prefix edit.
    votes = Counter()
    for r in seed:
        old, new = r["form"], r["lemma"]
        while old and new and old[-1] == new[-1]:
            old, new = old[:-1], new[:-1]
        if old and max(len(old),len(new)) <= 4:
            votes[old,new] += 1
    rules = []
    for rule, count in votes.most_common():
        if count < 2:
            break
        wins, losses = set(), []
        for r in seed:
            before = predict(r["form"], {}, rules)
            after = predict(r["form"], {}, rules + [rule])
            if after != before and after == r["lemma"]:
                wins.add(r["lemma"])
            if after != before and before == r["lemma"]:
                losses.append(r["id"])
        if len(wins) >= 2 and len(wins) > len(losses):
            rules.append(rule)
    return rules


def evaluate(run):
    seed = json.loads((run / "seed.json").read_text())
    resource = json.loads((run / "resource.json").read_text())
    dev = nouns("dev")
    controls = {"identity": ({}, []), "seed_lookup": (resource["lookup"], []),
                "mined": (resource["lookup"], mine(seed)),
                "agent_resource": (resource["lookup"], resource["rules"])}
    result = {"n": len(dev), "correct": {}, "mined_rules": controls["mined"][1]}
    for name, (lookup, rules) in controls.items():
        result["correct"][name] = sum(predict(r["form"],lookup,rules) == r["lemma"] for r in dev)
    (run / "development.json").write_text(json.dumps(result, indent=2))
    print(result)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run", type=Path)
    evaluate(parser.parse_args().run)
