import os
import threading
import functools
import uiautomator2 as u2
from fastmcp import FastMCP
from fastmcp.exceptions import ToolError


mcp = FastMCP("android-mcp")

lock = threading.RLock()
_d = None

class AdbError(RuntimeError):
    pass


def reset():
    global _d
    with lock:
        _d = None

def _serial() -> str | None:
    s = os.environ.get("ANDROID_MCP_DEVICE") or os.environ.get("ANDROID_SERIAL")
    if s:
        return s.strip()
    host = (os.environ.get("ANDROID_MCP_HOST") or "").strip()
    if os.environ.get("ANDROID_MCP_CONNECTION") == "wifi" and host:
        return host if ":" in host else f"{host}:5555"
    return None


def shell(cmd: str | list[str]) -> str:
    """Run adb shell command on device. Returns stdout text. Exit code ignored."""
    try:
        r = dev().shell(cmd)
    except Exception:
        reset()
        raise
    if r.exit_code != 0:
        raise AdbError(f"exit {r.exit_code}: {r.output.strip()}")
    return r.output


def am_start(*args: str) -> str:
    """am start. Exit code is 0 on failure, so read the output."""
    out = shell(["am", "start", *args]).strip()
    if "Error" in out or "Exception" in out:
        raise AdbError(out)
    return out

def dev():
    """Cached uiautomator2 device. Connects on first call via ANDROID_SERIAL env var, else first adb device."""
    global _d
    with lock:
        if _d is None:
            _d = u2.connect(_serial())
        return _d


def is_locked(d) -> bool:
    """True if lock screen showing. Parses dumpsys window, fragile on some OEM ROMs."""
    out = d.shell("dumpsys window").output
    return "mDreamingLockscreen=true" in out or "isStatusBarKeyguard=true" in out

READS = {
    "snapshot", "ui_elements", "device_info", "current_activity", "list_apps",
    "list_files", "get_setting", "get_clipboard", "read_notifications", "screenshot",
}

snap: dict = {"els": [], "where": None}

def invalidate() -> None:
    snap["els"] = []
    snap["where"] = None

def tool(fn):
    """Register as MCP tool: one at a time, errors become ToolError, any non-read tool invalidates snapshot."""
    @functools.wraps(fn)
    def wrap(*a, **k):
        with lock:
            try:
                return fn(*a, **k)
            except ToolError:
                raise
            except (ValueError, AdbError) as e:
                raise ToolError(str(e)) from e
            except Exception as e:
                reset()
                raise ToolError(
                    f"{type(e).__name__}: {e}. Phone may be disconnected, check `adb devices`."
                ) from e
            finally:
                if fn.__name__ not in READS:
                    invalidate()

    return mcp.tool(wrap)