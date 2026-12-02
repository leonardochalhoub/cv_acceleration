#!/usr/bin/env bash
# Maintainer-only: verify CI on a private scratch repo, then publish a fresh first commit,
# apply repository settings, tag and release.
#
#   scripts/maintainer/publish.sh scratch                 build, push to the private scratch repo
#   scripts/maintainer/publish.sh publish --yes --tree T  replace public main, then finish
#   scripts/maintainer/publish.sh finish                  settings, ruleset, tag, release (repeatable)
#   scripts/maintainer/publish.sh status                  show runs, release and settings
#
# `scratch` prints the tree id it tested; `publish` refuses any other tree (--tree).
# DRY_RUN=1 prints the commands without running them (it still reads GitHub to check state).
# Needs: gh signed in (or GITHUB_TOKEN in .env.local), git, a clean working tree on main.
set -euo pipefail

cd "$(dirname "$0")/../.."
export PYTHONPATH="$PWD/src${PYTHONPATH:+:$PYTHONPATH}"   # run cvkit from this checkout
REPO="leonardochalhoub/cv_acceleration"
SCRATCH="leonardochalhoub/cv-acceleration-ci-test"
TAG="v0.1.0"
OLD_MAIN="196fe66b3d5888b7b5b1fed47a634b3ead6848b2"
DESCRIPTION="Role-targeted CVs (max 2 pages) with Claude Code, scored by a sourced rubric, released as PDFs by GitHub Actions"
STAMP="$(date +%Y%m%d-%H%M%S)"
TMP_FILES=()
trap 'rm -rf "${TMP_FILES[@]}"' EXIT

say() { printf '\n== %s\n' "$*"; }
die() { printf 'STOP: %s\n' "$*" >&2; exit 1; }
run() {
  printf '+ %s\n' "$*"
  if [ "${DRY_RUN:-0}" != "1" ]; then "$@"; fi
}

ensure_gh() {
  command -v gh >/dev/null || die "gh is not installed (conda activate cvkit)"
  if ! gh auth status >/dev/null 2>&1; then
    if [ -z "${GH_TOKEN:-}" ] && [ -f .env.local ]; then
      token="$(sed -n 's/^\(export \)\{0,1\}\(GITHUB_TOKEN\|GH_TOKEN\)=//p' .env.local | head -n 1 | tr -d "\"'\r" || true)"
      if [ -n "$token" ]; then export GH_TOKEN="$token"; fi
    fi
    gh auth status >/dev/null 2>&1 || die "gh is not signed in: run 'gh auth login'"
  fi
}

ensure_clean_main() {
  [ "$(git branch --show-current)" = "main" ] || die "check out main first"
  [ -z "$(git status --porcelain)" ] || die "the working tree is not clean; commit or stash"
}

checks() {
  say "Local checks"
  if [ "${DRY_RUN:-0}" = "1" ]; then echo "(skipped in dry run)"; return; fi
  ruff check .
  ruff format --check .
  mypy src
  pytest -q
  python -m cvkit check --root examples/john-doe
}

repo_exists() { gh repo view "$1" >/dev/null 2>&1; }

cmd_scratch() {
  ensure_clean_main
  checks
  ensure_gh
  tree="$(git rev-parse 'HEAD^{tree}')"
  say "Build a scratch copy shaped like a user's repository (fictional data only)"
  dir="$(mktemp -d)"; TMP_FILES+=("$dir")
  git archive HEAD | tar -x -C "$dir"
  cp -r examples/john-doe/profile "$dir/profile"
  cp -r examples/john-doe/cv "$dir/cv"
  ( cd "$dir"
    git init -q -b main && git add -A
    git -c user.name="CI test" -c user.email="ci-test@example.com" commit -q -m "Scratch copy (fictional data)"
    if repo_exists "$SCRATCH"; then
      say "The scratch repository exists; replace its contents (it is disposable)"
      run git remote add origin "https://github.com/$SCRATCH.git"
      run git push --force origin main
    else
      say "Create the private scratch repository and push"
      run gh repo create "$SCRATCH" --private --source . --push
    fi
    sleep 5
    say "Start the workflows by hand (a force-pushed new history does not trigger path filters)"
    run gh workflow run "CI" --repo "$SCRATCH" --ref main
    run gh workflow run "Release CV" --repo "$SCRATCH" --ref main
    run gh workflow run "Setup script" --repo "$SCRATCH" --ref main
  )
  cat <<NEXT

Tested tree: $tree
Watch (read-only; Claude can run these too):
  gh run list --repo $SCRATCH
  gh release view cv-latest --repo $SCRATCH
When ubuntu (and macOS, if a runner is available) are green, publish with:
  scripts/maintainer/publish.sh publish --yes --tree $tree
NEXT
}

