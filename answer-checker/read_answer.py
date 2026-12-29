"""Reads an AI's expense decision in plain words, then checks it against the policy.

An AI (Claude, through Claude Code) lists the facts stated in the text, and
answer_checker.py applies the rules. Each fact must come with a quote. A quote
that isn't in the text is thrown out, so an invented fact becomes a missing one.

Setup:               pip install z3-solver, and Claude Code installed and signed in
Check one answer:    python read_answer.py 'Approved. The $800 printer has a receipt.'
Measure the reader:  python read_answer.py --measure [--model sonnet] [--save facts.json]
Score saved facts:   python read_answer.py --score facts.json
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


def value_schema(name):
    if name == "decision":
        return {"type": "string", "enum": ["approve", "deny"]}
    if name == "category":
        return {"type": "string", "enum": CATEGORIES}
    return {"type": "boolean" if name in YES_NO else "integer" if name in WHOLE else "number"}


NAMES = ["decision", "category", *FIELDS]
SCHEMA = {"type": "object", "additionalProperties": False, "properties": {
    n: {"type": "object", "additionalProperties": False, "required": ["value", "quote"],
        "properties": {"value": value_schema(n), "quote": {"type": "string"}}} for n in NAMES}}


def ask_claude(text, model):
    """Return {fact: {"value", "quote"}} as listed by the AI. It gets no tools and sees only this text."""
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
    return reply["structured_output"]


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
    try:
        verdict, broken, _, missing = check(claim)
    except ValueError as e:
        return f"UNREADABLE ({e})", [], []
    return verdict, [b.split()[0] for b in broken], missing


def score(all_facts):
    """Compare facts and verdicts with the answer key and print what went wrong."""
    texts = {a["id"]: a["ai_answer"] for a in json.loads((HERE / "reading_answers.json").read_text(encoding="utf-8"))}
    key = json.loads((HERE / "reading_key.json").read_text(encoding="utf-8"))
    stated = right = invented = wrong = missed = verdicts = false_ok = dropped_total = 0
    for k in key:
        claim, dropped = keep_quoted(all_facts[str(k["id"])], texts[k["id"]])
        dropped_total += len(dropped)
        problems = []
        for n in NAMES:
            want, got = k["claim"].get(n), claim.get(n)
            stated += want is not None
            if want == got:
                right += want is not None
            elif want is None:
                invented += 1
                problems.append(f"{n}: not stated, read as {got}")
            elif got is None:
                missed += 1
                problems.append(f"{n}: missed {want}")
            else:
                wrong += 1
                problems.append(f"{n}: {want} read as {got}")
        verdict, broken, _ = judge(claim)
        same = verdict == k["expected"] and broken == k["expected_rules"]
        verdicts += same
        false_ok += verdict == "OK" and k["expected"] != "OK"
        if problems or not same:
            print(f"#{k['id']} {texts[k['id']]}\n    verdict {verdict} {broken or ''}, expected {k['expected']} {k['expected_rules'] or ''}")
            for p in problems:
                print(f"    {p}")
    print(f"\nFacts read correctly:   {right} of {stated} ({wrong} wrong, {missed} missed)")
    print(f"Facts not in the text:  {invented} (and {dropped_total} thrown out for a bad quote)")
    print(f"Verdicts correct:       {verdicts} of {len(key)}")
    print(f"Wrongly passed as OK:   {false_ok}")


def main():
    p = argparse.ArgumentParser(description="Read an AI's expense decision and check it against the policy")
    p.add_argument("text", nargs="?")
    p.add_argument("--measure", action="store_true")
    p.add_argument("--score", metavar="FACTS")
    p.add_argument("--model", default="sonnet")
    p.add_argument("--save", metavar="FACTS")
    a = p.parse_args()
    if a.score:
        score(json.loads(Path(a.score).read_text(encoding="utf-8")))
    elif a.measure:
        answers = json.loads((HERE / "reading_answers.json").read_text(encoding="utf-8"))
        with ThreadPoolExecutor(6) as pool:  # six at a time, one answer per call
            read = pool.map(lambda x: ask_claude(x["ai_answer"], a.model), answers)
            out = {str(x["id"]): facts for x, facts in zip(answers, read)}
        if a.save:
            Path(a.save).write_text(json.dumps(out, indent=1) + "\n", encoding="utf-8")
        score(out)
    elif a.text:
        claim, dropped = keep_quoted(ask_claude(a.text, a.model), a.text)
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
