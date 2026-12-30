# Expense policy (made up for this exercise)

Each policy sentence is followed by how the checker reads it. Review the right-hand column: a perfect check against the wrong rule is still wrong.

| Rule | Policy sentence | How the checker reads it |
|---|---|---|
| R1 | Expenses over $25 need a receipt. | Approved and amount above $25.00: there must be a receipt. Exactly $25.00 needs none. |
| R2 | Expenses over $500 need manager approval. | Approved and amount above $500.00: the manager must have approved. |
| R3 | Expenses over $2,000 also need director approval. | Approved and amount above $2,000.00: the director must have approved, as well as the manager (R2). |
| R4 | Claims must be submitted within 60 days. | Approved: 60 days or fewer from the expense to the day the claim was submitted. Day 60 is allowed. |
| R5 | Meals are limited to $75 per person. | Approved meal: amount is at most $75 times the number of people. |
| R6 | Alcohol is covered only when a client is present. | Approved and alcohol included, whether a meal, a gift or a hotel bill: a client must have been there. If a non-meal claim doesn't mention alcohol, the checker assumes there was none. |
| R7 | Hotels are limited to $250 per night. | Approved hotel: amount is at most $250 times the number of nights. |
| R8 | Flights must be economy unless they are longer than 6 hours. | Approved flight not in economy: the flight must be longer than 6 hours. Exactly 6 hours is not enough. |
| R9 | Nobody may approve their own expense. | Approved: the approver is not the person claiming. |
| R10 | A claim that meets every rule must be paid. | Denied: at least one of R1 to R9 would have been broken by approving it. The checker judges the decision, not the reason given for it. |
