"""Free moving shots with LTX-Video on this machine. Runs as its own process so its memory is returned when it ends.

python -m studio.motion jobs.json     [{"image": ..., "prompt": ..., "frames": 49, "out": ...}]
"""
import json
import os
import sys

import numpy as np

MODEL, WEIGHTS, TEXT = "Lightricks/LTX-Video", "ltxv-2b-0.9.8-distilled.safetensors", ("comfyanonymous/flux_text_encoders", "t5xxl_fp16.safetensors")
W, H, FPS = 512, 896, 24
STEPS = [1000, 993, 987, 981, 975, 909, 725, 0.03]
STYLE = " Natural human movement, handheld camera, realistic film, natural light."


def frames_for(seconds):
    """The model needs 8n+1 frames. Four and a half seconds is the longest shot worth waiting for."""
    return 8 * int(np.ceil((min(seconds, 4.4) * FPS + 3) / 8)) + 1


def encode(prompts):
    import torch
    from accelerate import init_empty_weights
    from huggingface_hub import hf_hub_download
    from safetensors.torch import load_file
    from transformers import AutoTokenizer, T5Config, T5EncoderModel
    with init_empty_weights():
        m = T5EncoderModel(T5Config.from_pretrained(MODEL, subfolder="text_encoder"))
    w = {k: v.to(torch.bfloat16) for k, v in load_file(hf_hub_download(*TEXT)).items()}
    w["encoder.embed_tokens.weight"] = w["shared.weight"]
    m.load_state_dict(w, strict=False, assign=True)
    tok, out = AutoTokenizer.from_pretrained(MODEL, subfolder="tokenizer"), []
    for p in prompts:
        t = tok(p, padding="max_length", max_length=128, truncation=True, return_tensors="pt")
        with torch.no_grad():
            out.append((m.eval()(t.input_ids, attention_mask=t.attention_mask)[0].clone(), t.attention_mask))
    return out


def main(path):
    import gc

    import cv2
    import torch
    from diffusers import AutoencoderKLLTXVideo, FlowMatchEulerDiscreteScheduler, LTXConditionPipeline, LTXVideoTransformer3DModel
    from diffusers.pipelines.ltx.pipeline_ltx_condition import LTXVideoCondition
    from huggingface_hub import hf_hub_download
    from PIL import Image, ImageOps
    jobs = json.load(open(path))
    text = encode([j["prompt"] + STYLE for j in jobs])
    gc.collect()
    dev, dt, f = "cuda" if torch.cuda.is_available() else "cpu", torch.bfloat16, hf_hub_download(MODEL, WEIGHTS)
    vae = AutoencoderKLLTXVideo.from_single_file(f, torch_dtype=dt)
    vae.enable_tiling()
    pipe = LTXConditionPipeline(
        FlowMatchEulerDiscreteScheduler.from_pretrained(MODEL, subfolder="scheduler", use_dynamic_shifting=False, shift_terminal=None),
        vae, None, None, LTXVideoTransformer3DModel.from_single_file(f, torch_dtype=dt)).to(dev)
    for j, (e, mask) in zip(jobs, text):
        im = ImageOps.fit(Image.open(j["image"]).convert("RGB"), (W, H), Image.LANCZOS)
        v = pipe(conditions=[LTXVideoCondition(image=im, frame_index=0)], prompt_embeds=e.to(dev, dt), prompt_attention_mask=mask.to(dev), width=W,
                 height=H, num_frames=j["frames"], frame_rate=FPS, timesteps=STEPS, guidance_scale=1.0, decode_timestep=.05,
                 decode_noise_scale=.025, image_cond_noise_scale=0.0, generator=torch.Generator().manual_seed(7), output_type="np").frames[0]
        w = cv2.VideoWriter(j["out"] + ".part.mp4", cv2.VideoWriter_fourcc(*"mp4v"), FPS, (W, H))
        for frame in v:
            w.write(cv2.cvtColor((np.clip(frame, 0, 1) * 255).round().astype(np.uint8), cv2.COLOR_RGB2BGR))
        w.release()
        os.replace(j["out"] + ".part.mp4", j["out"])
        print("made", j["out"], flush=True)


if __name__ == "__main__":
    main(sys.argv[1])
