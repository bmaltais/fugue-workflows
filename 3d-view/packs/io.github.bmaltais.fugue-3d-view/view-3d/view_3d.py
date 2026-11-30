"""3D View: a picture from another camera position, as a Fugue command node.

VGGT (github.com/facebookresearch/vggt, weights CC-BY-NC-4.0; the ONNX export by akretz) gives a depth and
the camera of one picture. The depth is unprojected to a point cloud with VGGT's own intrinsics, the camera
orbits around the depth of the picture's centre, and the points are drawn with a z-buffer (numpy only, no
PyTorch). What the move uncovers stays black; the mask marks it. The render is the one of the spike
`orbit.py` (edge snapping, small-hole fill, crack filter) with VGGT in place of Depth Anything.

Run by run.sh in the pack's own environment (spec 6.8). Persistent: the point cloud of the last picture is
kept (keyed by the picture's hash), so a new angle renders again without running VGGT, and VGGT's session is
freed after each run (the GPU is the edit model's).
"""
import gc
import hashlib
import math
import resource
import sys
from dataclasses import dataclass
from pathlib import Path

import numpy as np
from PIL import Image, ImageFilter

import onnx_node
from onnx_node import NodeError, choose_providers  # noqa: F401  (the tests use these names)

SIDE = 518  # VGGT's input: the longer side, the shorter padded with white to a square
MEGAPIXEL = 1_000_000
EDGE = 0.06  # a depth edge where |grad log depth| (per pixel of the model's grid) exceeds this
SNAP = 1.5  # edge points snap to the near or far depth within this radius (pixels of the model's grid)
MIN_HOLE = 5  # holes narrower than this are cracks, not hidden areas
GROW = 4  # the mask grows by this many px (at 832 x 480)
CRACK = 3  # see-through crack radius
LEVELS = 8  # the push-pull pyramid
SIGMA = 32.0  # pixels at 832 x 480: how far a smooth fill reaches before it fades to black
BLANKS = ("black", "smooth")
REFERENCE = 832 * 480


@dataclass
class Cloud:
    """What VGGT knew of a picture: its depth at the model's size, the camera, the picture at the render size."""

    depth: np.ndarray  # [nh, nw] float32
    fx: float  # pixels of the depth grid
    fy: float
    cx: float
    cy: float
    rgb: np.ndarray  # [h, w, 3] float32 0..1, the render size


def render_size(width: int, height: int) -> tuple[int, int]:
    """The picture's size, shrunk to at most one megapixel keeping the aspect ratio."""
    scale = min(1.0, math.sqrt(MEGAPIXEL / (width * height)))
    return max(8, int(width * scale)), max(8, int(height * scale))


def preprocess(image: Image.Image) -> tuple[np.ndarray, tuple[int, int, int, int]]:
    """VGGT's input [1, 3, 518, 518] (the longer side 518, the other a multiple of 14, padded with white)
    and where the picture lies in it: (top, left, height, width)."""
    if image.mode in ("RGBA", "LA", "PA") or "transparency" in image.info:
        rgba = image.convert("RGBA")
        image = Image.alpha_composite(Image.new("RGBA", rgba.size, (255, 255, 255, 255)), rgba)
    image = image.convert("RGB")
    width, height = image.size
    if width >= height:
        nw, nh = SIDE, max(14, round(height * SIDE / width / 14) * 14)
    else:
        nh, nw = SIDE, max(14, round(width * SIDE / height / 14) * 14)
    array = np.asarray(image.resize((nw, nh), Image.BICUBIC), np.float32).transpose(2, 0, 1) / 255.0
    top, left = (SIDE - nh) // 2, (SIDE - nw) // 2
    canvas = np.ones((3, SIDE, SIDE), np.float32)
    canvas[:, top:top + nh, left:left + nw] = array
    return canvas[None], (top, left, nh, nw)


def camera_of(pose_enc: np.ndarray) -> tuple[float, float]:
    """(fx, fy) in pixels of the 518 x 518 input, from the pose encoding [T(3), quaternion(4), fov_h, fov_w]."""
    encoding = np.asarray(pose_enc, np.float32).reshape(-1)
    fov_h, fov_w = float(encoding[7]), float(encoding[8])
    return (SIDE / 2) / math.tan(fov_w / 2), (SIDE / 2) / math.tan(fov_h / 2)


