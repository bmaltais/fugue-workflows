# vision.md: bmaltais/fugue-workflows

Approved by AstroPepe on 2026-12-17. Written 2026-12-17 from README, CONTRIBUTING.md, IMPOSSIBLE.md, the one
open issue, the last 40 PRs, CI and labels. Lines marked **[guess]** are inferred, not stated in the repo.

**Recommendation:** cover this repo with its own triage, but with **no auto-merge at all** until the owner says
otherwise. It is small (1 open issue, 0 open PRs, no activity since Dec 10), but it is the repo built for outside
contributions ("Submit a template" issues and the import Action), and every merge reaches every Fugue user within hours.

## Purpose

Ready-to-run workflow templates for Fugue, listed under File > Templates and by `fugue template list`. Each Fugue
release bundles this repo at a pinned commit; Fugue also follows `main` on its own (the template feed), so a merged
template reaches users within hours. Also holds the built-in prompt skills (`skills/`) and the curated model
catalog (`models/`).

## Principles (from the repo)

1. **A merge reaches every user within hours. Review it as a release.** An edit to a template people use is tested as
   carefully as a new one.
2. **Ids are permanent.** Renaming or deleting a folder removes the template for everyone.
3. **A maintainer looks at each template**, and a person reads each submission PR before it is merged
   (CONTRIBUTING). A human look checks: does it run as described, are models and licences honest, are samples fine to
   publish, is the id one we want to keep.
4. **Community templates use built-in nodes only**, no packs. Packs are added only by the maintainer.
5. **No model files** in the repo; models are named by hash with a pinned https source and size. Licence limits are
   stated in the description.
6. **The owner approves every model catalog change**; only publishers on `models/publishers.json` may host a version.
7. Only a maintainer changes `skills/`.
8. Outside PRs that touch `.github/` or `bin/` are closed, not reviewed for merge. Do not add `CLAUDE.md`,
   `.claude/` or `.mcp.json` at the root.
9. Previews and samples have strict size and format rules; no photos of other people without consent.

## What triage found

- 1 open issue (#65 curated model catalog), 0 open PRs. All PRs and issues are by bmaltais.
- CI: `Check` (Template shape, Fugue reads every template), `Verify templates` (the harness: headless runs with
  stand-ins plus golden pictures), `Import a submitted template`.
- **`Verify templates` has failed on `main` since Dec 10** (last push Dec 10, 7:26 PM ET): the two Ideogram 4.6
  templates use nodes the pinned Fugue lacks (`unknown_node_type`), and 6 pictures need a person's look.
- The harness itself says nothing judges whether a description is true, a licence is right, or a sample is fine to
  publish (IMPOSSIBLE.md).
- `main` is **not protected**.

## Safe to auto-merge

**None for now.** The repo's own rules ask for a human look on every template change, and the verification harness
is red on `main`. **[guess: the owner may later allow docs-only typo fixes in README/CONTRIBUTING once verify is
green again.]**

Triage may still comment and label.

## Always escalate to the maintainer

- Every PR: new or changed templates, layout edits, golden updates, model pins, catalog or publisher changes,
  `skills/`, `categories.json`, packs, CI, `bin/`, licence.
- Every "Submit a template" issue. Triage **never adds the `import` label**, because that label is the only gate
  before the Action runs on a stranger's zip.
- Anything unclear.

## Issues

Comment and label only. Never close.
