# Answer checker

Checks an AI's expense decision against a written policy. The policy is made up.

1. `read_answer.py` has Claude list the facts stated in the AI's answer, each with a word-for-word quote. Facts whose quote isn't in the text are thrown out.
2. `answer_checker.py` applies the 10 rules in `expense_policy.md` with the Z3 logic engine and returns OK, BREAKS A RULE or CAN'T TELL.

## Run it

```
pip install z3-solver
python answer_checker.py                  # 25 rule tests, no AI involved
python read_answer.py --measure           # reads 40 answers with Claude and scores them
python read_answer.py 'Approved. The $800 printer has a receipt.'
```

Reading needs Claude Code installed and signed in. `--measure` makes 40 short calls on your plan.
Put answers containing `$` in single quotes.

## Files

- `reading_answers.json`: the 40 answers. `reading_key.json`: the facts and verdicts expected for each, written before any AI read them.
- `reading_prompt.md`: the instructions given to the reader.

## Result, 2026-12-29

One run. A Claude Sonnet helper given only the answers and the instructions, not the key, read 213 of 213 facts correctly, added none, and all 40 verdicts matched. Score it again with `python read_answer.py --score results_2026-12-29.json`.

The helper read all 40 answers in one sitting. `--measure` reads one per call through Claude Code, and that route has only been tested with simulated replies.

## Limits

- 40 clean, short answers is a small test. A perfect score here does not mean the reader makes no mistakes.
- The same author wrote the policy, the rules, the answers and the key, so scores show how it does on this set, not on a real policy.
- The quote check catches invented wording. It does not catch a real quote that is misread.
- The checker judges the decision, not the reason given for it.
