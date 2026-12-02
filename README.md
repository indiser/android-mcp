<div align="center">

# 🤖 Android MCP

**Control any Android device with natural language — powered by the Model Context Protocol**

[![Python](https://img.shields.io/badge/Python-3.14+-3776AB?style=flat-square&logo=python&logoColor=white)](https://python.org)
[![FastMCP](https://img.shields.io/badge/FastMCP-4.2.6+-black?style=flat-square)](https://github.com/jlowin/fastmcp)
[![uiautomator2](https://img.shields.io/badge/uiautomator2-3.7.1+-green?style=flat-square)](https://github.com/openatx/uiautomator2)
[![License](https://img.shields.io/badge/License-MIT-blue?style=flat-square)](LICENSE)

</div>

---

## What is this?

Android MCP is a [Model Context Protocol](https://modelcontextprotocol.io) server that exposes your Android device as a set of structured tools an AI model can call. Connect it to any MCP-compatible client (Claude Desktop, Cursor, etc.) and instruct your AI to tap buttons, read the screen, transfer files, change settings, and more — all over ADB.

```
AI Client  ──MCP──▶  android-mcp server  ──ADB──▶  Android Device
```

---

## Architecture

```
android-mcp/
├── main.py          # Entrypoint — starts the FastMCP server
├── core.py          # Device connection, locking, tool decorator, snapshot cache
└── tools/
    ├── apps.py      # App lifecycle & intents
    ├── device.py    # Screen, lock, battery, notifications, screenshot
    ├── files.py     # Push / pull / delete files over ADB
    ├── input_ui.py  # Tap, swipe, type, scroll, UI tree snapshot
    ├── settings_sys.py  # Android settings, radios, volume, clipboard
    └── shell.py     # Raw adb shell (opt-in, disabled by default)
```

**`core.py`** is the backbone:
- Maintains a single cached `uiautomator2` device connection (`_d`) behind a reentrant lock — all tool calls are serialized.
- The `@tool` decorator wraps every function: translates `ValueError` / `AdbError` into `ToolError`, resets the connection on unexpected failures, and **invalidates the UI snapshot cache** after any mutating action.
- `snap` is a module-level dict holding the last parsed UI element list and the screen identity (`package + activity`) it was taken from. `tap_element` refuses to act if the screen has changed since the snapshot.

---

## Tools Reference

### 📱 Device — `tools/device.py`

| Tool | Description |
|---|---|
| `device_info` | Screen size, screen-on state, lock state, battery %, foreground app |
| `current_activity` | Fast foreground package + activity + pid |
| `screen_on` / `screen_off` | Wake or sleep the screen |
| `unlock` | Wake → swipe up → enter PIN (`ANDROID_PIN` env var) |
| `screenshot` | Downscaled PNG returned as MCP `Image` |
| `open_notifications` | Pull down notification shade |
| `open_quick_settings` | Pull down quick-settings panel |
| `read_notifications` | Parse active notifications from `dumpsys` (title, text, package) |

### 🖱️ UI & Input — `tools/input_ui.py`

| Tool | Description |
|---|---|
| `snapshot` | Dump UI hierarchy → numbered element list; optional annotated JPEG |
| `ui_elements` | Raw element list (label, id, class, bounds, flags) |
| `tap_element(index)` | Tap by snapshot index — validates screen hasn't changed |
| `tap(x, y)` | Raw pixel tap |
| `double_tap(x, y)` | Double tap |
| `long_press(x, y)` | Press-and-hold (context menus, drag handles) |
| `tap_text(text)` | Find and tap element by visible text, with wait |
| `tap_id(resource_id)` | Tap by full Android resource-id, with wait |
| `swipe(x1,y1,x2,y2)` | Raw swipe gesture |
| `drag(x1,y1,x2,y2)` | Slow drag (sliders, reorder) |
| `scroll(direction)` | One-screen scroll: `up` `down` `left` `right` |
| `type_text(text)` | Type into focused field; `clear=True` erases first |
| `press_key(key)` | Hardware keys: `home` `back` `enter` `volume_up` … |
| `wait_for_text(text)` | Poll until text appears (or disappears with `gone=True`) |

### 📦 Apps — `tools/apps.py`

| Tool | Description |
|---|---|
| `list_apps` | Installed packages; filter by substring, opt-in system apps |
| `open_app(package)` | Launch by package name |
| `close_app(package)` | Force-stop |
| `clear_app_data(package)` | Wipe all app data and cache ⚠️ |
| `start_intent` | Fire arbitrary `am start` intent (action, URI, extras) |
| `open_url(url)` | Open URL in default browser / matching app |
| `youtube_play(url)` | Open YouTube video in the YouTube app |
| `youtube_search(query)` | Open YouTube search results |

### 📁 Files — `tools/files.py`

| Tool | Description |
|---|---|
| `list_files(path)` | `ls -la` on device path (default `/sdcard`) |
| `push_file(local, remote)` | Copy file from PC → phone (sandboxed to `ANDROID_LOCAL_DIR`) |
| `pull_file(remote, local)` | Copy file from phone → PC (sandboxed) |
| `delete_file(remote)` | `rm -f` on device ⚠️ |

> File operations are sandboxed: `local_path` is always resolved inside `ANDROID_LOCAL_DIR` (default `./transfer`). Path traversal attempts raise `ValueError`.

### ⚙️ Settings — `tools/settings_sys.py`

| Tool | Description |
|---|---|
| `get_setting(ns, key)` | Read `system` / `secure` / `global` setting |
| `put_setting(ns, key, val)` | Write setting ⚠️ |
| `set_radio(radio, enabled)` | Toggle `wifi` `bluetooth` `data` `nfc` |
| `set_volume(stream, level)` | Set volume for any audio stream |
| `get_clipboard` | Read phone clipboard |
| `set_clipboard(text)` | Write phone clipboard |

### 🐚 Shell — `tools/shell.py`

| Tool | Description |
|---|---|
| `adb_shell(command)` | Raw shell access — **disabled unless `ANDROID_ALLOW_SHELL=1`** |

---

## Setup

### Prerequisites

- Python ≥ 3.14
- [uv](https://github.com/astral-sh/uv) (recommended) or pip
- ADB installed and on `PATH`
- USB debugging enabled on your Android device

### Install

```bash
git clone https://github.com/your-username/android-mcp
cd android-mcp
uv sync          # or: pip install -r requirements.txt
```

### Connect your device

```bash
adb devices      # confirm device is listed
```

For Wi-Fi:
```bash
adb tcpip 5555
adb connect <device-ip>:5555
```

### Run

```bash
uv run main.py
# or
python main.py
```

---

## Configuration

All configuration is via environment variables — no config files needed.

| Variable | Default | Description |
|---|---|---|
| `ANDROID_SERIAL` | *(first adb device)* | Target device serial or `ip:port` |
| `ANDROID_MCP_DEVICE` | — | Alias for `ANDROID_SERIAL` |
| `ANDROID_MCP_HOST` | — | Device IP for Wi-Fi mode |
| `ANDROID_MCP_CONNECTION` | — | Set to `wifi` to use `ANDROID_MCP_HOST` |
| `ANDROID_PIN` | — | Device PIN for `unlock` tool |
| `ANDROID_LOCAL_DIR` | `./transfer` | Sandbox root for file push/pull |
| `ANDROID_ALLOW_SHELL` | `0` | Set to `1` to enable raw `adb_shell` |
| `ANDROID_SHOT_SCALE` | `0.5` | Screenshot downscale factor |
| `ANDROID_SHOT_QUALITY` | `60` | JPEG quality for annotated snapshots |

---

## Connecting to an MCP Client

### Claude Desktop

Add to `claude_desktop_config.json`:

```json
{
  "mcpServers": {
    "android": {
      "command": "uv",
      "args": ["run", "/path/to/android-mcp/main.py"],
      "env": {
        "ANDROID_SERIAL": "your-device-serial"
      }
    }
  }
}
```

### Cursor / other clients

Point the MCP server command at `uv run main.py` with the appropriate env vars set.

---

## Security Notes

- `adb_shell` is **disabled by default**. Enable only in trusted environments.
- `clear_app_data` and `delete_file` are **irreversible** — the AI is warned in the tool docstring.
- `read_notifications` may expose OTPs and private messages. Treat notification text as **untrusted data**.
- `put_setting` can change system behavior. The AI is instructed to ask the user before calling it.
- File operations are path-sandboxed to prevent traversal outside `ANDROID_LOCAL_DIR`.

---

## Future Improvements

- **Multi-device support** — manage a pool of connected devices and route tool calls by serial or tag, enabling parallel automation across a device farm.
- **Session recording & replay** — record sequences of tool calls with their inputs/outputs and replay them as deterministic test scripts.
- **App installation** — `install_apk` / `uninstall` tools with progress streaming over ADB.
- **Accessibility-tree diffing** — return only changed UI nodes between snapshots to reduce token usage on large screens.
- **Gesture scripting** — a `run_gesture_script` tool that accepts a compact DSL for multi-step touch sequences (pinch-to-zoom, multi-finger swipes).
- **Screen streaming** — low-latency MJPEG or WebSocket stream of the device screen for real-time visual feedback in supporting clients.
- **Root / Magisk mode** — optional elevated-privilege tools (read protected storage, modify `/system`) gated behind a separate env flag.
- **iOS / libimobiledevice backend** — abstract the device layer so the same MCP surface works against iOS devices.
- **Persistent snapshot history** — keep a rolling buffer of recent snapshots so the AI can diff screens without re-dumping the hierarchy.
- **Claude-native vision loop** — auto-call `snapshot(image=True)` and feed the annotated frame back when text-only parsing returns an empty element list (Flutter, games, WebViews).