def read_image(path: str) -> Image.Image:
    image = Image.open(path)
    image.load()
    if image.mode in ("RGBA", "LA", "PA") or "transparency" in image.info:
        rgba = image.convert("RGBA")
        image = Image.alpha_composite(Image.new("RGBA", rgba.size, (255, 255, 255, 255)), rgba)
    return image.convert("RGB")


def build_cloud(session, image: Image.Image) -> Cloud:
    tensor, (top, left, nh, nw) = preprocess(image)
    names = [output.name for output in session.get_outputs()]
    meta = session.get_inputs()[0]
    outputs = dict(zip(names, session.run(None, {meta.name: tensor})))
    if "depth" not in outputs or "pose_enc" not in outputs:
        raise NodeError("model_invalid", f"This model is not a VGGT export (its outputs are {', '.join(names)}).")
    depth = np.asarray(outputs["depth"], np.float32).reshape(SIDE, SIDE)[top:top + nh, left:left + nw]
    fx, fy = camera_of(outputs["pose_enc"])
    width, height = render_size(*image.size)
    rgb = np.asarray(image.resize((width, height), Image.LANCZOS), np.float32) / 255.0
    depth = np.clip(np.nan_to_num(depth, nan=1.0, posinf=1.0, neginf=1.0), 1e-3, None)
    return Cloud(np.ascontiguousarray(depth), fx, fy, SIDE / 2 - left, SIDE / 2 - top, rgb)


def morph(mask: np.ndarray, size: int, op: str) -> np.ndarray:
    """Binary min/max filter of a bool mask with a size x size square."""
    if size <= 1:
        return mask
    image = Image.fromarray(mask.astype(np.uint8) * 255)
    image = image.filter(ImageFilter.MinFilter(size) if op == "erode" else ImageFilter.MaxFilter(size))
    return np.asarray(image) > 127


def fill_from_neighbours(frame: np.ndarray, todo: np.ndarray) -> np.ndarray:
    """Fill the pixels in `todo` with the mean of their known 8-neighbours, ring by ring."""
    frame, todo = frame.copy(), todo.copy()
    h, w = todo.shape
    for _ in range(16):
        if not todo.any():
            break
        known = ~todo
        acc = np.zeros_like(frame)
        count = np.zeros((h, w), np.float32)
        padded = np.pad(frame * known[..., None], ((1, 1), (1, 1), (0, 0)))
        known_padded = np.pad(known.astype(np.float32), 1)
        for dy in (-1, 0, 1):
            for dx in (-1, 0, 1):
                if dy or dx:
                    acc += padded[1 + dy:1 + dy + h, 1 + dx:1 + dx + w]
                    count += known_padded[1 + dy:1 + dy + h, 1 + dx:1 + dx + w]
        ready = todo & (count > 0)
        frame[ready] = acc[ready] / count[ready][:, None]
        todo &= ~ready
    return frame


def rotation(azimuth: float, elevation: float) -> np.ndarray:
    """Camera-to-world rotation. Positive azimuth swings the camera to its own right (+x), positive
    elevation raises it (y is down), looking at the pivot."""
    yaw, pitch = -math.radians(azimuth), math.radians(elevation)
    ry = np.array([[math.cos(yaw), 0, math.sin(yaw)], [0, 1, 0], [-math.sin(yaw), 0, math.cos(yaw)]])
    rx = np.array([[1, 0, 0], [0, math.cos(pitch), math.sin(pitch)], [0, -math.sin(pitch), math.cos(pitch)]])
    return ry @ rx


def halve(array: np.ndarray) -> np.ndarray:
    """The sum of each 2 x 2 block of [h, w, c] (the size padded to even with zeros)."""
    h, w = array.shape[:2]
    padded = np.pad(array, ((0, h % 2), (0, w % 2), (0, 0)))
    return padded[0::2, 0::2] + padded[1::2, 0::2] + padded[0::2, 1::2] + padded[1::2, 1::2]


