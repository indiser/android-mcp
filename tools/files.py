from core import dev, shell, tool
from pathlib import Path
import os

SAFE_DIR = Path(os.environ.get("ANDROID_LOCAL_DIR", "./transfer")).resolve()


def _local(p: str) -> str:
    """Resolve p inside ANDROID_LOCAL_DIR. Raises ValueError if path escapes it."""
    q = (SAFE_DIR / p).resolve()
    if not q.is_relative_to(SAFE_DIR):
        raise ValueError("path outside ANDROID_LOCAL_DIR")
    return str(q)

@tool
def list_files(path: str = "/sdcard") -> str:
    """ls -la of a directory on the phone. Default /sdcard."""
    return shell(["ls", "-la", path])


@tool
def push_file(local_path: str, remote_path: str) -> str:
    """Copy file from PC to phone. local_path is relative to ANDROID_LOCAL_DIR, anything outside is rejected. remote_path is full path on phone."""
    dev().push(_local(local_path), remote_path)
    return "ok"


@tool
def pull_file(remote_path: str, local_path: str) -> str:
    """Copy file from phone to PC. local_path is relative to ANDROID_LOCAL_DIR, anything outside is rejected. Overwrites existing local file."""
    dev().pull(remote_path, _local(local_path))
    return "ok"


@tool
def delete_file(remote_path: str) -> str:
    """DESTRUCTIVE. Delete one file on phone (rm -f, no recycle bin). Does not remove directories. Returns ok even if file did not exist."""
    return shell(["rm", "-f", remote_path]).strip() or "ok"