wait_for_ci() {
  sha="$1"; id=""
  say "Wait for CI on $sha"
  for _ in $(seq 1 6); do
    id="$(gh run list --repo "$REPO" --commit "$sha" --workflow CI --json databaseId -q '.[0].databaseId' 2>/dev/null || true)"
    [ -z "$id" ] || break
    sleep 10
  done
  if [ -z "$id" ]; then
    echo "No push-triggered run appeared (normal after a force-push); starting CI by hand"
    gh workflow run CI --repo "$REPO" --ref main
    sleep 15
    id="$(gh run list --repo "$REPO" --workflow CI --event workflow_dispatch --json databaseId -q '.[0].databaseId' 2>/dev/null || true)"
  fi
  [ -n "$id" ] || die "no CI run appeared; check the Actions tab, then run: $0 finish"
  gh run watch "$id" --repo "$REPO" --exit-status || die "CI failed; fix forward, then run: $0 finish"
}

cmd_finish() {
  ensure_gh
  say "Check admin rights"
  [ "$(gh repo view "$REPO" --json viewerPermission -q .viewerPermission)" = "ADMIN" ] || die "the token needs admin rights on $REPO"
  say "Repository settings"
  run gh api -X PUT "repos/$REPO/private-vulnerability-reporting"
  run gh api -X PUT "repos/$REPO/vulnerability-alerts"
  run gh api -X PUT "repos/$REPO/automated-security-fixes"
  run gh api -X PUT "repos/$REPO/actions/permissions/workflow" -f default_workflow_permissions=read -F can_approve_pull_request_reviews=false
  run gh repo edit "$REPO" --template --description "$DESCRIPTION" --add-topic cv --add-topic resume --add-topic ats --add-topic claude-code --add-topic latex --add-topic github-actions --enable-wiki=false

  say "Protect main from deletion and force-push (after the new history is in)"
  if gh api "repos/$REPO/rulesets" --jq '.[].name' | grep -qx 'Protect main'; then
    echo "ruleset 'Protect main' already exists"
  else
    run gh api -X POST "repos/$REPO/rulesets" --input - <<'JSON'
{"name":"Protect main","target":"branch","enforcement":"active",
 "conditions":{"ref_name":{"include":["~DEFAULT_BRANCH"],"exclude":[]}},
 "rules":[{"type":"deletion"},{"type":"non_fast_forward"}]}
JSON
  fi

  say "Tag and release $TAG"
  if git rev-parse -q --verify "refs/tags/$TAG" >/dev/null; then echo "tag exists locally"; else run git tag -a "$TAG" -m "cv_acceleration 0.1.0" HEAD; fi
  run git push origin "$TAG"
  if gh release view "$TAG" --repo "$REPO" >/dev/null 2>&1; then
    echo "release $TAG already exists"
  else
    run gh release create "$TAG" --repo "$REPO" --verify-tag --title "$TAG" --notes "First version. See CHANGELOG.md. The attached PDFs are the fictional John Doe example."
  fi

  say "Attach the example PDFs so visitors can see a result"
  out="$(mktemp -d)"; TMP_FILES+=("$out")
  for role in forward-deployed-engineer senior-data-engineer; do
    for lang in en pt-br; do
      run python -m cvkit build --root examples/john-doe --role "$role" --lang "$lang" --out "$out"
    done
  done
  if [ "${DRY_RUN:-0}" != "1" ]; then
    run gh release upload "$TAG" "$out"/*.pdf --repo "$REPO" --clobber
  fi
  say "Done. Verify with: $0 status"
}

cmd_publish() {
  shift
  yes=0; tested=""
  while [ $# -gt 0 ]; do
    case "$1" in
      --yes) yes=1 ;;
      --tree) shift; tested="${1:-}" ;;
      *) die "unknown option $1" ;;
    esac
    shift
  done
  ensure_clean_main
  [ "$yes" = 1 ] || [ "${DRY_RUN:-0}" = "1" ] || die "this replaces the public main branch; add --yes after the scratch test is green"
  [ -n "$tested" ] || [ "${DRY_RUN:-0}" = "1" ] || die "add --tree <id>: the tree id that 'scratch' printed and that CI tested"
  checks
  ensure_gh
  [ "$(git rev-parse 'HEAD^{tree}')" = "${tested:-$(git rev-parse 'HEAD^{tree}')}" ] || die "HEAD is not the tree that was tested on the scratch repository"
  [ "$(git remote get-url origin)" = "https://github.com/$REPO.git" ] || die "origin is not $REPO"

  say "Check what is on GitHub now"
  remote="$(git ls-remote origin refs/heads/main | cut -f1)"
  [ -n "$remote" ] || die "origin has no main branch"
  echo "remote main is $remote"
  if [ "$remote" = "$(git rev-parse HEAD)" ]; then
    echo "already published; finishing the remaining steps"
    cmd_finish; return
  fi
  [ "$remote" = "$OLD_MAIN" ] || die "remote main changed since the review; look at it before replacing"

  say "Back up the local repository outside the working tree"
  run git branch "backup/pre-squash-$STAMP"
  run git bundle create "$HOME/cv_acceleration-pre-squash-$STAMP.bundle" --all

  say "Create one fresh root commit from the current files"
  msg="$(mktemp)"; TMP_FILES+=("$msg")
  cat >"$msg" <<'MSG'
cv_acceleration 0.1.0: role-targeted, scored CV template

Structured career facts are tailored per role, checked for traceability, scored
against a sourced rubric (90 of 100 plus gates), translated and released as
dated PDFs of at most 2 pages. Includes five Claude Code skills, three agents,
a fictional example, CI and release workflows.

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
MSG
  if [ "${DRY_RUN:-0}" = "1" ]; then
    echo "+ git commit-tree HEAD^{tree} -F $msg"; new="(dry run)"
  else
    new="$(git commit-tree 'HEAD^{tree}' -F "$msg")"
    git diff --quiet "$new" HEAD || die "fresh commit differs from the current files"
  fi

  say "Replace public main (only if it is still $remote)"
  run git push --force-with-lease="main:$remote" origin "$new:refs/heads/main"
  run git reset --hard "$new"
  [ "${DRY_RUN:-0}" = "1" ] || wait_for_ci "$new"
  cmd_finish
}

cmd_status() {
  ensure_gh
  gh repo view "$REPO" --json visibility,isTemplate,description,repositoryTopics,defaultBranchRef
  [ "$(gh repo view "$REPO" --json isTemplate -q .isTemplate)" = "true" ] || echo "WARNING: not a template repository yet"
  gh run list --repo "$REPO" --limit 8
  gh release list --repo "$REPO" --limit 3
  gh api "repos/$REPO" --jq '.security_and_analysis'
  gh api "repos/$REPO/rulesets" --jq '.[].name'
}

case "${1:-}" in
  scratch) cmd_scratch ;;
  publish) cmd_publish "$@" ;;
  finish) cmd_finish ;;
  status) cmd_status ;;
  *) echo "Usage: $0 scratch | publish --yes --tree <id> | finish | status   (DRY_RUN=1 to preview)" >&2; exit 2 ;;
esac
