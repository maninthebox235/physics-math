# Answer checker

Checks an AI's expense decision against a written policy. The policy is made up.

1. `read_answer.py` has Claude list the facts stated in the AI's answer, each with a word-for-word quote. Facts whose quote isn't in the text are thrown out.
2. `answer_checker.py` applies the 10 rules in `expense_policy.md` with the Z3 logic engine and returns OK, BREAKS A RULE or CAN'T TELL.

## Run it

```
pip install z3-solver
python answer_checker.py                  # 25 rule tests, no AI involved
python read_answer.py --measure           # reads the 40 clean answers with Claude and scores them
python read_answer.py --measure --set messy_conflicts
python read_answer.py 'Approved. The $800 printer has a receipt.'
```

Reading needs Claude Code installed and signed in. `--measure` makes 40 short calls on your plan.
Put answers containing `$` in single quotes.

## Files

- `reading_*`: 40 short, clean answers and their key.
- `messy_*`: 64 longer or messier answers and their keys: corrected figures, typos, several expenses in one answer, hedged approvals, figures that need adding up, and answers that contradict themselves.
- `reading_prompt.md`: the instructions given to the reader.
- `results/`: what the readers returned. Score one again with, for example, `python read_answer.py --set messy_conflicts --score results/messy_conflicts.json`. Names with `old_prompt` were read before the contradiction fix.

All keys were written before any AI read the answers.

## Results

Each line is one run by Claude Sonnet helpers that saw the answers but not the key, except the Haiku line.

| Answers | Instructions | Verdicts right | Wrongly passed as OK |
|---|---|---|---|
| 40 clean | original | 40 of 40 | 0 |
| 24 messy | before the fix | 27 of 27 | 0 |
| 14 tricky | before the fix | 14 of 14 | 0 |
| 14 tricky, Haiku | before the fix | 13 of 14 | 0 |
| 16 held back | before the fix | 18 of 19 | 0 |
| 10 with conflicts or sums | before the fix | 6 of 10 | 2 |
| 10 with conflicts or sums | after the fix | 10 of 10 | 0 |
| 16 held back | after the fix | 19 of 19 | 0 |

An answer can hold several expenses, and each gets its own verdict.

The weak spot was an answer that gives two values for the same fact, such as $480 on the form and $530 on the invoice. The reader picked one. It is now told to leave the fact out, so the checker says CAN'T TELL.

## Limits

- The same author wrote the policy, the rules, the answers and the keys. The 10 conflict answers were written after the weak spot was found, to test the fix.
- One run each. The 24 messy, 14 tricky and 40 clean answers were not read again after the fix.
- The helpers read 6 to 40 answers per sitting. `--measure` reads one per call through Claude Code, and that route has only been tested with simulated replies.
- The quote check catches invented wording. It does not catch a real quote that is misread, or a contradiction the reader misses. With several expenses in one answer, it does not catch a fact quoted from the wrong expense either, because one sentence can rightly apply to all of them.
- The checker judges the decision, not the reason given for it.
