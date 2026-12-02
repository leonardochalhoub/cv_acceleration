# Security policy

## Reporting a vulnerability
Please report security problems **privately** through GitHub's "Report a vulnerability" button
on the Security tab of this repository. Do not open a public issue.

Examples that matter here: a way for CV text or a job posting to run commands or escape
LaTeX, a way to publish a release without the checks, or a workflow that leaks a token.

## Never share personal data
Do not paste a real CV, profile, job posting or email address into an issue, pull request or
report. Reduce the problem to fictional text.

## Supported versions
Only the latest release receives fixes.

## What the project defends
CV text and job postings are untrusted: values are escaped before reaching LaTeX, Tectonic
runs with `--untrusted`, and agents are told to treat postings as data. These are defenses,
not a security boundary: review what an agent proposes before you commit it.
