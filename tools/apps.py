from urllib.parse import quote_plus
from core import dev, shell, tool, am_start


@tool
def close_app(package: str) -> str:
    """Force-stop app by package name. Unsaved state in app is lost."""
    dev().app_stop(package)
    return "ok"


@tool
def clear_app_data(package: str) -> str:
    """DESTRUCTIVE. Wipe all app data and cache (logs app out, deletes local files). Returns pm output, usually Success."""
    return shell(["pm", "clear", package]).strip()


@tool
def list_apps(include_system: bool = False, contains: str = "") -> list[str]:
    """Installed package names. Default is third-party only. Set include_system=True for preinstalled apps (YouTube, Chrome, Play Store). contains filters by substring."""
    cmd = "pm list packages" if include_system else "pm list packages -3"
    out = shell(cmd)
    pkgs = sorted(l.removeprefix("package:").strip() for l in out.splitlines() if l)
    return [p for p in pkgs if contains.lower() in p.lower()]


@tool
def start_intent(
    action: str,
    data_uri: str | None = None,
    package: str | None = None,
    component: str | None = None,
    extras: dict[str, str] | None = None,
) -> str:
    """Fire Android intent via am start. Use for settings screens, dialer, share, deep links. action e.g. android.settings.WIFI_SETTINGS or android.intent.action.VIEW. data_uri optional URI, package restricts target app, component is pkg/.Activity, extras are string key-values. Returns raw am output, check it for 'Error'."""
    args = ["-a", action]
    if data_uri:
        args += ["-d", data_uri]
    if package:
        args += ["-p", package]
    if component:
        args += ["-n", component]
    for k, v in (extras or {}).items():
        args += ["--es", k, str(v)]
    return am_start(*args)


@tool
def open_url(url: str) -> str:
    """Open http(s) URL in default browser or matching app. Returns Errors if nothing handles it. Verify with current_activity or wait_for_text."""
    am_start("-a", "android.intent.action.VIEW", "-d", url)
    return "ok"


@tool
def youtube_play(url: str) -> str:
    """Open YouTube video URL in the YouTube app. Returns Errors if app not installed. Verify with current_activity."""
    am_start("-a", "android.intent.action.VIEW", "-d", url, "-p", "com.google.android.youtube")
    return "ok"


@tool
def youtube_search(query: str) -> str:
    """Open YouTube search results for query in the YouTube app. Does not play anything. Returns Errors if app not installed."""
    url = "https://www.youtube.com/results?search_query=" + quote_plus(query)
    am_start("-a", "android.intent.action.VIEW", "-d", url, "-p", "com.google.android.youtube")
    return "ok"

@tool
def open_app(package: str) -> str:
    """Launch app by package name, e.g. com.android.chrome. Get names from list_apps. Error if not installed."""
    if f"package:{package}" not in shell(["pm", "list", "packages", package]).split():
        raise ValueError(f"not installed: {package}")
    dev().app_start(package, use_monkey=True)
    return "ok"