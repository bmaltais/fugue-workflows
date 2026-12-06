# Contributing a template

You made a workflow in [Fugue](https://github.com/bmaltais/fugue) that others could use. Here is how to add it.
You do not need git for the first way.

A merged template reaches every Fugue user within hours (see the README), so a maintainer looks at each one.

## Way 1: no git, an issue

1. In Fugue, open your workflow. Run it once, so the package gets a picture of the result.
2. File > Export for sharing…. Fugue writes a `.fuguepack` file with your workflow and its sample pictures.
   No model is in it.
3. GitHub does not take `.fuguepack` files on an issue, but the file is a zip. Rename it to `my-template.zip`
   (or zip it) and it attaches fine.
4. Open a [Submit a template](../../issues/new?template=submit-template.yml) issue. Drag the zip in. Fill in the
   title, a description, the category, and the models it uses with a link to each. Drag in a preview picture too
   (PNG or JPEG), if the package has none.
5. A maintainer adds the `import` label. An Action (`.github/workflows/import-submission.yml`) downloads your zip, runs
   `bin/import-fuguepack` and `bin/check-all`, asks a model for an advisory review (when the repo has a key for it) and opens
   the pull request, or comments here with what to change. A person reads the pull request before it is merged. You can comment there.

## Way 2: a pull request

1. Fork this repo and clone it.
2. Start the folder, one of two ways:
   - From a package you exported: `bin/import-fuguepack my-template.fuguepack my-id --category edit --author <your GitHub login>`
   - From a workflow you saved: `bin/new-template my-id --from my.fugue --category edit`
     (without `--from` you get an empty folder to fill)

   `--author` marks it as a community template (below); `--issue <number>` is optional. `new-template` takes the same two flags.

   Both copy the pictures your Load nodes use into `my-id/inputs/` and point the nodes at `inputs/<name>`. They
   print what is still missing.
3. Open `my-id/template.json` and fill in what says `TODO`.
4. Add a preview (below).
5. Run `bin/check-all`. Without a Fugue binary it runs the shape check only. With one it runs everything CI runs:
   `bin/check-all path/to/fugue` (also read from `$FUGUE`, `fugue` on your PATH, or `../fugue/build/fugue`).
   CI checks against Fugue's `main` branch. An installed Fugue that is older may not list a template that uses a
   newer node: build Fugue from `main`, or let CI judge.
6. Push and open a pull request. CI runs the same checks.

## The rules

### Id and folder

The folder name is the id: lowercase letters, digits and dashes (`flux2-klein-9b-edit`). Name it for what it does.
**An id is permanent once merged.** Renaming a folder deletes the old template for everyone, so pick well.

### The files

```
my-id/template.json    title, description, category, tags (and optional app, preview, poster, source)
my-id/workflow.fugue   the workflow
my-id/preview.webp     what it makes (.png or .jpg also work)
my-id/inputs/          sample pictures, audio or video that its Load nodes name as inputs/<name>
my-id/skills/<name>/   a skill its Prompt Skill nodes name by <name> alone: SKILL.md, references/, LICENSE (optional)
my-id/packs/<pack id>/ a pack it needs, copied in (optional)
```

`template.json`:

- `title`: short, what a person looks for.
- `description`: what it makes, what it needs, in two sentences. Name a model licence restriction here (below).
- `category`: one id from `categories.json`: `image`, `edit`, `canvas`, `video`, `audio`, `upscale`, `text`.
- `tags`: a few words, a list of text.
- `source` (optional): where the workflow comes from, when it is not all yours:
  `{"name": "...", "author": "...", "url": "https://...", "note": "..."}`. Each field is optional. The card says "Based on
  name by author" and links to the `url`.

### Community templates

A template that comes from a contributor is marked in `template.json`:
`"community": {"author": "<GitHub login or name>", "issue": 12}` (`issue` is optional). `bin/import-fuguepack` writes it. In Fugue the card shows a
"Community · by <author>" badge (Fugue is still to show it; the file is already read and ignored without a warning).
What it means:

- It may use **built-in Fugue nodes only**: no pack, no `packs/` folder. Packs run code on every user's machine, so
  a template with a pack is added only by the maintainer, as the maintainer's own, with `bin/import-fuguepack --own-with-packs`
  (which marks nothing as community).
- `bin/check` fails a community template that has a pack node or a `packs/` folder. With a Fugue binary
  (`bin/check-all`) a node is built in when `fugue node list` lists it, or the workflow defines it as an embedded group;
  without a binary only the `fugue/` prefix is checked.
- `author` is plain text, `issue` (optional) a positive number.
- No `requires.packs`. Each model's `source` is `https://huggingface.co/<owner>/<repo>/resolve/<40-hex commit>/<path>` and the file
  is a `.safetensors` or a `.gguf`.
- A Save node's `name` and `folder` hold no `..` and do not start with `/`, `\` or `~` (Fugue refuses a `..` in a name, and a
  relative folder that leads out of the output folder, itself; an absolute folder is allowed there only by the write roots).
