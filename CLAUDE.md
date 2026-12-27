# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## What this repository is

A GitHub Skills exercise ("Introduction to GitHub") generated from the `skills/introduction-to-github` template. There is no application code, build, lint, or test suite. The "program" is a chain of GitHub Actions workflows that guide a learner through the exercise by posting comments on the exercise issue (issue #1, linked from `README.md`).

## Architecture: workflow-driven step chain

Each step is a workflow in `.github/workflows/` that is enabled only after the previous step completes. On success, a step workflow disables itself (`gh workflow disable`) and enables the next (`gh workflow enable "Step N"`). Workflows are referenced by their `name:` field (`Step 0` … `Step 4`), so renaming a workflow breaks the chain.

| Workflow | Trigger | What it checks / does |
|---|---|---|
| `0-start-exercise.yml` | push to `main` (skipped when the repo is a template) | Creates the exercise issue, posts step 1 content, enables Step 1 |
| `1-create-a-branch.yml` | push to branch `my-first-branch` | Posts step 2 content |
| `2-commit-a-file.yml` | push to `my-first-branch` touching `PROFILE.md` | Posts step 3 content |
| `3-open-a-pull-request.yml` | PR to `main` from `my-first-branch` (opened/edited/synchronize/reopened) | Title must contain "Add my first file" (case-insensitive) and body must be non-empty; posts a results table, then step 4 content |
| `4-merge-your-pull-request.yml` | PR to `main` closed | Posts `x-review.md` and runs the shared finish-exercise workflow |

Shared pieces:
- Reusable workflows and comment templates come from the external repo `skills/exercise-toolkit` (pinned versions, mostly `v0.7.0`; Step 0 uses `v0.8.1`, Step 4's `find_exercise` uses `v0.5.0`).
- Comments are posted with `GrantBirki/comment`; the step text posted to the issue is read from `.github/steps/*.md`.
- Images referenced by step markdown live in `.github/images/` and are linked via absolute `github.com/<owner>/<repo>/blob/main/...?raw=true` URLs, so they only resolve once on `main`.

## Working in this repo

- The branch name `my-first-branch`, the file `PROFILE.md` at the repo root, and the PR title "Add my first file" are hard-coded expectations of the workflows. Pushing other branches/files does not advance the exercise.
- Pushing to `main` re-triggers Step 0 (`0-start-exercise.yml`).
- Edits to step content belong in `.github/steps/`; edits to progression logic belong in `.github/workflows/`.

## Subproject: `ai-product-intelligence/`

A separate Python project (AI Product Intelligence MVP) lives in `ai-product-intelligence/` and is
unrelated to the exercise workflows. It has its own `CLAUDE.md` with commands and invariants; work
from that directory when touching it.
