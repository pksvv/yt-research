"""Durable local files. Sync and volume checks adapted from Model Vault, see docs."""
import errno
import fcntl
import json
import os
import plistlib
import shutil
import subprocess
import sys
import tempfile
import uuid
from contextlib import contextmanager
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
RUNTIME = ROOT / '.runtime'
MOUNT = Path('/Volumes/TOSHIBA')
MARKER = Path('yt-research/.volume-id')
CONFIG = RUNTIME / 'toshiba.json'
RESERVE = 10 * 1024**3


def encode(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(',', ':')).encode()


def sync_data(fd):
    os.fsync(fd)
    if sys.platform == 'darwin':
        try:
            fcntl.fcntl(fd, getattr(fcntl, 'F_FULLFSYNC', 51))
        except OSError as e:
            if e.errno not in (errno.EINVAL, errno.ENOTSUP):
                raise


def safe(path):
    if '..' in path.parts or any(p.is_symlink() for p in (path, *path.parents)):
        raise ValueError('Unsafe path')
    return path


def atomic(path, value, guard=lambda: None):
    data = value if isinstance(value, bytes) else encode(value)
    guard()
    safe(path).parent.mkdir(parents=True, exist_ok=True)
    if shutil.disk_usage(path.parent).free < RESERVE + len(data):
        raise ValueError('Disk reserve reached')
    with tempfile.NamedTemporaryFile(dir=path.parent, prefix='.yci-', delete=False) as f:
        tmp = Path(f.name)
        try:
            f.write(data)
            f.flush()
            sync_data(f.fileno())
            f.close()
            guard()
            os.replace(tmp, path)
            fd = os.open(path.parent, os.O_RDONLY)
            try:
                os.fsync(fd)
            finally:
                os.close(fd)
            if path.read_bytes() != data:
                raise ValueError('Write verification failed')
        finally:
            tmp.unlink(missing_ok=True)


@contextmanager
def lock():
    safe(RUNTIME).mkdir(exist_ok=True, mode=0o700)
    with safe(RUNTIME / 'writer.lock').open('a') as f:
        fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
        yield


@contextmanager
def drive(enrol=False, attach=False):
    if not safe(MOUNT).is_mount():
        raise ValueError('Toshiba is not mounted')
    info = plistlib.loads(subprocess.check_output(
        ['/usr/sbin/diskutil', 'info', '-plist', str(MOUNT)], stderr=subprocess.DEVNULL))
    uid = info.get('VolumeUUID')
    if not uid or info.get('Internal') or info.get('MountPoint') != str(MOUNT) or not info.get('WritableVolume'):
        raise ValueError('Expected a writable external volume with a UUID')
    original = os.open('.', os.O_RDONLY)
    try:
        # Stay anchored to the mounted filesystem even if the path is reused.
        os.chdir(MOUNT)
        device = Path('.').stat().st_dev
        if not MOUNT.is_mount() or device != MOUNT.stat().st_dev:
            raise ValueError('Volume changed')
        safe(MARKER)
        safe(CONFIG)
        if not CONFIG.exists():
            if attach and MARKER.is_file():
                prior=json.loads(MARKER.read_bytes())
                if prior.get("uuid") != uid or not isinstance(prior.get("marker"),str) or len(prior["marker"]) != 32:
                    raise ValueError("Invalid existing enrollment")
                atomic(CONFIG, prior)
            elif not enrol or MARKER.exists() or MARKER.parent.exists():
                raise ValueError('Drive is not enrolled or destination already exists')
            else:
                atomic(CONFIG, dict(uuid=uid, marker=uuid.uuid4().hex))
        config = json.loads(CONFIG.read_bytes())
        if config['uuid'] != uid:
            raise ValueError('Wrong drive UUID')
        if enrol and not MARKER.exists() and not MARKER.parent.exists():
            atomic(MARKER, config)

        def guard():
            if (not MOUNT.is_mount() or MOUNT.stat().st_dev != device
                    or safe(MARKER).read_bytes() != encode(config)):
                raise ValueError('Drive disconnected or marker changed')

        guard()
        yield safe(Path('yt-research/workspace')), guard
    finally:
        os.fchdir(original)
        os.close(original)
