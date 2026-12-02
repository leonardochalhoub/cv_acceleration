---
name: cv-interview
description: Interview the user about their career and write profile/career.yaml. Use when someone wants to start their CV or add experience, courses, certifications or a target role.
---

# CV interview

Goal: a truthful `profile/career.yaml`. Copy the shape from
`examples/john-doe/profile/career.yaml`; the schema is `Profile` in `src/cvkit/models.py`.

## Privacy first
Run `gh repo view --json visibility`. If the repository is public, or visibility cannot be
checked, say so and get explicit confirmation before writing any real data. A phone number
is optional; do not push for it.

## Topics
Cover all nine, one question at a time:
1. experiences (employer, title, dates, what the user did), including projects worth showing
2. technologies
3. action verbs the user would use
4. results (numbers: time, money, volume, quality, people)
5. education
6. courses
7. certifications
8. spoken languages and levels
9. target roles

Every CV needs at least one experience. If the user has no jobs, record internships,
volunteering, projects or coursework as experiences.

When the user has nothing for another topic, add its key to `topics_none`: `technologies`, `action_verbs`, `results`, `education`, `courses`, `certifications`,
`languages`, `target_roles`.

## Rules
- Many languages change titles, adjectives and verb forms with the person. Ask, once and
  respectfully: "In languages that mark gender, do you identify as a man, a woman or
  non-binary? This is only used to word your CV correctly; nothing else is recorded."
  Man is `masculine`, woman is `feminine`, non-binary is `neutral`. For `neutral`, ask how
  they want to be written in the languages they need (an inclusive form, a neutral phrase such
  as "person who is an engineer", or a masculine or feminine form) and save the answer in
  `person.gender_wording`. Write the choice as `person.grammatical_gender`. It is mandatory before translating into a language that marks
  gender on people; skip it for English-only users and languages that do not mark it. It is used only for wording; never ask or record anything
  else about gender.
- Dates need a month. If the user does not remember one, ask them to check a document
  (contract, payslip, profile page); do not guess.
- Record only what the user said. Never estimate or round up a number.
- Record competencies that are not tools (budgeting, scheduling) as `technologies` too.
- One fact per accomplishment, with a stable lowercase id, in English.
- Put every technology the fact mentions in its `technologies` list, spelled one way.
- If a result is vague, ask for a measure; accept "I don't know".
- Show the file and ask the user to confirm it.

Finish with `python -m cvkit validate` and fix every reported field. Next: `/cv-tailor`.
