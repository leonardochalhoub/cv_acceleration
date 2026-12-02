# 📄 cv_acceleration

**✨ Make a very good CV with Claude. It fits on 1 or 2 pages, it is made for each job, and you get a PDF in English and in other languages. ✨**

🇬🇧 English first · 🌍 any Latin-script language · ⚧ respects your gender · 🔒 private by default · 🚫 no AI key needed on GitHub

## 🤔 What is this?

A CV (or résumé) is a short paper about you that you send to get a job.

This project helps you make one:

1. 💬 Claude **asks you questions** about your work, your studies and your skills.
2. ✍️ Claude **writes your CV** for the job you want. It uses only true things that you said. It never makes up facts.
3. 📊 A **checker** gives your CV a score from 0 to 100. Computer programs that read CVs (called ATS) can read it too.
4. 🌍 Claude can **translate** it into other languages.
5. 📦 GitHub **makes the PDF files** for you, with the date and the language in the name.

🇬🇧 English always comes first. Other languages are extra.

## 🧰 What you need

| You need | What it is | Where to get it |
|----------|-----------|-----------------|
| 🐙 A GitHub account | A website that keeps your files | [github.com](https://github.com) |
| 🤖 Claude Code | The helper that talks with you | [claude.com/claude-code](https://claude.com/claude-code) |
| 🐍 Miniforge (conda) | A tool that installs the other tools | [github.com/conda-forge/miniforge](https://github.com/conda-forge/miniforge) |

💻 You use a Mac, Linux, or Windows with WSL. WSL is a free way to run Linux inside Windows. If you use Windows, work inside your home folder (`~`), not inside `/mnt/c`.

## 🚀 Start here (4 steps)

Open a terminal. A terminal is a window where you type commands. Type these one by one.

**1️⃣ Sign in to GitHub.**

```bash
conda create -n cvkit -c conda-forge -y gh && conda activate cvkit
gh auth login
```

Answer the questions on the screen. Choose GitHub.com and sign in with your browser.

**2️⃣ Make your own PRIVATE copy.** 🔒 Private means only you can see it. Your CV has personal information, so it must be private.

```bash
gh repo create my-cv --private --template leonardochalhoub/cv_acceleration --clone && cd my-cv
```

⚠️ Do not use a "fork". A fork of a public project is public.

**3️⃣ Install everything.** ⏳ It takes about 5 minutes the first time.

```bash
scripts/setup.sh
```

💡 If `conda activate` says "your shell is not initialized", type `conda init bash`, close the terminal, open it again, and repeat the step.

**4️⃣ Start Claude.**

```bash
claude
```

🎉 Now you talk with Claude. Go to the next part.

## 🪄 Make your CV (5 commands)

Type these inside Claude, one after the other.

| Type this | What happens | What you get |
|-----------|--------------|--------------|
| 💬 `/cv-interview` | Claude asks you questions, one at a time. Say "none" when you have nothing to say. | A file with the facts about you: `profile/career.yaml` |
| ✍️ `/cv-tailor` | Paste a job ad, or say the job name. Claude writes your CV for that job. | Your English CV in `cv/<job>/en.yaml` |
| 📊 `/cv-score` | A second Claude checks your CV like a strict teacher. The computer adds the points. | A score and a list of what to fix |
| 🌍 `/cv-translate` | Claude writes the same CV in another language. This step is optional. | One more file per language |
| 📦 `/cv-release` | Claude checks everything, shows you what will be sent, and asks "OK?". | Your PDF files, made by GitHub |

🙌 You do not edit any LaTeX or code. You only talk.

> 🌟 **The golden rule:** Claude never invents anything. If a number or a skill is not true, it does not go in your CV. If Claude asks "is this true?", answer honestly.

## 🌍 Languages

**🇬🇧 English is the main language.** Every CV starts in English. You only need English to finish.

**🌐 Other languages are extra.** Ask `/cv-translate` for any language written with the Latin alphabet, like `pt-br` 🇧🇷 (Portuguese from Brazil), `es` 🇪🇸 (Spanish), `fr` 🇫🇷 (French), `de` 🇩🇪 (German), `it` 🇮🇹 (Italian) or `fi` 🇫🇮 (Finnish). About 80 languages are listed in [templates/languages.yaml](templates/languages.yaml).

- 📄 Each language is a **separate PDF**. The name of the file says which one:

  ```text
  2026-12-02_CV_John_Doe_Senior-Data-Engineer_EN.pdf
  2026-12-02_CV_John_Doe_Senior-Data-Engineer_PTBR.pdf
  2026-12-02_CV_John_Doe_Senior-Data-Engineer_ES.pdf
  ```

- 📦 All languages of a job go out **together**. If one language is not ready, the job waits.
- 🔁 The translation has the same facts, the same numbers and the same order as the English one. Claude writes it the way a native person would, not word by word.
- 🚫 Languages that do not use the Latin alphabet (Russian, Greek, Arabic, Hebrew, Hindi, Chinese, Japanese, Korean, Thai) do not work yet. You get a clear message.

### ⚧ Your gender is respected

In some languages, words change if the person is a man or a woman. In Portuguese, a man is "Engenheiro" and a woman is "Engenheira". Spanish, French, Italian, German and Polish do this too. English, Finnish, Hungarian and Turkish do not.

- ❓ `/cv-interview` asks one time: "Do you identify as a man, a woman or non-binary?"
- 💾 Your answer is saved as `grammatical_gender`: `masculine`, `feminine` or `neutral`.
- 🌈 If you say non-binary, Claude also asks how you want to be written. For example, a neutral phrase or an ending you like. It saves this in `gender_wording`.
- ✅ The translation then makes all the words about you agree: your job title ("Engenheira de Dados"), the verbs, and your language level ("Intermediária").
- 🙈 This is **only used for choosing the right words**. It is never printed on your CV. If you only want English, you can skip it.
- 📋 The file [templates/languages.yaml](templates/languages.yaml) says which languages need it. Where it needs it, you must answer before you translate.

## 📥 Get your PDF

When you finish `/cv-release`, GitHub makes the PDFs. ⏱️ It takes about 2 minutes. To download them, type this in the terminal:

```bash
gh release download cv-latest --dir output --clobber
```

📁 The PDFs are in the folder `output`. The name is `YEAR-MONTH-DAY_CV_<Name>_<Job>_<LANGUAGE>.pdf`.

- 🔄 A new release replaces the old files of the same job. It does not touch other jobs.
- 🗑️ If you delete or rename a job, its old files stay. Delete them with `gh release delete-asset cv-latest <file>`.
- 🔒 Your copy is private. A recruiter cannot open your link. **Download the PDF and send it yourself.**
- 🪟 On WSL, `wslview output/<file>.pdf` opens the PDF.

## 📐 How your CV looks

Section titles in capital letters with a line under them, a line between companies, and a `Tech:` line under each job. Margins are 1.3 cm. If your CV would not fit in 2 pages, the program makes the margins smaller by itself (0.6 cm at the top and bottom, 1.2 cm at the sides). The letters never get smaller. To see a full one, build the made-up John Doe:

```bash
python -m cvkit build --root examples/john-doe --role forward-deployed-engineer
```

## 🎯 What the score means

The score is from 0 to 100. A CV needs **90 points** and must pass **6 safety checks**. The safety checks are: the text can be read in order, no strange letters, no pictures or tables, at most 2 pages, a big enough font, and nothing untrue.

- 🖥️ A computer checks the format and the keywords.
- 🧑‍🏫 A second Claude says yes or no about each sentence. This is 44 of the 100 points.
- ⚠️ It is **this project's own score**. It is based on advice from university career offices ([the list is here](docs/rubric.md)). It is **not** the real score of any company, and it does not promise a job.

## 🛟 If something goes wrong

Read the message. It names the file and the line. Common ones:

| You see | What it means | What to do |
|---------|---------------|------------|
| `score is stale or incomplete; run /cv-score` | You changed something after it was scored. | Run `/cv-score` again. |
| `no score; run /cv-score` | This CV was never scored. | Run `/cv-score`. |
| `text runs into the margin ... near: ...` | A word or link is too long for the page. | Make that word or link shorter. |
| `the font cannot show: ...` | A symbol or emoji cannot be printed. | Use normal letters. |
| `... pages, limit is 2` | Your CV is too long. | Ask `/cv-tailor` to shorten it, or cut some lines. |
| `unsupported number` or `unsupported term` | The CV says something your facts do not say. | Fix the sentence. If it is true, add it with `/cv-interview`. |
| `'<name>' is in the posting but not in the profile` | The job ad has a tool you never said you use. | Remove it. If you really use it, add it to your facts. |
| `posting.md: not UTF-8 text` | The job ad file has strange characters. | Save the job ad as UTF-8 text. |
| `person.grammatical_gender: required for '<lang>'` | That language needs your gender word. | Run `/cv-interview` again, or write `grammatical_gender: masculine`, `feminine` or `neutral` under `person` in `profile/career.yaml`. |
| `... which the template font does not cover` | That language uses another alphabet. | Choose a language with the Latin alphabet. |
| `'tectonic' is not installed` | Tools are missing. | Run `scripts/setup.sh`, then `conda activate cvkit`. |
| `gh auth login` message | You are not signed in to GitHub. | Type `gh auth login`. |
| `setup.sh` stops with an error | Often a network problem. | Run it again. It is safe to repeat. |

## 🔄 Keep your CV up to date

Your CV is a living file.

1. ✏️ Change `profile/career.yaml`, or run `/cv-interview` again.
2. ▶️ Run `/cv-tailor`, then `/cv-score`, then `/cv-release`.
3. 💾 If you added a new language, a new file appears: `templates/labels/<language>.yaml`. **Save it too** when you commit. If it is missing, GitHub cannot make that language.

When you change something, the CV needs a new score. `/cv-score` only asks again about the sentences that changed. If you disagree with a "no", tell `/cv-score` why. Your reason is saved.

## 💡 Good to know

- 🧠 The checker cannot understand meaning. It cannot see a lie that is written with other words. **You must read your own CV and your translations.**
- 🔧 It checks tools you named, numbers, and names from the job ad. If a skill is not a tool name (like "budgeting"), Claude and you must check it.
- 🏷️ A small tool name that is also a normal word (like "Teams" or "Access") should be written in full ("Microsoft Teams").
- ✅ Nothing is sent to anyone until you say yes in `/cv-release`.

## ⬆️ Get new fixes from the template

Your copy has its own history, so new versions do not arrive by themselves. When the template gets a new version, do this:

```bash
git remote add template https://github.com/leonardochalhoub/cv_acceleration.git   # only the first time
git fetch template --tags
git checkout template/main -- src rubric tests scripts constraints.txt environment.yml pyproject.toml .claude .github examples docs CLAUDE.md templates/cv.tex.j2 templates/languages.yaml
git diff HEAD template/main -- templates/labels   # copy new lines by hand; keep your own words
git diff --name-status HEAD template/main -- src tests scripts .claude .github examples docs   # lines with D: files the template deleted; delete them too
git status   # look at it, then save (commit)
```

📖 Read [CHANGELOG.md](CHANGELOG.md) first. Your `profile/`, `cv/`, `LICENSE` and `templates/labels/` are not touched. After an update, run `/cv-score`.

🤖 The template also sends a monthly pull request from Dependabot (it updates GitHub Actions). Merge it when the checks are green, or close it. Delete `.github/dependabot.yml` to turn it off.

## 🧑‍💻 For people who like commands

You can use the checker without Claude:

```bash
python -m cvkit validate                          # checks your files
python -m cvkit build --role <job> --lang en      # makes a PDF in output/
python -m cvkit judgments-template --role <job> --lang en
python -m cvkit score --role <job> --lang en      # after the reviewer filled the file
python -m cvkit check                             # everything GitHub checks
```

Add `--root examples/john-doe` to try them on the made-up example person. `python -m cvkit publish` is for GitHub only. Use `/cv-release` instead.

What is where:

```text
profile/career.yaml      your facts                   (you create it)
cv/<job>/                the job, its ad, CVs, scores (you create it)
templates/               the page layout, the words per language, languages.yaml
rubric/rubric.yaml       the score rules
src/cvkit/               the program that checks, builds and scores
examples/john-doe/        a made-up example person (free to use)
tests/                   the tests
.claude/                 the commands and helpers for Claude
scripts/setup.sh         the one-command installer
```

📌 Keep `examples/` and `tests/`. GitHub uses them to check that everything works.

## 🤝 Help, safety and license

- 🙋 [CONTRIBUTING.md](CONTRIBUTING.md): how to help the project.
- 🛡️ [SECURITY.md](SECURITY.md): how to report a security problem. Never put your real CV in a public report.
- 📜 [CHANGELOG.md](CHANGELOG.md): what changed in each version.
- ⚖️ License: the code is [MIT](LICENSE). The example and test files are [CC0](examples/LICENSE), free for everyone.
