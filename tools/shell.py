import os
from core import shell, tool


@tool
def adb_shell(command: str) -> str:
    """Raw adb shell command, full shell syntax. Returns 'disabled' unless ANDROID_ALLOW_SHELL=1. Full device control, last resort."""
    if os.environ.get("ANDROID_ALLOW_SHELL") != "1":
        return "disabled"
    return shell(command)