def upsample(array: np.ndarray, shape: tuple[int, int]) -> np.ndarray:
    """[h, w, c] float32 to `shape` (height, width), bilinear."""
    channels = [np.asarray(Image.fromarray(np.ascontiguousarray(array[..., c]), "F").resize((shape[1], shape[0]), Image.BILINEAR))
                for c in range(array.shape[2])]
    return np.stack(channels, -1)


def push_pull(frame: np.ndarray, valid: np.ndarray) -> np.ndarray:
    """Fills the blank pixels from a pyramid of the valid colours (the owner's renderer, shaders push_color and
    pull_color): push averages the valid pixels of each 2 x 2 block up to LEVELS levels, pull goes back down and
    fills a level's gaps from the coarser level. Valid pixels keep their colour. Nothing valid anywhere stays black."""
    levels = [(frame * valid[..., None], valid[..., None].astype(np.float32))]  # (colour * weight, weight)
    for _ in range(LEVELS - 1):
        colour, weight = levels[-1]
        if min(weight.shape[:2]) < 2:
            break
        total = halve(weight)
        levels.append((halve(colour) / np.maximum(total, 1e-6) * np.minimum(total, 1.0), np.minimum(total, 1.0)))
        # the pushed colour is the weighted mean, and its weight is capped at 1
    colour, weight = levels[-1]
    pulled, pulled_weight = colour / np.maximum(weight, 1e-6), weight  # the mean colour of the coarsest level
    for colour, weight in reversed(levels[:-1]):
        shape = weight.shape[:2]
        under = upsample(np.concatenate([pulled, pulled_weight], -1), shape)
        under_colour, under_weight = under[..., :3], under[..., 3:]
        total = weight + (1 - weight) * under_weight
        mixed = (colour + under_colour * under_weight * (1 - weight)) / np.maximum(total, 1e-6)
        pulled, pulled_weight = mixed, total
    return pulled


