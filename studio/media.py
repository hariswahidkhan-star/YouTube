"""Voice, pictures and music. Free, runs on this machine. Paid tools live in providers.py."""
import hashlib
import json
import os
from functools import lru_cache
from pathlib import Path

import numpy as np
import soundfile as sf

os.environ.setdefault("HF_HUB_DISABLE_XET", "1")
RATE = 24000


# ---------- voice ----------
@lru_cache
def _kokoro():
    import onnxruntime as ort
    from huggingface_hub import hf_hub_download
    vocab = json.loads(Path(hf_hub_download("hexgrad/Kokoro-82M", "config.json")).read_text())["vocab"]
    return ort.InferenceSession(hf_hub_download("onnx-community/Kokoro-82M-v1.0-ONNX", "onnx/model.onnx")), vocab


@lru_cache
def _espeak(lang):
    import espeakng_loader
    from phonemizer.backend import EspeakBackend
    from phonemizer.backend.espeak.wrapper import EspeakWrapper
    EspeakWrapper.set_library(espeakng_loader.get_library_path())
    EspeakWrapper.set_data_path(espeakng_loader.get_data_path())
    return EspeakBackend({"en": "en-us"}[lang], preserve_punctuation=True, with_stress=True,
                         tie="^", language_switch="remove-flags")


PHONES = [("a^ɪ", "I"), ("a^ʊ", "W"), ("d^ʒ", "ʤ"), ("e^ɪ", "A"), ("t^ʃ", "ʧ"), ("ɔ^ɪ", "Y"), ("o^ʊ", "O"),
          ("r.", "ɽ"), ("t^s", "ʦ"), ("d^z", "ʣ"), ("^", "")]


def phonemes(text, lang):
    p = _espeak(lang).phonemize([text], strip=True)[0]
    for a, b in PHONES:
        p = p.replace(a, b)
    return p


def _trim(a):
    i = np.where(np.abs(a) > .01)[0]
    if not len(i):
        raise RuntimeError("the voice engine returned silence")
    return a[max(0, i[0] - 600): i[-1] + 1500]


def speak(text, ch):
    from huggingface_hub import hf_hub_download
    model, vocab = _kokoro()
    ids = [vocab[c] for c in phonemes(text, ch["language"]) if c in vocab][:505]
    style = np.fromfile(hf_hub_download("onnx-community/Kokoro-82M-v1.0-ONNX", f"voices/{ch['voice']}.bin"),
                        np.float32).reshape(-1, 1, 256)[len(ids)]
    return _trim(model.run(None, {"input_ids": np.array([[0, *ids, 0]], np.int64), "style": style,
                                  "speed": np.array([1.08], np.float32)})[0].ravel())


# ---------- pictures ----------
@lru_cache
def _sdxl():
    import torch
    from diffusers import AutoencoderKL, EulerDiscreteScheduler, StableDiffusionXLPipeline, UNet2DConditionModel
    from huggingface_hub import hf_hub_download
    from safetensors.torch import load_file
    base, dev = "stabilityai/stable-diffusion-xl-base-1.0", "cuda" if torch.cuda.is_available() else "cpu"
    dt = torch.float16 if dev == "cuda" else torch.bfloat16
    unet = UNet2DConditionModel.from_config(UNet2DConditionModel.load_config(base, subfolder="unet")).to(dt)
    unet.load_state_dict(load_file(hf_hub_download("ByteDance/SDXL-Lightning", "sdxl_lightning_4step_unet.safetensors")))
    vae = AutoencoderKL.from_pretrained("madebyollin/sdxl-vae-fp16-fix", torch_dtype=dt)
    p = StableDiffusionXLPipeline.from_pretrained(base, unet=unet, vae=vae, torch_dtype=dt, variant="fp16").to(dev)
    p.scheduler = EulerDiscreteScheduler.from_config(p.scheduler.config, timestep_spacing="trailing")
    p.vae.enable_tiling()
    return p


def forget():
    """Drop the picture model and hand its memory back to the system; the video model needs the room."""
    import ctypes
    import gc
    _sdxl.cache_clear()
    gc.collect()
    try:
        ctypes.CDLL("libc.so.6").malloc_trim(0)
    except OSError:
        pass


