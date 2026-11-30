# 3D View (Fugue pack)

The node **3D View** shows a picture from another camera position. VGGT (ONNX, in this pack's own Python
environment, no PyTorch) finds the depth and the camera of the picture; the camera moves around the depth of the
picture's centre by **Azimuth** (positive: to the camera's own right, as in Camera Move), **Elevation** (positive: the
camera rises) and **Distance** (1 is the original, less is closer); the points are drawn with a z-buffer. What the move
uncovers is **black** (or, with **Blank areas** set to `smooth`, filled with the colours around it by a push-pull pyramid and faded to black with the distance, after the owner's renderer; the LoRA was trained on black), and the `mask` output marks it either way (white, grown a few pixels). Both outputs have the picture's size
(at most 1 megapixel). The 3D of the last picture is kept (keyed by its hash), so moving a slider does not run VGGT again,
and VGGT's GPU memory is freed after each run. The `3d-view` template fills the black parts with Qwen-Image-Edit.

Sliders only in this version: dragging the view to orbit on the node face needs a core widget.

## Licences (checked 2026-11-30)

| What | Licence |
| --- | --- |
| This pack | MIT |
| VGGT code and **weights** (`facebook/VGGT-1B`; the ONNX export is `akretz/VGGT-1B-onnx`) | **CC-BY-NC-4.0, non-commercial** |
| ONNX Runtime, NumPy, Pillow | MIT, BSD-3-Clause, MIT-CMU |

The catalog entries say `commercial: false`, so the picker's question names it before anything downloads. The model is
two files (`vggt_fp16.onnx`, `vggt_fp16.onnx_data`, 2.4 GB), pinned to a commit, two catalog entries; download both, then pick
either (a catalog entry cannot yet bring a companion file). Needs about 4.4 GB of GPU memory and 0.15 s a picture.

## Develop

```sh
uv sync --extra cuda                         # or --extra cpu; with the dev group: onnx, pytest
uv run pytest                                # 17 tests, a stand-in model, no network
FUGUE_3D_VIEW_MODEL=$PWD/tests/fixtures/tiny-vggt.onnx fugue node test --no-sandbox .
```

The sandbox passes no environment, so the node test needs `--no-sandbox` to name the stand-in model (the node also reads
`FUGUE_3D_VIEW_MODEL` when its `model` input is empty). `view-3d/onnx_node.py` is the shared file of the ONNX packs.