def distance_to(valid: np.ndarray) -> np.ndarray:
    """Distance in pixels from each pixel to the nearest valid one: exact, on a quarter-size grid, then upsampled."""
    h, w = valid.shape
    block = 4
    small = np.pad(valid, ((0, -h % block), (0, -w % block)))
    small = small.reshape(small.shape[0] // block, block, small.shape[1] // block, block).any(axis=(1, 3))
    if not small.any():
        return np.full((h, w), 1e4, np.float32)
    squared = np.where(small, 0.0, 1e9).astype(np.float32)
    for axis in (0, 1):  # an exact distance transform, one axis and then the other
        moved = np.moveaxis(squared, axis, 0)
        n = moved.shape[0]
        offsets = (np.arange(n)[:, None] - np.arange(n)[None, :]).astype(np.float32) ** 2  # [n, n]
        moved = (moved[None, :, :] + offsets[:, :, None]).min(axis=1)  # [n, rest]
        squared = np.moveaxis(moved, 0, axis)
    coarse = np.sqrt(squared)[..., None] * block
    return upsample(coarse, (h, w))[..., 0]


def smooth_fill(frame: np.ndarray, mask: np.ndarray, scale: float) -> np.ndarray:
    """The blank pixels (`mask`) filled by push_pull and faded to black with the distance to the nearest valid
    pixel, exp(-(d / sigma)^2) (the owner's jfa_distance_mask.frag): near the picture the fill is the
    colours around it, far from it black."""
    valid = ~mask
    if not valid.any():
        return frame
    filled = push_pull(frame, valid.astype(np.float32))
    fade = np.exp(-((distance_to(valid) / (SIGMA * scale)) ** 2))[..., None]
    return np.where(mask[..., None], filled * fade, frame)


def render(cloud: Cloud, azimuth: float, elevation: float, distance: float,
           blanks: str = "black") -> tuple[np.ndarray, np.ndarray]:
    """The view as float RGB [h, w, 3] and the hidden part as a bool mask [h, w]. The hidden part is black, or with
    `blanks` "smooth" filled with the colours around it, fading to black."""
    rgb = cloud.rgb
    h, w = rgb.shape[:2]
    if azimuth == 0 and elevation == 0 and distance == 1:
        return rgb.copy(), np.zeros((h, w), bool)
    scale = math.sqrt(w * h / REFERENCE)  # the render's constants are in pixels of 832 x 480
    nh, nw = cloud.depth.shape
    depth = np.asarray(Image.fromarray(cloud.depth, "F").resize((w, h), Image.BILINEAR), np.float32)
    fx, fy = cloud.fx * w / nw, cloud.fy * h / nh
    cx, cy = cloud.cx * w / nw - 0.5, cloud.cy * h / nh - 0.5
    v, u = np.mgrid[0:h, 0:w].astype(np.float32)

    # Depth edges: the depth is blended over a few pixels, which would smear "flying" points across the
    # holes. Snap each edge point to the nearer of its neighbourhood's near and far depth, so it travels
    # with the foreground or the background and nothing is dropped.
    log_depth = np.log(depth)
    gy, gx = np.gradient(log_depth)
    edge = np.hypot(gx, gy) * (w / nw) >= EDGE  # the gradient per pixel of the model's grid
    snap = max(1, round(SNAP * w / nw))  # about 1.5 pixels of the model's grid
    size = 2 * snap + 1
    window = np.lib.stride_tricks.sliding_window_view(np.pad(log_depth, snap, mode="edge"), (size, size))
    low, high = window.min(axis=(2, 3)), window.max(axis=(2, 3))
    snapped = np.where(log_depth - low < high - log_depth, low, high)
    z_all = np.exp(np.where(edge, snapped, log_depth))

    pivot_z = float(np.median(z_all[int(h * 0.4):int(h * 0.6), int(w * 0.4):int(w * 0.6)]))
    pivot = np.array([0.0, 0.0, pivot_z])
    rot = rotation(azimuth, elevation)
    camera = pivot + rot @ (-pivot * distance)

    points = np.stack([(u.ravel() - cx) / fx * z_all.ravel(), (v.ravel() - cy) / fy * z_all.ravel(), z_all.ravel()], 1)
    colours = rgb.reshape(-1, 3)
    cam_points = (points - camera) @ rot  # world -> camera: R^T (X - C)
    zc = cam_points[:, 2]
    ok = zc > 0.02 * pivot_z
    pu = cam_points[ok, 0] / zc[ok] * fx + cx
    pv = cam_points[ok, 1] / zc[ok] * fy + cy
    zz, cc = zc[ok], colours[ok]
    order = np.argsort(-zz)  # far first, near written last
    pu, pv, zz, cc = pu[order], pv[order], zz[order], cc[order]

    frame = np.zeros((h, w, 3), np.float32)
    zbuf = np.full((h, w), np.inf, np.float32)
    for du in (0, 1):  # 2x2 splats close the one-pixel cracks a forward warp leaves when it magnifies
        for dv in (0, 1):
            iu = np.floor(pu).astype(np.int64) + du
            iv = np.floor(pv).astype(np.int64) + dv
            inside = (iu >= 0) & (iu < w) & (iv >= 0) & (iv < h)
            iu, iv, zo, co = iu[inside], iv[inside], zz[inside], cc[inside]
            nearer = zo < zbuf[iv, iu]
            zbuf[iv[nearer], iu[nearer]] = zo[nearer]  # duplicates resolve to the last write: the nearest
            frame[iv[nearer], iu[nearer]] = co[nearer]

    # See-through cracks: a pixel with nearer pixels on two opposite sides within CRACK px is a surface seen
    # at a grazing angle that stretched past the splats (farther points show through it): drop it.
    padded = np.pad(zbuf, CRACK, constant_values=np.inf)
    crack = np.zeros((h, w), bool)
    for dy, dx in ((0, 1), (1, 0), (1, 1), (1, -1)):
        near_a = np.zeros((h, w), bool)
        near_b = np.zeros((h, w), bool)
        for r in range(1, CRACK + 1):
            sa = padded[CRACK + dy * r:CRACK + dy * r + h, CRACK + dx * r:CRACK + dx * r + w]
            sb = padded[CRACK - dy * r:CRACK - dy * r + h, CRACK - dx * r:CRACK - dx * r + w]
            near_a |= sa * 1.1 < zbuf
            near_b |= sb * 1.1 < zbuf
        crack |= near_a & near_b
    zbuf[crack & np.isfinite(zbuf)] = np.inf

    raw = ~np.isfinite(zbuf)
    min_hole = round(MIN_HOLE * scale) | 1  # the filters take an odd size
    big = morph(morph(raw, min_hole, "erode"), min_hole, "dilate") & raw
    frame = fill_from_neighbours(frame, raw & ~big)
    mask = morph(big, 2 * round(GROW * scale) + 1, "dilate")
    frame[mask] = 0.0
    if blanks == "smooth":
        frame = smooth_fill(frame, mask, scale)
    return frame, mask


def array_image(frame: np.ndarray) -> Image.Image:
    return Image.fromarray(np.rint(np.clip(frame, 0, 1) * 255).astype(np.uint8), "RGB")


def model_path(inputs: dict) -> Path:
    path = onnx_node.model_path(inputs, "FUGUE_3D_VIEW_MODEL",
                                "No VGGT model. Pick one in Model (the picker offers the download of this "
                                "pack, in two parts) or put vggt_fp16.onnx and vggt_fp16.onnx_data in the vggt models folder.")
    if path.suffix == ".onnx_data":  # the weights file picked: the graph lies beside it
        path = path.with_suffix(".onnx")
        if not path.is_file():
            raise NodeError("model_missing", f"{path.name} (part 1 of the model) is missing beside its weights. Download it too.")
    return path


def external_data_missing(path: Path) -> str | None:
    """The weights file a small graph names, when it is not beside it (a name in the graph's bytes)."""
    if path.stat().st_size > 100_000_000:  # the weights are inside
        return None
    name = path.name + "_data"
    if name.encode() in path.read_bytes() and not (path.parent / name).is_file():
        return name
    return None


class Runner:
    """Keeps the point cloud of the last picture, and VGGT's session only while it runs."""

    def __init__(self):
        self.key = None
        self.cloud = None

    def cloud_for(self, path: Path, device: str, image_path: str, say) -> Cloud:
        digest = hashlib.sha1(Path(image_path).read_bytes()).hexdigest()
        key = (digest, str(path), path.stat().st_mtime_ns)
        if key == self.key and self.cloud is not None:
            return self.cloud
        self.key = self.cloud = None
        missing = external_data_missing(path)
        if missing:
            raise NodeError("model_missing", f"{missing} (part 2 of the model) is not beside {path.name}. Download it from the model picker too.")
        say(0.1, "loading VGGT")
        session = onnx_node.open_session(str(path), device, path.name)
        try:
            say(0.4, "finding the 3D of the picture")
            self.cloud = build_cloud(session, read_image(image_path))
        finally:
            del session
            gc.collect()  # the GPU is the edit model's
        self.key = key
        return self.cloud

    def run(self, request: dict, say) -> dict:
        inputs = request["inputs"]
        work = Path(request["work_dir"])
        path = model_path(inputs)
        image_path = inputs["image"]["path"]
        cloud = self.cloud_for(path, inputs.get("device", "auto"), image_path, say)
        say(0.8, "drawing the view")
        frame, mask = render(cloud, float(inputs.get("azimuth", 0)), float(inputs.get("elevation", 0)),
                             float(inputs.get("distance", 1)), inputs.get("blank_areas", "black"))
        work.mkdir(parents=True, exist_ok=True)
        array_image(frame).save(work / "view.png")
        Image.fromarray(mask.astype(np.uint8) * 255, "L").save(work / "mask.png")
        return {"view": {"path": "view.png"}, "mask": {"path": "mask.png"},
                "_stats": {"peak_memory_mb": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss // 1024}}


def serve(stdin, stdout, persistent: bool) -> int:
    return onnx_node.serve(stdin, stdout, persistent, Runner())


def main() -> int:
    return serve(sys.stdin, sys.stdout, onnx_node.node_is_persistent())


if __name__ == "__main__":
    sys.exit(main())
