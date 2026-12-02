# Contributing

Thanks for helping. [CLAUDE.md](CLAUDE.md) is the technical guide (architecture, rules that
must not be weakened, how to change the rubric, labels and examples); it applies to people too.

## Quick path
```bash
scripts/setup.sh && conda activate cvkit
ruff check . && ruff format --check . && mypy src && pytest -q
python -m cvkit check --root examples/john-doe
```

## Pull requests
- One change per pull request, with a test for each bug fixed. Use realistic honest text, not
  only attack strings: blocking honest CV text is as serious as letting a false claim through.
- Look at a rendered PDF after any template change; the automatic checks cannot see layout.
- **No real personal data**, anywhere, ever. Use the fictional John Doe.
- Do not weaken a gate or the "never invent facts" rule to make a test pass.

## Maintainers
- `scripts/maintainer/publish.sh` automates the admin steps (scratch CI test, fresh first commit,
  settings, tag, release). Run it yourself with `!` in Claude Code or in a terminal: the
  project permissions deliberately stop an agent from creating repositories or changing
  settings, so that a prompt-injected agent cannot publish a user's CV.
- Enable **Settings → General → Template repository** so "Use this template" appears.
- Tag releases (`vX.Y.Z`) and list changes in [CHANGELOG.md](CHANGELOG.md); users update
  their copy as described in the README.
