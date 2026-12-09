"""Verified, project-local model provisioning and offline inference."""

import hashlib
import os
import shutil
import subprocess
import tempfile
from pathlib import Path

from .storage import ROOT, RESERVE, safe, sync_data

REVISION = "08e178d48790749d25932bbc082711ddcfdfbc4f"
MODEL = ROOT / "models/faster-whisper/medium" / REVISION
HASHES = {
    "config.json": "3622a2ddc41ec0e0fd4e68c13c6830f03b90c38d89aaad184de02c8c642cf807",
    "model.bin": "9b45e1009dcc4ab601eff815b61d80e60ce3fd8c74c1a14f4a282258286b51ae",
    "tokenizer.json": "fb7b63191e9bb045082c79fd742a3106a12c99513ab30df4a0d47fa6cb6fd0ab",
    "vocabulary.txt": "34ce3fe1c5041027b3f8d42912270993f986dbc4bb34cf27f951e34a1e453913",
}


def sha(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def verify(path=MODEL):
    safe(path)
    if not path.is_dir() or {p.name for p in path.iterdir()} != set(HASHES):
        raise ValueError("Medium model is missing or incomplete. Run ./yci stage-model.")
    for name, expected in HASHES.items():
        p = safe(path / name)
        if not p.is_file() or sha(p) != expected:
            raise ValueError("Medium model checksum failed for " + name)
    return path


def stage():
    if MODEL.exists():
        return verify()
    cache = Path.home() / ".cache/huggingface/hub/models--Systran--faster-whisper-medium"
    source = cache / "snapshots" / REVISION
    parent = safe(MODEL).parent
    parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".stage-", dir=parent) as tmp:
        staged = Path(tmp) / REVISION
        staged.mkdir()
        for name in HASHES:
            original = (source / name).resolve(strict=True)
            if not original.is_relative_to(cache.resolve()) or not original.is_file():
                raise ValueError("Expected the verified cached medium snapshot")
            if shutil.disk_usage(parent).free < RESERVE + original.stat().st_size:
                raise ValueError("Internal disk reserve reached")
            # APFS clone when supported. The new file has its own inode and lifecycle.
            dest = staged / name
            subprocess.run(["/bin/cp", "-c", str(original), str(dest)], check=True)
            with dest.open("rb") as f:
                sync_data(f.fileno())
        verify(staged)
        staged.rename(MODEL)
        fd = os.open(parent, os.O_RDONLY)
        try:
            os.fsync(fd)
        finally:
            os.close(fd)
    return MODEL


def load():
    path = verify()
    cache = safe(ROOT / "models/cache")
    os.environ.update(
        HF_HOME=str(cache),
        HUGGINGFACE_HUB_CACHE=str(cache / "hub"),
        HF_HUB_CACHE=str(cache / "hub"),
        HF_HUB_OFFLINE="1",
        HF_HUB_DISABLE_TELEMETRY="1",
        TRANSFORMERS_OFFLINE="1",
        XDG_CACHE_HOME=str(cache),
    )
    try:
        from faster_whisper import WhisperModel
    except ImportError as exc:
        raise ValueError("Install requirements-speech.txt in the project environment") from exc
    return WhisperModel(
        str(path),
        device="cpu",
        compute_type="int8_float32",
        cpu_threads=6,
        num_workers=1,
        local_files_only=True,
        download_root=str(cache),
    )
