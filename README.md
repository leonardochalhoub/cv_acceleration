# cv_acceleration

**A CV of at most 2 pages, tailored to each role, scored and released as a dated PDF, with Claude Code and GitHub Actions**

5 commands | 3 agents | 6 gates + 10 weighted criteria | English first, then any Latin-script language | no LLM key in CI

## Install

You need conda ([Miniforge](https://github.com/conda-forge/miniforge)) and [Claude Code](https://claude.com/claude-code). On Windows use WSL, and clone under your home folder (`~`), not `/mnt/c`. If `conda activate` says your shell is not initialized, run `conda init bash`, then open a new terminal.

```bash
# 1. Sign in to GitHub from a tiny environment (this also gives you the gh command)
conda create -n cvkit -c conda-forge -y gh && conda activate cvkit
gh auth login

# 2. Create your PRIVATE copy of the template and enter it
gh repo create my-cv --private --template leonardochalhoub/cv_acceleration --clone && cd my-cv

# 3. Install everything (about 5 minutes the first time)
scripts/setup.sh

# 4. Build your CV
claude        # then type: /cv-interview, /cv-tailor, /cv-score, /cv-release
```

Prefer the website? Press **Use this template → Create a new repository → Private**, then `git clone` it.

## What You Get

### 5 commands, one workflow

```text
/cv-interview → /cv-tailor → /cv-score → /cv-translate → /cv-release
   facts          one role      yes/no        other           check, ask,
   (profile)      (English)     judgments     languages       push
```

| Command | What it does | Writes |
|---------|--------------|--------|
| `/cv-interview` | Asks about experiences, technologies, action verbs, results, education, courses, certifications, languages and target role | `profile/career.yaml` |
| `/cv-tailor` | Selects and rewrites content for one role, from a posting or a role name; keeps it within 2 pages | `cv/<role>/en.yaml`, `role.yaml` |
| `/cv-score` | An independent reviewer agent judges the CV; code computes the score | `cv/<role>/<lang>.score.yaml` |
| `/cv-translate` | Translates the English CV with the same facts, then scores it | `cv/<role>/<lang>.yaml` |
| `/cv-release` | Verifies everything, asks you, then pushes so CI releases the PDFs | git commit |

### 3 agents (`.claude/agents/custom/`, all on Sonnet)

| Agent | Role |
|-------|------|
| `cv-scorer` | Judges a CV it did not write; never sees a job posting or an earlier score |
| `cv-translator` | Translates one language; several can run in parallel |
| `page-fitter` | Cuts a CV that exceeds 2 pages; never touches fonts, margins or spacing |

### A rubric you can read

[docs/rubric.md](docs/rubric.md) and `rubric/rubric.yaml`: 6 gates (text extracts in order, no ligatures, no images or tables, at most 2 pages, readable font and margins, and truthfulness) plus 10 weighted criteria. A release needs **90 of 100 and every gate**. Every criterion cites a source or is marked "project judgment".

What 90 means: code checks the format and the keywords, and a reviewer agent answers yes or no for each bullet. 44 of the 100 points are the reviewer agent's yes/no answers. It measures how well the CV follows public career-office guidance and fits the role you wrote down. It is not an ATS vendor's score and it does not predict a hiring decision.

## Step by step

### 1. Make a private copy first
Your profile, CVs and pasted job postings are personal data. Create the copy **private** (step 2 above). Do not use a fork: a fork of a public repository is public.

### 2. Set up
`scripts/setup.sh` creates (or updates) the `cvkit` environment with Tectonic (LaTeX), Poppler (PDF tools) and the GitHub CLI, installs the package at tested versions and runs the tests. The first PDF build downloads LaTeX files, so it needs a network connection. `scripts/setup.sh --check` only reports what is missing. Next time, start with `conda activate cvkit`.

Keep `examples/` and `tests/`: CI uses them. Your own data goes in `profile/` and `cv/`.

### 3. Build your CV
Start Claude Code in the repository folder (`claude`) and run:

1. `/cv-interview`: answer one question at a time. Say "none" for what you do not have. Nothing is invented: every number must come from you.
2. `/cv-tailor`: paste a job posting, or name a role. Review `role.yaml` (its keywords) and the CV text.
3. `/cv-score`: read the report. Below 90 or a failed gate, it lists what is missing; fix the wording and score again.
4. `/cv-translate` (optional): ask for a language such as `pt-br` or `es`. Approve the suggested keyword translations. A new language adds `templates/labels/<lang>.yaml`.
5. `/cv-release`: it runs every check, shows you what will be pushed and waits for your yes.

### 4. Get the PDF
A push to `main` runs the **Release CV** workflow. Download from the `cv-latest` release:

```bash
gh release download cv-latest --dir output --clobber
```

Files are named `YYYY-MM-DD_CV_<Name>_<Role>_<LANG>.pdf`. A new release replaces older files of the same role only, and a role is released only when all its languages pass. Removing or renaming a role leaves its older files in the release; delete them with `gh release delete-asset cv-latest <file>`. Recruiters cannot open files in a private repository's release: download the PDF and attach it. On WSL, `wslview output/<file>.pdf` opens it.

### 5. Keep it up to date
Edit `profile/career.yaml` or run `/cv-interview` again, then `/cv-tailor`, `/cv-score` and `/cv-release`. Commit everything, including a new `templates/labels/<lang>.yaml`: CI blocks a role if a file it needs is missing.

### 6. Update your copy of the template
Your copy has its own history, so fixes arrive by hand:

```bash
git remote add template https://github.com/leonardochalhoub/cv_acceleration.git   # once
git fetch template --tags
git checkout template/main -- src rubric tests scripts constraints.txt environment.yml pyproject.toml .claude .github examples docs CLAUDE.md templates/cv.tex.j2 templates/languages.yaml
git diff HEAD template/main -- templates/labels   # merge new label entries by hand; keep your own levels and terms
git diff --name-status HEAD template/main -- src tests scripts .claude .github examples docs   # D lines: files removed upstream, delete them
git status   # review, then commit
```

Read [CHANGELOG.md](CHANGELOG.md) first. Your `profile/`, `cv/`, `LICENSE` and `templates/labels/` are not touched. After an update, scores may be stale: run `/cv-score`.

## Commands (without Claude Code)

```bash
python -m cvkit validate                          # schema, fact references, translations
python -m cvkit build --role <role> --lang en     # PDF in output/
python -m cvkit judgments-template --role <role> --lang en
python -m cvkit score --role <role> --lang en     # after the reviewer filled the judgments
python -m cvkit check                             # everything CI checks
```

Add `--root examples/joe-doe` to try them on the fictional example. `python -m cvkit publish` is for CI; use `/cv-release` instead.

## What is checked, and what you must review
- `person.grammatical_gender` and `gender_wording` are optional, are used only to word titles and adjectives in languages that mark gender, and are never shown on the CV.
- Person, employer, institution and certification names and dates come only from your profile.
- Numbers, tools and posting names in the English CV must be supported by the facts a bullet cites; translations must repeat the English numbers. Translated titles, degrees, skill names and language levels are judged by the reviewer agent, so read translations yourself.
- The code cannot judge meaning, numbers written as words, or a tool typed in lowercase when it is not a role keyword. The full list is in [docs/rubric.md](docs/rubric.md#what-the-checks-cannot-catch).
- Latin-script languages only.

## When scores go stale
Editing a bullet, its facts, the role keywords or the English text behind a translation makes the affected judgments stale; `/cv-score` asks only about those. Headline and summary depend on the whole profile. Changes to the template or rubric need no new judgments: CI recomputes those checks. Changing a translated skill name or language level in the labels does need one. To dispute a judgment, tell `/cv-score` why; the override and your reason are saved in the score file.

## Troubleshooting

| You see | Do this |
|---------|---------|
| `score is stale or incomplete; run /cv-score` | Something a judgment depends on changed; run `/cv-score` |
| `no score; run /cv-score` | The CV has not been scored yet |
| `text runs into the margin ... near: ...` | Shorten the long word or URL named in the message |
| `the font cannot show: ...` | Replace those characters (symbols, emoji) with plain letters |
| `... pages, limit is 2` | Let `/cv-tailor` call `page-fitter`, or cut content yourself |
| `unsupported number` or `unsupported term` | The text claims something the cited facts do not say; fix the text, or add the fact through `/cv-interview` if it is true |
| `'<name>' is in the posting but not in the profile` | Remove it from the CV, or add it to the profile if it is true. For `Apache Airflow`, write the full name in the profile |
| `posting.md: not UTF-8 text` | Save the posting as UTF-8 |
| `'tectonic' is not installed` | Run `scripts/setup.sh`, then `conda activate cvkit` |
| `gh: To get started with GitHub CLI, please run: gh auth login` | Run `gh auth login` |
| `setup.sh` stops with a conda error | Run it again (it is safe to repeat); make sure you use Miniforge or conda-forge channels |

## Layout

```text
profile/career.yaml      your facts                   (created by you)
cv/<role>/               role, posting, CVs, scores   (created by you)
templates/               the LaTeX layout, per-language labels, and languages.yaml (which
                         languages mark gender on people)
rubric/rubric.yaml       weights and thresholds
src/cvkit/               the checker, renderer, scorer and release code
examples/joe-doe/        a fictional worked example (CC0)
tests/                   pytest suite and fixtures
.claude/                 skills, agents and project permissions
scripts/setup.sh         one-command setup
```

## Requirements

- Claude Code
- conda (Miniforge) on Linux, macOS or WSL
- A GitHub account (the GitHub CLI is installed by `scripts/setup.sh`)
- A network connection for the first PDF build

## Pull requests from Dependabot
Your copy includes `.github/dependabot.yml`, which opens a monthly pull request to update GitHub Actions. Merge it after CI is green, or close it; deleting the file turns it off.

## Contributing and security

[CONTRIBUTING.md](CONTRIBUTING.md), [SECURITY.md](SECURITY.md), [CHANGELOG.md](CHANGELOG.md).

## License

Code: [MIT](LICENSE). Example and fixture content: [CC0](examples/LICENSE).