- A pull request from someone without write access (CI: `bin/check-pr-scope`) may only add a community template whose `author` is
  the pull request's author, or change one that already is theirs (same author at the base). Anything else, a deletion and a change
  outside the template folders included, is a maintainer's. CI judges it with the base branch's copy of the scripts, not the pull
  request's own.

### Preview

- `preview.webp` (or `.png` or `.jpg`), at most **300 KB**, about 768 px wide. It shows what the template makes.
- To make one from your own result picture: `cwebp -resize 768 0 -q 80 result.png -o my-id/preview.webp`
  (`cwebp` is part of libwebp and reads only PNG, JPEG, TIFF and WebP), or use any image tool that writes WebP.
- Maintainers: `bin/import-fuguepack` copies a package's preview only when its first bytes say PNG, JPEG or WebP and it is at
  most 300 KB. It never converts or decodes a picture. **Do not convert a stranger's file with ImageMagick**: its formats
  (MVG, SVG, EPS) can read files from your machine into the picture. Ask the contributor for a smaller PNG, or make a
  preview yourself by running the workflow.
- A moving preview is optional: `preview.webm` (VP9, no audio, 640x640, a 3 to 4 second loop, at most 600 KB) with
  `"preview": "preview.webm"` and a `"poster": "poster.png"` in `template.json`. Keep the still preview as well.

### Sample inputs

- Each file in `inputs/` is at most **600 KB**. Small JPEGs are best. Pictures must be real PNG, JPEG or WebP files, at most
  4096 x 4096 (and 16 megapixels), named by what they are (`.png` for a PNG): `bin/check` reads their structure (it never decodes them) and
  the import scripts copy only files that pass. A PNG has image data and only the usual chunks (text, gamma, colour profile, size,
  time, background, transparency; no private chunks, no APNG), a JPEG ends at its first end marker (at most 64 scans), a WebP is a plain VP8, VP8L or
  VP8X file with at most 64 frames (64 megapixels in all). Every file under `inputs/` (sub-folders too) is a picture, a known audio or video kind
  by its bytes, or a `.cube` colour table (ASCII, at most 2 MB), named by what it is; no GIF, SVG or unknown kind.
  A **community** template's samples are pictures only: a maintainer adds audio, video or a `.cube` by hand. No local paths in the workflow: a Load node names `inputs/<name>`.
- Make them with Fugue, or use a picture you have the right to share. No photos of other people without their
  consent, and no private pictures.
- A skill is text a language model reads: `SKILL.md` with a frontmatter `name` and `description`, `references/`
  text files, and `LICENSE`/`NOTICE` files (carried, not read). At most 128 KB and 32 files; nothing in it runs. Give
  the licence of text you did not write. A community template carries none: a maintainer adds one by hand.
- If a node has a painted mask, its file goes in `inputs/` too (an 8-bit gray PNG, white is redrawn).

### Models

