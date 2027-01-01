"""Cloudflare R2 keeps finished videos, so a backlog survives a lost or replaced server."""
import os
from functools import lru_cache
from pathlib import Path

KEYS = ("R2_ACCOUNT_ID", "R2_ACCESS_KEY_ID", "R2_SECRET_ACCESS_KEY", "R2_BUCKET")
FILES = {"script.json": "application/json", "cover.jpg": "image/jpeg", "video.mp4": "video/mp4"}


def connected():
    return all(os.environ.get(k) for k in KEYS)


@lru_cache(maxsize=1)
def _client(account, key, secret):
    import boto3
    from botocore.config import Config
    return boto3.client("s3", endpoint_url=f"https://{account}.r2.cloudflarestorage.com", aws_access_key_id=key, aws_secret_access_key=secret,
                        region_name="auto", config=Config(signature_version="s3v4", retries={"max_attempts": 4, "mode": "standard"}))


def client():
    return _client(*(os.environ[k] for k in KEYS[:3]))


def name(folder, file):
    return f"videos/{Path(folder).name}/{file}"


def save(folder):
    """Copy a finished video up and check that every file arrived whole."""
    for f, kind in FILES.items():
        path = Path(folder) / f
        client().upload_file(str(path), os.environ["R2_BUCKET"], name(folder, f), ExtraArgs={"ContentType": kind})
        size = client().head_object(Bucket=os.environ["R2_BUCKET"], Key=name(folder, f))["ContentLength"]
        if size != path.stat().st_size:
            raise RuntimeError(f"R2 has {size} bytes of {f}, expected {path.stat().st_size}")


def fetch(folder):
    """Bring back any file this server no longer has."""
    Path(folder).mkdir(parents=True, exist_ok=True)
    for f in FILES:
        path = Path(folder) / f
        if not path.exists():
            part = path.with_suffix(".part")
            client().download_file(os.environ["R2_BUCKET"], name(folder, f), str(part))
            part.replace(path)


def link(folder, file, seconds=3600):
    return client().generate_presigned_url("get_object", Params={"Bucket": os.environ["R2_BUCKET"], "Key": name(folder, file)}, ExpiresIn=seconds)
