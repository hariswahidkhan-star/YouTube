"""Turns a script, voice and pictures into a 1080x1920 video."""
import os
import subprocess
from concurrent.futures import ProcessPoolExecutor
from functools import lru_cache
from multiprocessing import get_context
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

from .media import RATE

W, H, FPS = 1080, 1920, 30
IW, IH = 1152, 2016
CAP_Y, CAP_H = 1130, 420   # above YouTube's own title and buttons
FONT = str(Path(__file__).parent / "assets/Baloo2_800ExtraBold.ttf")


def build_timeline(script, audio):
    """Caption times are shared out by length inside each spoken line."""
    t, out = .1, []
    for n, (line, a) in enumerate(zip(script.lines, audio)):
        d, x = len(a) / RATE, t
        size = [len(c) + 2 for c in line.captions]
        caps = []
        for c, k in zip(line.captions, size):
            caps.append((x, x + d * k / sum(size), c))
            x = caps[-1][1]
        out.append({"start": t, "audio": a, "captions": caps,
                    "shots": [(caps[s.caption_index][0], s.image_prompt) for s in line.shots]})
        t += d + (.25 if n < len(script.lines) - 1 else .5)
    return out, t


def _wrap(text, font, width):
    rows, row = [], ""
    for w in text.split():
        if row and font.getlength(f"{row} {w}") > width:
            rows.append(row)
            row = w
        else:
            row = f"{row} {w}".strip()
    return rows + [row]


STYLE = {"accent": "#FFD60A", "captions": "low", "upper": False, "dust": True}    # a channel's own look overrides these


