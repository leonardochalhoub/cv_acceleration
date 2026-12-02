---
name: cv-score
description: Score a CV out of 100 against the rubric using an independent reviewer agent whose yes/no judgments cvkit verifies. Use after writing, editing or translating a CV, or when a score is stale.
---

# Score a CV

1. `python -m cvkit judgments-template --role <role> --lang <lang>`. It writes
   `output/<role>.<lang>.judgments.yaml`, keeping answers for unchanged items.
2. If items need judgment, delegate to the `cv-scorer` agent, passing only the role and
   language. Do not tell it who wrote the CV, what score is wanted or what you think.
3. `python -m cvkit score --role <role> --lang <lang>`. Show the report and the reasons.
4. Below 90 or a failed gate: fix the wording (`/cv-tailor`) and start again at step 1.

Never write judgments yourself, and never clear an answer to get a new one.

## Disputes
If the user says a judgment is wrong, show them the text, the cited facts and the reason.
Only if they decide to override it, set that value in the judgments file, set
`reason: "user override: <their explanation>"`, and run step 3.

If true facts cannot reach 90, say which criteria and keywords are missing and stop.
