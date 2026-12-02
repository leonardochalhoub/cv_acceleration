---
name: cv-translate
description: Translate a role's English CV into other Latin-script languages with the same facts, then score them. Use when someone wants their CV in another language.
---

# Translate a CV

1. Require `cv/<role>/en.yaml`. If missing, stop and run `/cv-tailor` first.
2. Latin-script languages only. Name languages like `pt-br` or `es`. "Forward Deployed
   Engineer" stays in English in every language.
3. `person.grammatical_gender` is mandatory only for languages that mark gender on people
   (the labels file says so with `marks_gender: true`; you know which languages do). If it is missing from `profile/career.yaml`, ask the user the question in `cv-interview`
   (man, woman or non-binary; for non-binary also how they want to be written) and save it
   first. The translator decides wording, terminology and tense for each language itself;
   do not give it per-language rules. Then delegate to one `cv-translator` agent per language;
   they can run in parallel.
4. Ask the user about the recommended keyword translations and add the approved ones
   under `translations` in `role.yaml`. Only the language whose keyword translation
   changed needs a new score. After any later edit to `en.yaml`, translate the changed text
   again before scoring.
5. If a build exceeds 2 pages, use the `page-fitter` agent: cut in `en.yaml` and every
   translation, then rescore all of them.
6. Run `/cv-score` for each language that needs a score.
