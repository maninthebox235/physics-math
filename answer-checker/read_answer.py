"""Reads an AI's expense decision in plain words, then checks it against the policy.

An AI (Claude, through Claude Code) lists the facts stated in the text, and
answer_checker.py applies the rules. Each fact must come with a quote. A quote
that isn't in the text is thrown out, so an invented fact becomes a missing one.

Setup:               pip install z3-solver, and Claude Code installed and signed in
Check one answer:    python read_answer.py 'Approved. The $800 printer has a receipt.'
Measure the reader:  python read_answer.py --measure [--set messy_first] [--save facts.json]
Score saved facts:   python read_answer.py --score facts.json [--set messy_first]
"""
import argparse
import json
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from answer_checker import CATEGORIES, FIELDS, WHOLE, YES_NO, check

HERE = Path(__file__).parent


def load(name):
    return json.loads((HERE / name).read_text(encoding="utf-8"))


def value_schema(name):
    if name == "decision":
        return {"type": "string", "enum": ["approve", "deny"]}
    if name == "category":
        return {"type": "string", "enum": CATEGORIES}
    return {"type": "boolean" if name in YES_NO else "integer" if name in WHOLE else "number"}


NAMES = ["decision", "category", *FIELDS]
CLAIM_SCHEMA = {"type": "object", "additionalProperties": False, "properties": {
    n: {"type": "object", "additionalProperties": False, "required": ["value", "quote"],
        "properties": {"value": value_schema(n), "quote": {"type": "string"}}} for n in NAMES}}
SCHEMA = {"type": "object", "additionalProperties": False, "required": ["claims"],
          "properties": {"claims": {"type": "array", "minItems": 1, "items": CLAIM_SCHEMA}}}


def ask_claude(text, model):
    """Return a list with {fact: {"value", "quote"}} for each expense. The AI gets no tools and sees only this text."""
    command = ["claude", "-p", "--model", model, "--tools", "", "--strict-mcp-config", "--setting-sources", "",
               "--no-session-persistence", "--system-prompt", (HERE / "reading_prompt.md").read_text(encoding="utf-8"),
               "--output-format", "json", "--json-schema", json.dumps(SCHEMA)]
    with tempfile.TemporaryDirectory() as empty:  # so no project files are picked up
        done = subprocess.run(command, input=text, capture_output=True, text=True, encoding="utf-8", cwd=empty, timeout=180)
    try:
        reply = json.loads(done.stdout)
    except ValueError:
        raise RuntimeError(f"Claude Code failed: {(done.stderr or done.stdout).strip()[:300]}") from None
    if reply.get("is_error") or "structured_output" not in reply:
        raise RuntimeError(f"Claude Code gave no facts: {reply.get('result')}")
    return reply["structured_output"]["claims"]


def tidy(s):
    return " ".join(s.replace("\u2019", "'").split()).lower()


def keep_quoted(facts, text):
    """Split facts into a claim (quote found in the text) and the names thrown out."""
    claim, dropped = {}, []
    for name, fact in facts.items():
        if tidy(fact["quote"]) and tidy(fact["quote"]) in tidy(text):
            claim[name] = fact["value"]
        else:
            dropped.append(name)
    return claim, dropped


def judge(claim):
    """Return (verdict, broken rule numbers, missing facts); an unusable claim is a verdict too."""
    if "decision" not in claim:
        return "NO DECISION", [], ["decision"]
    try:
        verdict, broken, _, missing = check(claim)
    except ValueError as e:
        return f"UNREADABLE ({e})", [], []
    return verdict, [b.split()[0] for b in broken], missing


def same_value(a, b):
    if isinstance(a, bool) or isinstance(b, bool) or not isinstance(a, (int, float)) or not isinstance(b, (int, float)):
        return a == b
    return abs(a - b) < 0.02  # 5 h 50 min can be written 5.83 or 5.8333


