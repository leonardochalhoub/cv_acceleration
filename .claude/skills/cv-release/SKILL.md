---
name: cv-release
description: Verify every CV and, after the user confirms, commit and push so GitHub Actions releases the dated PDFs. Use when someone wants to publish or release their CV.
---

# Release

1. `gh repo view --json visibility,nameWithOwner`. If public, warn that the CV, profile and
   postings become visible to anyone, and require explicit confirmation.
2. `python -m cvkit check`. If anything is blocked, show why and stop.
3. `python -m cvkit build --role <role> --lang <lang>` for each CV and ask the user to
   review the PDFs in `output/`.
4. Show `git status`, `git diff profile/` and the repository name. Ask the user to confirm
   every new number, technology or credential in `profile/`: the profile is what every
   check trusts. Include every new file, such as `templates/labels/<lang>.yaml`: CI blocks
   the role if a file it needs is missing. Commit and push only after the user says yes.
5. Find the run for your commit and watch it (it can take a few seconds to appear; if none
   appears, the push touched no release paths):
   `gh run list --workflow 'Release CV' --commit "$(git rev-parse HEAD)" --json databaseId -q '.[0].databaseId'`
   then `gh run watch <id>`, then `gh release view cv-latest`.

CI repeats every check. Never upload assets by hand or bypass a blocked role.