No model file goes in this repo. The workflow names each model by hash, and `requires.models` in `workflow.fugue`
gives each one a **`source`** (an https link to the file, which must have exactly that hash) and a **`size`** (bytes).
Fugue offers to download a missing model and keeps it only when the hash matches. `bin/check` fails on any model without both.

For a Hugging Face file, use the `resolve` link and read both values from the headers:

```
curl -sI https://huggingface.co/<owner>/<repo>/resolve/<commit>/<file>
```

`x-linked-size` is the size, and `x-linked-etag` is the sha256 (it must match the hash in the workflow).
Link to a commit (`resolve/<40-hex commit>/...`), not `main`, so the file cannot change under the hash.

**Licences.** Read the model's licence. If it limits use (non-commercial, research only, a gated download), say so in
the `description`. Do not add a template for a model you may not point people to.

### The built-in skills (`skills/`)

`skills/<name>/` is a skill every Fugue offers any workflow's Prompt Skill node, templates' too: `SKILL.md` (frontmatter
`name`, the folder's own, and `description`), an optional `references/` of text files, and `LICENSE*`/`NOTICE*` files; UTF-8
text only, at most 128 KB and 32 files of `SKILL.md` and `references/`. It ships with Fugue and reaches people through the
template feed, so a change here changes what their nodes write: keep a name's meaning, and add a new name for another job.
Only a maintainer changes `skills/`. `bin/check` checks it; it is not a template, and an older Fugue ignores the folder.

### The model catalog (`models/`)

`models/<family-id>.json` lists the **tested versions** of one model family (bf16, fp8, Q8_0, ...) that Fugue's version picker offers,
for example `models/flux2-klein-4b.json`. It reaches people through the template feed like a template does. The file name is the
family's id and the family must be the one Fugue's table names for it (`FLUX.2 Klein 4B`). Each version has a `label`, the `name` it is saved
under, a `url` pinned to a Hugging Face commit (`https://huggingface.co/<org>/<repo>/resolve/<40-hex commit>/<file>`, plain parts only: no `.` or `..`, however written; its last part is the `name`), its `sha256` and `size`
(Hugging Face's own record of that file at that commit: its API shows both, so nothing is downloaded), optionally `memory_mb` (MiB it needs, at least the file's own size in MiB; it
replaces Fugue's size-and-a-fifth guess), optionally `companion` (the id of a catalog entry whose file the model reads from beside it, such as a tokenizer: Get ready lists it with the model), a **`license`** (required: the model's licence as its model card names it, an SPDX id such as
`Apache-2.0`, shown before the download; optionally `license_url`, `commercial: false` when it forbids commercial use, `attribution: true`
when it asks for credit, as Fugue's own catalogs write them; a re-publication such as a GGUF carries the original model's licence), and `tested` (`{"date": "YYYY-MM-DD", "nodes": [...]}`: the nodes it ran through once).

- Only a publisher on `models/publishers.json` may host a version: the model's own author, or a known re-publisher. Adding one is its own
  reviewed change, with a line saying why.
- A version is listed only once it is tested. A draft pull request may carry versions with `"tested": {}`; `bin/check-models --draft` accepts them
  and CI passes `--draft` to a draft pull request only.
- A template's model of a family that has a catalog must be one of its versions (same hash, name, size and source).
- A file is at most 256 KB and lists at most 64 versions; sizes are whole numbers.
- One judge: `fugue model check-catalog models --templates .` is Fugue's own reading of the folder (the family its table gives, the limits above,
  the templates' models against the catalog): what a person's Fugue accepts. CI runs it on every pull request, and you can run it with the
  `fugue` you built. `bin/check-models` checks the shape in its own words, the publishers and Hugging Face's record, with `--offline` skipping
  Hugging Face (CI asks it only when `models/` changes, and weekly). `bin/test-check-models` tests the check itself.
- The owner approves every catalog change: Fugue downloads these files onto people's machines and pods. A pull request from someone without
  write access to `models/` is refused by the scope check.

### Packs

A template that needs a pack carries a copy as `my-id/packs/<pack id>/` (the pack folder without its tests), so
Fugue can offer to install it. Keep `requires.packs` in the workflow at the same version. Nothing of the pack runs
before the person says Install and Trust. A `.fugueapp` export carries its packs. `bin/import-fuguepack` refuses a package with packs unless a maintainer passes
`--own-with-packs`, then lists every file so it can be read before the pack is published. Otherwise copy
the pack folder from its repo or from `examples/packs/` in the fugue repo.

### Apps and canvas actions

If `workflow.fugue` has an `app` block, the template is also an app: Fugue shows a simple form with a Run button.
`template.json` must then say `"app": true` (the import scripts add it), and each picture input needs a sample in `inputs/`.
`bin/check-apps` checks this. A top-level `action` block makes it a canvas action; use category `canvas`.
Both are described in the README. Start from `edit-keep-the-rest` (app) or `generative-fill` (canvas action).

### Every template, with no person at a window (maintainers)

`bin/verify-templates <fugue build folder>` runs `bin/check-all`'s template checks (not the tests of the scripts themselves), then runs each template headless with stand-in
models and providers (no GPU, no network), and draws its graph in the real window to compare with its golden in `.goldens/`.
Build first, in the fugue repo: `bin/build fugue fake_fugue_helper test_template_pictures`. It prints one row a template and writes
`.verify/results.json` (`known_limits` says what was not checked, for a release note). A picture that changed or is new is yours to
look at, in `.verify/pictures/`; then `--update-goldens <id>`. A new template needs its golden. What it cannot check is in
[IMPOSSIBLE.md](IMPOSSIBLE.md).

CI runs the same script on every push to main, and on a pull request when a compiler cache exists
(`.github/workflows/verify-templates.yml`). A cache for the pinned Fugue commit is preferred; if that pin was just
bumped, an older pin's cache is used as a fallback so the pull request still runs. A pull request never saves the cache,
so with no cache at all its run skips the build and the verify and says so: the cold build of Fugue would take about
20 minutes for nothing that is kept. It builds Fugue
at the commit `FUGUE_REF` pins there, so a golden is compared with the Fugue that drew it. A changed or new picture fails the job:
look at it in the `verify-templates` artifact of the run. To move to a newer Fugue, bump `FUGUE_REF` (and
`FUGUE_LAYOUT_FONT_SHA256` if the bundled layout font changed) and update the goldens that changed.

### Licence of your contribution

This repo is MIT (see `LICENSE`). By opening an issue or a pull request you agree that what you send is yours to share
and is released under it. If part of it comes from someone else, name them in `source` and say which licence applies.

### What review checks

- The import Action's pull request does not start CI (GitHub does not run workflows for a pull request made with the workflow's
  token); its `import` job ran `bin/check-all` and put the report in the pull request.
- CI: `bin/check-all` against Fugue's main branch. It runs `bin/check` (shape, sizes, models have a source and size),
  `fugue template list` (no warnings), `fugue validate` on every workflow, and every app block.
- A human look, because a merge reaches every user: does it run as described, are the models and licences honest,
  are the samples fine to publish, is the id one we want to keep for good.

### For maintainers: the import label

Adding the `import` label to a submission issue runs the Action. Before you add it, read the issue and open the zip yourself if
anything looks odd: the label is the only gate. The pull request records the zip's size and **sha256**; on the pull request, download
the attachment again from the issue and compare, because a contributor can edit the issue and swap the file after the Action ran.
Do not add `CLAUDE.md`, `.claude/` or `.mcp.json` to the repo root: the review job refuses to run with them, and an outside pull request that adds them fails the scope check. A pull request from outside that touches `.github/` or `bin/` is closed, not reviewed for merge (a fork can edit `check.yml` and show a false green).
The AI review is advisory and is dropped if it holds anything key-like. If the label is added again, the Action pushes a new branch
(`submission/<issue>-<id>-2`) and opens a new pull request; it never overwrites a branch.