def score(read, test_set):
    """Compare facts and verdicts with the answer key and print what went wrong."""
    texts = {a["id"]: a["ai_answer"] for a in load(f"{test_set}_answers.json")}
    key = load(f"{test_set}_key.json")
    stated = right = invented = wrong = missed = false_ok = dropped_total = expenses = verdicts = 0
    for k in key:
        text, wanted = texts[k["id"]], k.get("claims", [k])
        got_claims = read[str(k["id"])]
        got_claims = got_claims if isinstance(got_claims, list) else [got_claims]
        notes = []
        if len(got_claims) != len(wanted):
            notes.append(f"{len(wanted)} expenses in the text, {len(got_claims)} read")
        false_ok += sum(judge(keep_quoted(c, text)[0])[0] == "OK" for c in got_claims[len(wanted):])
        for i, want_claim in enumerate(wanted):
            expenses += 1
            claim, dropped = keep_quoted(got_claims[i], text) if i < len(got_claims) else ({}, [])
            dropped_total += len(dropped)
            notes += [f"{n}: thrown out, quote not in the text" for n in dropped]
            for n in NAMES:
                want, got = want_claim["claim"].get(n), claim.get(n)
                stated += want is not None
                if want is None and got is None:
                    continue
                if want is None:
                    invented += 1
                    notes.append(f"{n}: not clearly stated, read as {got}")
                elif got is None:
                    missed += 1
                    notes.append(f"{n}: missed {want}")
                elif same_value(want, got):
                    right += 1
                else:
                    wrong += 1
                    notes.append(f"{n}: {want} read as {got}")
            verdict, broken, _ = judge(claim)
            if verdict == want_claim["expected"] and broken == want_claim["expected_rules"]:
                verdicts += 1
            else:
                notes.append(f"VERDICT {verdict} {broken or ''}, expected {want_claim['expected']} {want_claim['expected_rules'] or ''}")
            false_ok += verdict == "OK" and want_claim["expected"] != "OK"
        if notes:
            print(f"#{k['id']} {text}")
            for n in notes:
                print(f"    {n}")
    print(f"\nFacts read correctly:     {right} of {stated} ({wrong} wrong, {missed} missed)")
    print(f"Facts not clearly stated: {invented} (and {dropped_total} thrown out for a bad quote)")
    print(f"Verdicts correct:         {verdicts} of {expenses} expenses in {len(key)} answers")
    print(f"Wrongly passed as OK:     {false_ok}")


def main():
    p = argparse.ArgumentParser(description="Read an AI's expense decision and check it against the policy")
    p.add_argument("text", nargs="?")
    p.add_argument("--measure", action="store_true")
    p.add_argument("--score", metavar="FACTS")
    p.add_argument("--set", default="reading", choices=["reading", "messy_first", "messy_held_back", "messy_hard", "messy_conflicts"])
    p.add_argument("--model", default="sonnet")
    p.add_argument("--save", metavar="FACTS")
    a = p.parse_args()
    if a.score:
        score(json.loads(Path(a.score).read_text(encoding="utf-8")), a.set)
    elif a.measure:
        answers = load(f"{a.set}_answers.json")
        with ThreadPoolExecutor(6) as pool:  # six at a time, one answer per call
            read = pool.map(lambda x: ask_claude(x["ai_answer"], a.model), answers)
            out = {str(x["id"]): facts for x, facts in zip(answers, read)}
        if a.save:
            Path(a.save).write_text(json.dumps(out, indent=1) + "\n", encoding="utf-8")
        score(out, a.set)
    elif a.text:
        for facts in ask_claude(a.text, a.model):
            claim, dropped = keep_quoted(facts, a.text)
            verdict, broken, missing = judge(claim)
            print(f"{verdict}\n  Facts read: {json.dumps(claim)}")
            for label, items in (("Broken", broken), ("Missing facts", missing), ("Thrown out, bad quote", dropped)):
                if items:
                    print(f"  {label}: {', '.join(items)}")
    else:
        p.error("give an answer to check, or use --measure or --score")


if __name__ == "__main__":
    try:
        main()
    except (RuntimeError, FileNotFoundError, subprocess.TimeoutExpired) as e:
        sys.exit(f"Stopped: {e}")
