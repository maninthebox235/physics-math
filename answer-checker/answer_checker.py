"""Checks an AI's expense decision against a written policy, using the Z3 logic engine.

Setup:            pip install z3-solver
Run the tests:    python answer_checker.py
Check one claim:  python answer_checker.py my_claim.json

A claim file holds the AI's decision and the facts it relied on. Leave out any
fact you don't know, and the checker says what is missing instead of guessing:
  {"decision": "approve", "amount": 600, "category": "other", "receipt": true,
   "manager_ok": false, "days_since": 5, "self_approved": false}
"""
import json
import sys
from pathlib import Path

from z3 import (And, Bool, Const, Implies, Int, Not, Or, Real, RealVal, Solver, sat, substitute, unsat)
from z3.z3util import get_vars

CATEGORIES = ["meal", "hotel", "flight", "other"]

# The facts a claim can contain
approved = Bool("approved")
amount, flight_hours = Real("amount"), Real("flight_hours")
days_since, people, nights = Int("days_since"), Int("people"), Int("nights")
receipt, manager_ok, director_ok = Bool("receipt"), Bool("manager_ok"), Bool("director_ok")
alcohol, client_present = Bool("alcohol"), Bool("client_present")
economy, self_approved = Bool("economy"), Bool("self_approved")
is_cat = {c: Bool(f"is_{c}") for c in CATEGORIES}

FIELDS = {str(v): v for v in (amount, flight_hours, days_since, people, nights, receipt, manager_ok,
                              director_ok, alcohol, client_present, economy, self_approved)}
YES_NO = {n for n, v in FIELDS.items() if v.sort().name() == "Bool"}
WHOLE = {"days_since", "people", "nights"}

# What must be true for a claim to be payable. Edit these to match your policy.
REQUIREMENTS = {
    "R1 receipt over $25": Implies(amount > 25, receipt),
    "R2 manager over $500": Implies(amount > 500, manager_ok),
    "R3 director over $2,000": Implies(amount > 2000, director_ok),
    "R4 within 60 days": days_since <= 60,
    "R5 meal limit $75 per person": Implies(is_cat["meal"], amount <= 75 * people),
    "R6 alcohol needs a client": Implies(alcohol, client_present),
    "R7 hotel limit $250 per night": Implies(is_cat["hotel"], amount <= 250 * nights),
    "R8 economy unless over 6 hours": Implies(And(is_cat["flight"], Not(economy)), flight_hours > 6),
    "R9 no self-approval": Not(self_approved),
}
RULES = {name: Implies(approved, req) for name, req in REQUIREMENTS.items()}
RULES["R10 valid claims must be paid"] = Implies(Not(approved), Not(And(*REQUIREMENTS.values())))

# Common sense the policy does not spell out
BACKGROUND = [amount >= 0, days_since >= 0, people >= 1, nights >= 1, flight_hours >= 0,
              Or(*is_cat.values())]
BACKGROUND += [Not(And(is_cat[a], is_cat[b])) for a in CATEGORIES for b in CATEGORIES if a < b]


def to_facts(claim):
    """Turn a claim into logic, rejecting anything misspelled or of the wrong type."""
    unknown = set(claim) - set(FIELDS) - {"decision", "category"}
    if unknown:
        raise ValueError(f"Unknown field(s): {', '.join(sorted(unknown))}")
    if claim.get("decision") not in ("approve", "deny"):
        raise ValueError('"decision" must be "approve" or "deny"')
    facts = [approved == (claim["decision"] == "approve")]
    if "category" in claim:
        if claim["category"] not in CATEGORIES:
            raise ValueError(f'"category" must be one of {CATEGORIES}')
        facts.append(is_cat[claim["category"]])
        if claim["category"] != "meal" and "alcohol" not in claim:
            facts.append(Not(alcohol))  # assumption: only meals need the alcohol question asked
    for name, var in FIELDS.items():
        if name not in claim:
            continue
        value = claim[name]
        if name in YES_NO:
            if not isinstance(value, bool):
                raise ValueError(f'"{name}" must be true or false')
            facts.append(var == value)
        elif isinstance(value, bool) or not isinstance(value, int if name in WHOLE else (int, float)):
            raise ValueError(f'"{name}" must be a {"whole " if name in WHOLE else ""}number')
        else:
            facts.append(var == (value if name in WHOLE else RealVal(str(value))))
    return facts


def possible(*conditions):
    s = Solver()
    s.add(*BACKGROUND, *conditions)
    result = s.check()
    if result not in (sat, unsat):
        raise RuntimeError("Z3 could not decide this one")
    return result == sat


def matters(name, rule, facts):
    """True if changing only this fact could change whether the rule is broken."""
    var = FIELDS[name]
    other = Const(f"other_{name}", var.sort())
    swapped = [substitute(c, (var, other)) for c in BACKGROUND]
    return possible(*facts, *swapped, rule, Not(substitute(rule, (var, other))))


def check(claim):
    """Return (verdict, broken rules, undecided rules, missing facts)."""
    facts = to_facts(claim)
    if not possible(*facts):
        raise ValueError("The facts are impossible, such as a negative amount")
    broken, undecided, missing = [], [], set()
    for name, rule in RULES.items():
        if not possible(*facts, rule):
            broken.append(name)
        elif possible(*facts, Not(rule)):
            undecided.append(name)
            names = {str(v) for v in get_vars(rule)}
            missing |= {n for n in names if n in FIELDS and n not in claim and matters(n, rule, facts)}
            if "category" not in claim and any(n.startswith("is_") for n in names):
                missing.add("category")
    if broken:
        return "BREAKS A RULE", broken, undecided, sorted(missing)
    if undecided:
        return "CAN'T TELL", [], undecided, sorted(missing)
    return "OK", [], [], []


def run_tests(path):
    tests = json.loads(path.read_text(encoding="utf-8"))
    right = 0
    for t in tests:
        verdict, broken, _, missing = check(t["claim"])
        got = [b.split()[0] for b in broken]
        ok = verdict == t["expected"] and got == t.get("expected_rules", [])
        right += ok
        detail = "; ".join(broken) or (f"missing: {', '.join(missing)}" if missing else "")
        print(f"{'pass' if ok else 'FAIL'}  #{t['id']:<3}{verdict:<15}{detail}")
    print(f"\n{right} of {len(tests)} verdicts matched the expected answers")
    return right == len(tests)


if __name__ == "__main__":
    if len(sys.argv) > 1:
        try:
            verdict, broken, undecided, missing = check(json.loads(Path(sys.argv[1]).read_text(encoding="utf-8")))
        except ValueError as e:
            sys.exit(f"Problem with the claim file: {e}")
        print(verdict)
        for label, items in (("Broken", broken), ("Undecided", undecided), ("Missing facts", missing)):
            if items:
                print(f"  {label}: {'; '.join(items)}")
    else:
        sys.exit(0 if run_tests(Path(__file__).with_name("test_answers.json")) else 1)
