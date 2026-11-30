import io
import os
import re
import time
import xml.etree.ElementTree as ET

from fastmcp.utilities.types import Image
from PIL import ImageDraw, ImageFont

from concurrent.futures import ThreadPoolExecutor
from concurrent.futures import TimeoutError as FutTimeout

from core import dev, snap, tool, reset


_BOUNDS = re.compile(r"\[(\d+),(\d+)\]\[(\d+),(\d+)\]")
_PALETTE = ("#e6194b", "#3cb44b", "#4363d8", "#f58231", "#911eb4", "#008080")

def _where(d) -> tuple[str, str]:
    a = d.app_current()
    return a.get("package", ""), a.get("activity", "")

_pool = ThreadPoolExecutor(max_workers=1)
def _dump(d, timeout: float = 12.0) -> str:
    global _pool
    fut = _pool.submit(d.dump_hierarchy)
    try:
        return fut.result(timeout=timeout)
    except FutTimeout:
        _pool.shutdown(wait=False, cancel_futures=True)
        _pool = ThreadPoolExecutor(max_workers=1)
        reset()
        raise ValueError(
            "screen dump timed out. Screen likely never idle (video, animation, running timer). "
            "Wait for it to settle and call snapshot again, or use tap with known coordinates."
        ) from None

def _parse(d, only_interactive: bool = True) -> list[dict]:
    try:
        root = ET.fromstring(_dump(d))
    except ET.ParseError as e:
        raise ValueError(f"screen dump was not valid XML: {e}") from e
    out = []
    for n in root.iter("node"):
        a = n.attrib
        if a.get("enabled") == "false":
            continue
        label = " ".join((a.get("text") or a.get("content-desc") or "").split())
        clickable = a.get("clickable") == "true"
        scrollable = a.get("scrollable") == "true"
        if only_interactive and not (clickable or scrollable or label):
            continue
        m = _BOUNDS.match(a.get("bounds", ""))
        if not m:
            continue
        x1, y1, x2, y2 = map(int, m.groups())
        if x2 <= x1 or y2 <= y1:
            continue
        out.append({
            "i": len(out),
            "label": label,
            "id": a.get("resource-id", ""),
            "class": a.get("class", "").split(".")[-1],
            "clickable": clickable,
            "scrollable": scrollable,
            "checked": a.get("checked") == "true",
            "focused": a.get("focused") == "true",
            "bounds": (x1, y1, x2, y2),
            "x": (x1 + x2) // 2,
            "y": (y1 + y2) // 2,
        })
    return out

@tool
def ui_elements(only_interactive: bool = True) -> list[dict]:
    """Elements on current screen. Call before every tap on a new screen. Fields: label (text or content-desc), id (resource-id, may be empty), class, clickable, scrollable, checked, focused, x and y (tap center in px). only_interactive=True skips unlabeled non-clickable nodes. Empty list means screen not loaded or app hides its tree (games, Flutter, some WebViews)."""
    return [
        {k: v for k, v in e.items() if k not in ("bounds", "i")}
        for e in _parse(dev(), only_interactive)
    ]

