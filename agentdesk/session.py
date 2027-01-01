"""Find the user's Hyprland session when the environment does not name it.

Some MCP clients start servers with little more than HOME and PATH (Grok Bot's
local connectors do). The systemd user manager knows the session's variables,
because Hyprland exports them there, so missing ones are taken from it.
"""

import json
import os
import subprocess
import sys
from pathlib import Path

from . import config as settings
from .hypr import HyprError, instances

# Only what the desktop and the apps in it need. The user manager's environment
# can hold tokens too; those stay out.
SESSION_KEYS = (
    "DISPLAY", "LANG", "TERMINAL", "GDK_BACKEND", "GDK_SCALE", "MOZ_ENABLE_WAYLAND",
    "ELECTRON_OZONE_PLATFORM_HINT", "OZONE_PLATFORM", "QT_QPA_PLATFORM", "QT_QPA_PLATFORMTHEME",
    "XDG_CONFIG_HOME", "XDG_CURRENT_DESKTOP", "XDG_DATA_DIRS", "XDG_DATA_HOME",
    "XDG_SESSION_DESKTOP", "XDG_SESSION_TYPE",
)


def parse_environment(text):
    """`systemctl show-environment` output as a dict.

    Values with special characters come shell-quoted as $'...'; none of the
    variables used here need those, so they are skipped.
    """
    pairs = (line.partition("=") for line in text.splitlines())
    return {key: value for key, sep, value in pairs if sep and not value.startswith("$'")}


def manager_environment():
    try:
        result = subprocess.run(
            ["systemctl", "--user", "show-environment"], capture_output=True, text=True, timeout=5)
    except (OSError, subprocess.TimeoutExpired):
        return {}
    return parse_environment(result.stdout) if result.returncode == 0 else {}


def own_instance():
    """The running sandbox's instance, which must never be taken for the host."""
    try:
        return json.loads((settings.runtime_dir() / "state.json").read_text()).get("instance")
    except (OSError, ValueError, AttributeError):
        return None


def pick(live, wanted, own):
    """The host among the live instances: the one the user manager names, else
    the only one there is. None when that leaves a choice; never guess."""
    hosts = [i for i in live if i.get("instance") and i["instance"] != own]
    named = [i for i in hosts if i["instance"] == wanted]
    if named:
        return named[0]
    return hosts[0] if len(hosts) == 1 else None


def adopt(env=os.environ):
    """Fill in the session variables that are missing. Returns True when the
    environment names a Hyprland session afterwards."""
    if env.get("HYPRLAND_INSTANCE_SIGNATURE"):
        return True
    runtime = Path(env.get("XDG_RUNTIME_DIR") or f"/run/user/{os.getuid()}")
    if not runtime.is_dir():
        return False
    env["XDG_RUNTIME_DIR"] = str(runtime)
    if not env.get("DBUS_SESSION_BUS_ADDRESS") and (runtime / "bus").is_socket():
        env["DBUS_SESSION_BUS_ADDRESS"] = f"unix:path={runtime / 'bus'}"

    manager = manager_environment()
    for key in SESSION_KEYS:
        if key in manager and not env.get(key):
            env[key] = manager[key]
    try:
        live = instances()
    except OSError as exc:
        raise HyprError("hyprctl not found; is Hyprland installed?") from exc
    host = pick(live, manager.get("HYPRLAND_INSTANCE_SIGNATURE"), own_instance())
    if not host:
        print(f"agentdesk: cannot tell which of {len(live)} Hyprland sessions is yours; "
              "set HYPRLAND_INSTANCE_SIGNATURE and WAYLAND_DISPLAY", file=sys.stderr)
        return False
    env["HYPRLAND_INSTANCE_SIGNATURE"] = host["instance"]
    env["WAYLAND_DISPLAY"] = host["wl_socket"]
    return True