def picture(prompt, look, folder, attempt=0):
    """Same prompt returns the same file, so a repeated shot costs nothing."""
    key = hashlib.sha256(f"{prompt}|{look}|{attempt}".encode()).hexdigest()
    out = Path(folder) / f"{key[:12]}.png"
    if not out.exists():
        import torch
        out.parent.mkdir(parents=True, exist_ok=True)
        _sdxl()(f"{prompt}, {look}", num_inference_steps=4, guidance_scale=0, width=768, height=1344,
                generator=torch.Generator().manual_seed(int(key[:8], 16))).images[0].save(out)
    return out


# ---------- music, written by code so there is nothing to license ----------
MOODS = {"tense": (73.4, [0, 3, 2, 0, 7, 5, 3, 2], .50), "wonder": (87.3, [0, 4, 7, 11, 9, 7, 4, 2], .60),
         "upbeat": (98.0, [0, 4, 7, 9, 7, 4, 2, 4], .42), "calm": (65.4, [0, 7, 4, 2, 0, 4, 7, 9], .75)}


def soundtrack(timeline, total, mood, seed, out, bed=None):
    """Mix the voice with a bought music bed, or with one composed here when bed is None."""
    from scipy.signal import butter, sosfilt
    r, n, rng = 44100, int(total * 44100), np.random.default_rng(seed)
    root, tune, beat = MOODS[mood]
    root *= 2 ** (rng.integers(-2, 3) / 12)
    beat *= rng.uniform(.94, 1.06)
    tune = list(np.roll(tune, rng.integers(0, 8)))
    m = np.zeros(n)

    def add(x, at, g):
        i = int(at * r)
        if 0 <= i < n:
            e = min(n, i + len(x))
            m[i:e] += g * x[:e - i]

    def tone(f, d):
        u = np.arange(int(d * r)) / r
        return sum(np.sin(2 * np.pi * f * k * u * (1 + .0006 * np.sin(2 * np.pi * 5 * u))) / k for k in range(1, 9))

    last = timeline[-1]["start"]
    for f in (root, root * 1.5, root * 2):
        add(tone(f, last), 0, .06)
    add(tone(root, total - last), last, .05)
    u = np.arange(int(.45 * r)) / r
    drum = np.sin(2 * np.pi * (48 * u + 9 * (1 - np.exp(-u * 25)))) * np.exp(-u * 9)
    v = np.arange(int(.05 * r)) / r
    tick = rng.normal(size=len(v)) * np.exp(-v * 120)
    melody_from = timeline[min(2, len(timeline) - 1)]["start"]
    for i, at in enumerate(np.arange(0, last, beat)):
        if i % 2 == 0:
            add(drum, at, .55 if mood != "calm" else .25)
        add(tick, at, .10)
        add(tick, at + beat / 2, .05)
        if at > melody_from:
            x = tone(root * 4 * 2 ** (tune[i % 8] / 12), beat)
            k = np.arange(len(x))
            add(x * np.minimum(1, np.minimum(k, k[::-1]) / 900), at, .07)
    w = np.arange(int(.35 * r)) / r
    whoosh = sosfilt(butter(2, [400, 5000], "band", fs=r, output="sos"), rng.normal(size=len(w))) * np.sin(np.pi * w / .35) ** 2
    for l in timeline[1:]:
        add(whoosh, l["start"] - .22, .35)
    add(drum, 0, 1.1)
    voice = np.zeros(n)
    for l in timeline:
        a = l["audio"]
        x = np.interp(np.arange(int(len(a) / RATE * r)) / r, np.arange(len(a)) / RATE, a)
        i = int(l["start"] * r)
        voice[i:i + len(x)] += x[:n - i]
    if bed is not None:
        m = np.tile(bed, n // len(bed) + 1)[:n] / max(.01, np.abs(bed).max())
    env = np.convolve(np.abs(voice[::100]), np.ones(60) / 60, "same")
    duck = np.interp(np.arange(n), np.arange(0, n, 100), np.clip(env / .06, 0, 1))
    m = np.tanh(m * 1.1) * (1 - .70 * duck)
    m[-int(.25 * r):] *= np.linspace(1, 0, int(.25 * r))
    sf.write(out, voice / np.abs(voice).max() * .85 + m * .33, r)
