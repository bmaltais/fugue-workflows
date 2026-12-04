# What bin/verify-templates cannot check

A `pass` in its table means only what the check does. This is the rest, as of 2026-12-04 (84 templates). `results.json`'s
`known_limits` is the per-run list; keep this page for what no run will say.

## The run uses stand-ins

- **No model runs.** Each model is a few bytes with its hash rewritten in a scratch copy. Nothing is known about output quality,
  memory use, run time, whether the real engine accepts the model pairing or the sampler settings, or whether a model's `source`
  link still gives a file with the named hash (`bin/check` only checks that the link and size are there).
- **The stand-ins accept anything.** The stand-in helper and provider do not validate parameters. A step count, size or seed the
  real engine would refuse passes.
- **Pictures, video, audio and text are blank** (gray, silent, one fixed sentence). A node whose behaviour depends on content
  (masks from color, region choices, text built from an answer) runs on that, not on realistic input.
- **Only the defaults run.** One path through every switch, the file's own values, no app form values, no other toggle setting.
  Pause and Choose are continued automatically.
- **Canvas actions run on an empty white 1024 x 1024 canvas**, not on a picture with a selection, and not through the Canvas
  view's task bar.
- **A Save node's file is only checked to exist and not be empty.**

## Not run at all (skip)

| Templates | Why |
| --- | --- |
| flux2-klein-9b-da-detail, flux2-klein-9b-da-edit-depth, ming-image-02-design-inpaint, pose-from-description-keep-background, remove-background, remove-background-action, select-object, select-subject, select-words | A pack node. Installing and trusting a pack needs a person. Fugue refuses the whole run, so **none** of these templates' nodes run, the ones before the pack node included. |
| edit-picture-fal, quick-sketch-fal, text-to-image-fal | fal.ai bills. The nodes before the service run; it and what follows do not. |
| 3d-view | The stand-in helper makes no point cloud. Only the first node runs. |

## The GPU render

`not run` unless a person passes `--gpu --models DIR --helper PATH`. **A real render through this script has never been done**:
only its "models not here" answer, and a template with no model with the stand-in helper in the real one's place. With `--gpu` it
checks that the run ends and its Save nodes write files, not what is in them. It runs with no network, so nothing is downloaded.

## The picture

- The graph **at rest**: no results, previews or run states on the nodes.
- One look: dark, Compact node face, 50% zoom, left to right, English. The App view, the templates dialog and the preview
  pictures of `template.json` are not drawn or compared.
- Drawn with **no system fonts**, so text in a system monospace font or a script the bundled fonts lack draws as boxes. A person's
  window uses their fonts.
- A golden belongs to **one Fugue and one Qt**. A change to Fugue's own look flags many at once. Determinism was measured on one
  machine (identical pixels, run after run); across machines or Qt versions it is not measured.
- The tolerance (`.goldens/tolerances.json`) lets 0.005% of pixels differ: in a large graph, a change of a character or two can pass.
- Nobody has judged that the first goldens look *right*; they record what the window drew on 2026-12-04.

## Layout

- Measured with the bundled font at its normal width, so every machine answers alike. A **wider system font** can still need more
  room in a person's window than the check asks. With DejaVu Sans (the system-font check, before this change), the frames of
  `ming-image-02-design` (Upscale) and `retro-game-title-screen` (Prepare) were a few pixels short; at 110% width
  `minimax-h3-image-edit` (Models) too.
- A Frame holds the nodes whose middle lies in it (Fugue's spec 4.5). A Frame shrunk past a node's middle drops that node from
  the check instead of reporting it. The picture check shows it.

## The harness itself

- It needs Linux with `unshare --net` for unprivileged users, and refuses to run without it. CI runs it
  (`.github/workflows/verify-templates.yml`, the job "Every template verifies itself") in the same Arch container as the other
  checks, as an ordinary user, with the container's seccomp unconfined so `unshare` is allowed. It builds Fugue at the commit
  `FUGUE_REF` pins, checks the bundled layout font's sha256, and never passes `--gpu`.
- It needs a Fugue with the `test_template_pictures` target and the stand-in helper's `FAKE_HELPER_SIZED`.
- Nothing here judges whether a description is true, a licence is right or a sample picture is fine to publish.