@tool
def snapshot(image: bool = False, annotate: bool = True, limit: int = 80):
    """Current screen as numbered list: [index] Class "label" id=... flags. Call before acting on a new screen and after every action. Then tap_element(index). Text-only labels are listed too, so you can read values from it. image=True adds a screenshot, only if your model can see images. annotate draws index numbers on it. Indexes are valid only until the screen changes. Empty list means screen not loaded or app hides its tree."""
    d = dev()
    els = _parse(d)
    snap["els"], snap["where"] = els, _where(d)
    shown = els[:limit]

    lines = []
    for e in shown:
        flags = [f for f, on in (
            ("focused", e["focused"]),
            ("checked", e["checked"]),
            ("scrollable", e["scrollable"]),
            ("tap", e["clickable"]),
        ) if on]
        lines.append(
            f'[{e["i"]}] {e["class"]} "{e["label"]}" id={e["id"].rpartition("/")[2]}'
            + (f' ({", ".join(flags)})' if flags else "")
        )
    if len(els) > limit:
        lines.append(f"... {len(els) - limit} more not shown, scroll or raise limit")
    text = "\n".join(lines) or "(no elements: screen loading, or app hides its tree)"
    if not image:
        return text

    img = d.screenshot().convert("RGB")
    if annotate:
        draw = ImageDraw.Draw(img)
        size = max(14, img.width // 60)
        try:
            font = ImageFont.load_default(size=size)
        except TypeError:
            font = ImageFont.load_default()
        for e in shown:
            x1, y1, x2, y2 = e["bounds"]
            color = _PALETTE[e["i"] % len(_PALETTE)]
            draw.rectangle((x1, y1, x2, y2), outline=color, width=3)
            tag = str(e["i"])
            w = draw.textlength(tag, font=font) + 6
            ty = max(0, y1 - size - 4)
            draw.rectangle((max(0, x2 - w), ty, x2, ty + size + 4), fill=color)
            draw.text((max(0, x2 - w) + 3, ty + 2), tag, fill="white", font=font)
    scale = float(os.environ.get("ANDROID_SHOT_SCALE", "0.5"))
    img = img.resize((int(img.width * scale), int(img.height * scale)))
    buf = io.BytesIO()
    img.save(buf, format="JPEG", quality=int(os.environ.get("ANDROID_SHOT_QUALITY", "60")))
    return [text, Image(data=buf.getvalue(), format="jpeg")]

@tool
def tap_element(index: int) -> str:
    """Tap element by [index] from the latest snapshot. Refuses if any action ran since that snapshot or the screen changed. After tapping, call snapshot again."""
    els = snap["els"]
    if not els:
        raise ValueError("no valid snapshot: none taken, or an action ran since. Call snapshot.")
    if not 0 <= index < len(els):
        raise ValueError(f"bad index {index}, valid 0 to {len(els) - 1}")
    d = dev()
    if _where(d) != snap["where"]:
        raise ValueError("app or screen changed since snapshot, call snapshot again")
    e = els[index]
    d.click(e["x"], e["y"])
    return f'tapped [{index}] "{e["label"] or e["class"]}"'

@tool
def tap(x: int, y: int) -> str:
    """Tap screen at pixel coordinates. Copy x, y ui_elements, never guess."""
    dev().click(x, y)
    return "ok"


@tool
def double_tap(x: int, y: int) -> str:
    """Double tap at pixel coordinates. Copy x, y from snapshot."""
    dev().double_click(x, y)
    return "ok"


@tool
def long_press(x: int, y: int, duration: float = 0.8) -> str:
    """Press and hold at pixel coordinates for duration seconds. Opens context menus, selects text, starts drag."""
    dev().long_click(x, y, duration)
    return "ok"

@tool
def tap_text(text: str, exact: bool = False, wait: float = 3.0) -> str:
    """Tap first element whose text or content-desc contains text (exact=True for full match). Waits up to wait seconds for it to appear. Returns ok or 'not found: <text>'. Taps first match only."""
    d = dev()
    end = time.monotonic() + wait
    while True:
        sel = d(text=text) if exact else d(textContains=text)
        if not sel.exists:
            sel = d(description=text) if exact else d(descriptionContains=text)
        if sel.exists:
            sel.click()
            return "ok"
        if time.monotonic() >= end:
            return f"not found: {text}"
        time.sleep(0.3)


@tool
def tap_id(resource_id: str, wait: float = 3.0) -> str:
    """Tap first element with exact full resource-id, e.g. com.android.settings:id/search_button. Copy id from ui_elements. Waits up to wait seconds. Returns ok or 'not found'."""
    d = dev()
    end = time.monotonic() + wait
    while True:
        sel = d(resourceId=resource_id)
        if sel.exists:
            sel.click()
            return "ok"
        if time.monotonic() >= end:
            return f"not found: {resource_id}"
        time.sleep(0.3)


@tool
def swipe(x1: int, y1: int, x2: int, y2: int, duration: float = 0.2) -> str:
    """Swipe from (x1, y1) to (x2, y2) in px over duration seconds. Prefer scroll for normal scrolling."""
    dev().swipe(x1, y1, x2, y2, duration)
    return "ok"


@tool
def drag(x1: int, y1: int, x2: int, y2: int, duration: float = 0.5) -> str:
    """Drag from (x1, y1) to (x2, y2) in px. Slower than swipe. Use to move items, sliders, handles."""
    dev().drag(x1, y1, x2, y2, duration)
    return "ok"


@tool
def scroll(direction: str = "down") -> str:
    """Scroll one screen. direction: down, up, left, right. down means see content further down the page. Returns bad direction on invalid input. Call snapshot after."""
    d = dev()
    w, h = d.window_size()
    cx, cy = w // 2, h // 2
    moves = {
        "down": (cx, int(h * 0.75), cx, int(h * 0.25)),
        "up": (cx, int(h * 0.25), cx, int(h * 0.75)),
        "left": (int(w * 0.8), cy, int(w * 0.2), cy),
        "right": (int(w * 0.2), cy, int(w * 0.8), cy),
    }
    if direction not in moves:
        raise ValueError("direction must be down, up, left or right")
    d.swipe(*moves[direction], 0.25)
    return "ok"


@tool
def type_text(text: str, clear: bool = False) -> str:
    """Type into the focused input field. Tap field first and confirm focused=true in snapshot. clear=True erases field first. Does not press enter."""
    dev().send_keys(text, clear=clear)
    return "ok"


@tool
def press_key(key: str) -> str:
    """Press hardware key: home, back, recent, enter, volume_up, volume_down, volume_mute, power, menu, delete. Use enter to submit search."""
    dev().press(key)
    return "ok"

def _has(d, text: str) -> bool:
    """True if any element's text or content-desc contains text."""
    return d(textContains=text).exists or d(descriptionContains=text).exists


@tool
def wait_for_text(text: str, timeout: float = 10.0, gone: bool = False) -> str:
    """Wait until text or content-desc appears on screen. gone=True waits until it disappears. timeout capped at 30 sec. Returns ok or 'timeout: <text>'. Use after open_app, open_url, or any navigation."""
    d = dev()
    end = time.monotonic() + min(timeout, 30.0)
    while time.monotonic() < end:
        if _has(d, text) != gone:
            return "ok"
        time.sleep(0.3)
    return f"timeout: {text}"