def caption_image(text, accent="#FFD60A"):
    size = 118
    while True:
        font = ImageFont.truetype(FONT, size)
        rows = _wrap(text, font, 920)
        if (len(rows) <= 2 and max(font.getlength(r) for r in rows) <= 960) or size < 60:
            break
        size -= 6
    im = Image.new("RGBA", (W, CAP_H))
    colour = accent if any(c in text for c in "!?0123456789") else "#FFFFFF"
    step = int(size * 1.2)
    for i, r in enumerate(rows):
        y = CAP_H // 2 + int((i - (len(rows) - 1) / 2) * step)
        ImageDraw.Draw(im).text((W // 2, y), r, font=font, fill=colour, anchor="mm", stroke_width=10, stroke_fill="#000")
    return cv2.cvtColor(np.array(im), cv2.COLOR_RGBA2BGRA).astype(np.float32)


@lru_cache(maxsize=8)
def _picture(path):
    g = cv2.imread(path)
    if g is None:
        raise RuntimeError(f"cannot read picture {path}")
    return cv2.resize(g, (IW, IH), interpolation=cv2.INTER_LANCZOS4)


@lru_cache(maxsize=2)
def _clip(path):
    v, out = cv2.VideoCapture(path), []
    fps = v.get(cv2.CAP_PROP_FPS) or 24
    while len(out) < fps * 6:
        ok, f = v.read()
        if not ok:
            break
        k = max(W / f.shape[1], H / f.shape[0])
        f = cv2.resize(f, (round(f.shape[1] * k), round(f.shape[0] * k)))
        x, y = (f.shape[1] - W) // 2, (f.shape[0] - H) // 2
        out.append(f[y:y + H, x:x + W])
    return out, fps


@lru_cache
def _vignette():
    y, x = np.mgrid[0:H, 0:W]
    r = ((x / W - .5) * 1.5) ** 2 + ((y / H - .5) * 1.5) ** 2
    return (1 - .5 * np.clip(r, 0, 1))[..., None].astype(np.float32)


DUST = np.random.default_rng(3).random((60, 5))


class Film:
    def __init__(self, timeline, total, pictures, clips=None, style=None):
        self.style = {**STYLE, **(style or {})}
        self.total, self.clips, self.dust = total, {k: str(v) for k, v in (clips or {}).items()}, self.style["dust"]
        self.cap_y = {"low": CAP_Y, "centre": 800}[self.style["captions"]]
        self.shots = [(s, str(pictures[p])) for l in timeline for s, p in l["shots"]]
        self.shots[0] = (0, self.shots[0][1])
        self.ends = [s[0] for s in self.shots[1:]] + [total]
        self.caps = [(s, e + .08, c) for l in timeline for s, e, c in l["captions"]]
        self._caps = {}

    def frame(self, t):
        k = max(i for i, s in enumerate(self.shots) if s[0] <= t)
        start, path = self.shots[k]
        if k in self.clips:
            frames, fps = _clip(self.clips[k])
            slow = min(1, len(frames) / fps / max(.01, self.ends[k] - start))    # a short clip plays slower rather than freezing
            f = frames[min(len(frames) - 1, int((t - start) * fps * slow))].astype(np.float32)
        else:
            u = (t - start) / max(.01, self.ends[k] - start)
            z0, z1 = [(1.03, 1.20), (1.20, 1.05), (1.30, 1.42)][k % 3]
            z = (z0 + (z1 - z0) * u) * W / IW
            cy = IH * (.40 if k % 3 == 2 else .5)
            tx = W / 2 - z * IW / 2 + (-1) ** k * 25 * (u - .5) + 3 * np.sin(t * 5.1)
            ty = H / 2 - z * cy + 3 * np.sin(t * 6.7)
            tx, ty = min(0, max(W - IW * z, tx)), min(0, max(H - IH * z, ty))
            f = cv2.warpAffine(_picture(path), np.float32([[z, 0, tx], [0, z, ty]]), (W, H)).astype(np.float32)
        if self.dust:
            d = np.zeros((H // 4, W // 4), np.float32)
            for p in DUST:
                x = (p[0] + .04 * np.sin(t * p[4] + p[3] * 9)) * W / 4
                y = ((p[1] - t * .03 * (1 + p[2])) % 1) * H / 4
                cv2.circle(d, (int(x), int(y)), 1 + int(p[2] * 2), float(.2 + .3 * p[3]), -1)
            f += cv2.resize(cv2.GaussianBlur(d, (5, 5), 0), (W, H))[..., None] * np.float32([90, 160, 210])
        f *= _vignette()
        if k and t - start < .1:
            f += (1 - (t - start) / .1) * 90
        for s, e, c in self.caps:
            if s <= t < e and not any(s < s2 <= t for s2, _, _ in self.caps):
                if c not in self._caps:
                    self._caps[c] = caption_image(c.upper() if self.style["upper"] else c, self.style["accent"])
                q = min(1, (t - s) / .12)
                q = .75 + .25 * (1 - (1 - q) ** 3)
                g = cv2.warpAffine(self._caps[c], np.float32([[q, 0, W / 2 * (1 - q)], [0, q, CAP_H / 2 * (1 - q)]]), (W, CAP_H))
                a = g[..., 3:] / 255
                f[self.cap_y:self.cap_y + CAP_H] = f[self.cap_y:self.cap_y + CAP_H] * (1 - a) + g[..., :3] * a
        return np.clip(f, 0, 255).astype(np.uint8)

    def still(self, k):
        """Middle of shot k, as a small JPEG for the reviewer."""
        f = self.frame((self.shots[k][0] + self.ends[k]) / 2)
        return cv2.imencode(".jpg", cv2.resize(f, (540, 960)), [cv2.IMWRITE_JPEG_QUALITY, 82])[1].tobytes()


def load_audio(path):
    raw = subprocess.run(["ffmpeg", "-loglevel", "error", "-i", str(path), "-f", "f32le", "-ac", "1", "-ar", "44100", "-"],
                         capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.float32)


def _part(film, a, b, path):
    cv2.setNumThreads(1)
    p = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{W}x{H}",
                          "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-threads", "1", "-preset", "veryfast",
                          "-crf", "18", "-pix_fmt", "yuv420p", path], stdin=subprocess.PIPE)
    for n in range(a, b):
        p.stdin.write(film.frame(n / FPS).tobytes())
    p.stdin.close()
    if p.wait():
        raise RuntimeError("ffmpeg failed on a video part")


def render(film, sound, out):
    out, sound = Path(out).resolve(), Path(sound).resolve()    # ffmpeg reads the list of parts relative to the list itself
    n, jobs = int(film.total * FPS), os.cpu_count() or 2
    parts = [str(out.with_name(f"part{j}.mp4")) for j in range(jobs)]
    with ProcessPoolExecutor(jobs, mp_context=get_context("spawn")) as ex:
        for f in [ex.submit(_part, film, n * j // jobs, n * (j + 1) // jobs, p) for j, p in enumerate(parts)]:
            f.result()
    lst = out.with_name("parts.txt")
    lst.write_text("".join(f"file '{p}'\n" for p in parts))
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", str(lst), "-i", str(sound),
                    "-c:v", "copy", "-af", "loudnorm=I=-14:TP=-1.5:LRA=11", "-ar", "48000", "-c:a", "aac", "-b:a", "192k",
                    "-shortest", "-movflags", "+faststart", str(out)], check=True)
    for p in parts + [str(lst)]:
        os.remove(p)
    return out
