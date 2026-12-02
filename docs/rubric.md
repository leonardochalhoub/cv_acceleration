# Scoring rubric

There is no official or universal ATS score. This is this project's own rubric. A high
score does not guarantee that a given ATS parses the file or that a recruiter selects it.
Weights and thresholds are project judgment and live in `rubric/rubric.yaml`.

Release needs a total of at least 90 of 100 **and** every gate. Gates are pass/fail and
carry no points.

| ID | Criterion | Points | Evaluated by | Sources |
|----|-----------|--------|--------------|---------|
| P1 | All content text extracts in order (gate) | - | code | M1 |
| P2 | No ligature characters (gate) | - | code | PJ |
| P3 | No images, tables, columns or text boxes (gate) | - | code | M1, W |
| P4 | At most 2 pages (gate) | - | code | PJ |
| P5 | Font at least 10 pt (gate) | - | code | M1, M2 |
| P6 | Experiences newest first | 8 | code | M2, H, W |
| C1 | Role keyword coverage, full points at 80% | 22 | code | M1, M2, H |
| C2 | No keyword more than 6 times in the headline, summary and bullets | 4 | code | M1 |
| C3 | Bullets start with an action verb | 10 | agent | M1, M2, H |
| C4 | A result number (not a year, not part of a tool name such as S3); full points when 60% of experiences have one | 12 | code | M2, H |
| C5 | No first-person pronouns (word list) | 5 | code | M2, H |
| C6 | No vague words (word list) | 5 | code | M1 |
| C7 | Bullets state a result or purpose | 13 | agent | M2, H |
| C8 | Selected bullets are relevant to the role | 12 | agent | H, M2 |
| C9 | Bullets are specific, active and concise | 9 | agent | H |
| T1 | Truthfulness (gate) | - | code and agent | M1 |

Per-bullet criteria give points in proportion to the bullets that pass.

## Sources (read on 2026-12-01)
- M1: MIT CAPD, <https://capd.mit.edu/resources/make-your-resume-ats-friendly/>
- M2: MIT CAPD checklist, <https://capd.mit.edu/resources/resume-checklist/>
- H: Harvard FAS, <https://careerservices.fas.harvard.edu/resources/create-a-strong-resume>
- W: Workable (vendor blog), <https://resources.workable.com/blog/how-ATS-reads-resumes/>
- PJ: project judgment

## Where the sources disagree with this project
- M2 advises one page unless you have an advanced degree or 10+ years. The report warns
  but does not deduct points.
- M1 advises care with LaTeX and W prefers DOC or DOCX. P1 and P2 check text extraction,
  which does not prove how a specific ATS behaves.
- W asks for day-month-year dates; M2 asks for month and year. This project follows M2.

## Margins
Margins are 1.3 cm. A CV that would go over 2 pages with them is rebuilt automatically with
compact margins: 1.2 cm at the sides, 0.6 cm at top and bottom. `role.yaml` may set
`margins: {side, vertical}` in cm instead; that turns the automatic step off. Margins under
0.5 in (1.27 cm), which MIT advises against, are reported as a warning and not scored.

## What the checks cannot catch
- A tool that is in neither the profile, `keywords` nor `gaps` and is not detected in the
  posting, and numbers written as words, rely on the agent review and on you.
- A tool you lack must be listed under `gaps` and is then blocked as written (capitalized); a gap typed in lowercase is left to the reviewer. Role keywords are blocked in any case.
- Names of tools in a posting are only detected when capitalized inside a sentence. List
  the others under `gaps` in `role.yaml`.
- Numbers are matched with their percent sign and, in English, a following word. The check
  does not understand meaning.
- Translated job titles and degrees are free text: only the reviewer and you check them.
- The role keywords are chosen by the writing agent. Review `role.yaml`.
- Numbers written as words, and unit variants beyond a small alias table, are not matched. Magnitudes (k, M, thousand, million) are understood in English and, for translations, from the `magnitudes` and `percent_words` in the language's labels file.
- A keyword that is also an ordinary word (Teams, Access) blocks honest uses of the word; use the full product name.
- A plain four-digit number with no unit after it is read as a year, not a result.
- A posting tool that starts a sentence is not detected; list it under `gaps`.
- Agent judgments are committed files that you can edit. The score is a quality aid for
  your own CV, not tamper protection.
- First-person and vague-word checks only know the words in the label file.
