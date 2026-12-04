#!/usr/bin/env python3
"""A stand-in provider module (Fugue's docs/spec.md 8.8, over stdio) for bin/verify-templates: no inference, no network.

It answers for the capabilities the stand-in helper does not have (a picture, an edit, text, a video, a song) with the
smallest real file of each kind, so that a template's later nodes have something to work on. Pictures take the size asked for.
"""
import json
import struct
import sys
import wave
import zlib

CAPABILITIES = ["image.generate", "image.edit", "text.generate", "video.generate", "audio.generate"]
TEXT = "Stand-in text from bin/verify-templates."


LARGEST = 8192  # no side of a picture is longer, whatever is asked or a hostile file's header says


def png(path, width, height):
    width, height = max(1, min(width, LARGEST)), max(1, min(height, LARGEST))
    def chunk(kind, data):
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))

    rows = (b"\0" + b"\x80\x80\x80" * width) * height
    with open(path, "wb") as f:
        f.write(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0))
                + chunk(b"IDAT", zlib.compress(rows)) + chunk(b"IEND", b""))


def size_of(path):
    try:
        with open(path, "rb") as f:
            head = f.read(24)
        return struct.unpack(">II", head[16:24]) if head.startswith(b"\x89PNG") else None
    except OSError:
        return None


def first_picture(value):
    """The size of the first PNG among the job's inputs."""
    if isinstance(value, dict):
        if isinstance(value.get("path"), str) and size_of(value["path"]):
            return size_of(value["path"])
        value = list(value.values())
    for item in value if isinstance(value, list) else []:
        found = first_picture(item)
        if found:
            return found
    return None


def make(job):
    capability, params, out = job["capability"], job.get("params", {}), job["output_dir"]
    if capability == "text.generate":
        return {"text": TEXT}
    if capability == "audio.generate":
        path = out + "/audio.wav"
        with wave.open(path, "wb") as w:
            w.setnchannels(2)
            w.setsampwidth(2)
            w.setframerate(44100)
            w.writeframes(b"\0" * 44100 * 4)
        return {"audio": {"path": path, "format": "wav"}, "lyrics": params.get("lyrics", "")}
    if capability == "video.generate":
        path = out + "/video.y4m"
        with open(path, "wb") as f:
            f.write(b"YUV4MPEG2 W64 H64 F8:1 Ip A1:1 C420jpeg\n" + (b"FRAME\n" + b"\x80" * (64 * 64 * 3 // 2)) * 8)
        return {"video": {"path": path, "format": "y4m"}}
    given = first_picture(job.get("inputs", {}))
    width = params.get("width") or (given[0] if given else 1024)
    height = params.get("height") or (given[1] if given else 1024)
    png(out + "/image.png", int(width), int(height))
    return {"image": {"path": out + "/image.png", "format": "png"}}


def say(message):
    print(json.dumps(message), flush=True)


def main():
    jobs = {}
    for line in sys.stdin:
        message = json.loads(line)
        op, ident = message.get("op"), message.get("id")
        if op == "describe":
            model = {"name": "stand-in", "title": "Stand-in", "status": "ready",
                     "properties": {"edit": True, "inputs": ["image", "audio", "video"]}}
            say({"id": ident, "protocol": 1, "engine": "stand-in", "shares_filesystem": True,
                 "capabilities": {c: {"models": [model]} for c in CAPABILITIES}})
        elif op == "submit":
            job = str(len(jobs) + 1)
            try:
                jobs[job] = (make(message), None)
            except (OSError, KeyError, ValueError, struct.error) as e:
                jobs[job] = ({}, {"code": "provider_failed", "message": f"stand-in: {e}"})
            say({"id": ident, "job": job})
            error = jobs[job][1]
            say({"op": "status", "job": job, "state": "error" if error else "done", **({"error": error} if error else {})})
        elif op == "result":
            say({"id": ident, "outputs": jobs.get(message.get("job"), ({}, None))[0], "used": {}})
        elif op == "shutdown":
            say({"id": ident})
            return
        else:  # status, cancel
            say({"id": ident, "state": "done"})


if __name__ == "__main__":
    main()
