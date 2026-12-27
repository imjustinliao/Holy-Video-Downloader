"""Start the helper by itself when you sign in, so the line is only pasted once.

    helper.py --autostart on     set it up and start it now
    helper.py --autostart off    stop it and remove it
"""

import os
import plistlib
import shutil
import subprocess
import sys
from pathlib import Path

HELPER = Path(__file__).resolve().parent / "helper.py"
PORT = os.environ.get("HOLY_PORT", "4873")
NAME = "holy-video-downloader" + ("" if PORT == "4873" else f"-{PORT}")
CARRIED = ("HOLY_PORT", "HOLY_FOLDER")


def uv():
    found = os.environ.get("UV") or shutil.which("uv") or str(Path.home() / ".local/bin/uv")
    return str(Path(found).resolve())


def carried():
    return {k: os.environ[k] for k in CARRIED if os.environ.get(k)}


def shell_line():
    """Newest yt-dlp if the network is up, the one already here if not."""
    def quote(text):
        return "'" + str(text).replace("'", "'\\''") + "'"
    run = f"{quote(uv())} run -q"
    tail = f"--script {quote(HELPER)} --no-open"
    return f"{run} --upgrade {tail} || exec {run} {tail}"


def run(*command):
    return subprocess.run(command, capture_output=True).returncode == 0


# -- Mac

def mac_file():
    return Path.home() / "Library/LaunchAgents" / f"com.{NAME}.plist"


def mac(on):
    domain, file = f"gui/{os.getuid()}", mac_file()
    run("launchctl", "bootout", f"{domain}/com.{NAME}")
    if not on:
        file.unlink(missing_ok=True)
        return True
    file.parent.mkdir(parents=True, exist_ok=True)
    file.write_bytes(plistlib.dumps({
        "Label": f"com.{NAME}", "ProgramArguments": ["/bin/sh", "-c", shell_line()],
        "RunAtLoad": True, "EnvironmentVariables": carried(),
    }))
    # A service that was just removed can take a moment to let go.
    for _ in range(5):
        if run("launchctl", "bootstrap", domain, str(file)):
            return True
        subprocess.run(["sleep", "1"])
    return False


# -- Linux

def linux_file():
    return Path.home() / ".config/systemd/user" / f"{NAME}.service"


def linux(on):
    file, unit = linux_file(), f"{NAME}.service"
    if not on:
        run("systemctl", "--user", "disable", "--now", unit)
        file.unlink(missing_ok=True)
        return True
    if not shutil.which("systemctl"):
        return False
    command = shell_line().replace("\\", "\\\\").replace('"', '\\"').replace("%", "%%").replace("$", "$$")
    environment = "".join(f'Environment="{k}={v}"\n' for k, v in carried().items())
    file.parent.mkdir(parents=True, exist_ok=True)
    file.write_text(f"[Unit]\nDescription=Holy Video Downloader\n\n[Service]\n{environment}"
                    f'ExecStart=/bin/sh -c "{command}"\n\n[Install]\nWantedBy=default.target\n')
    return all(run("systemctl", "--user", *step) for step in (["daemon-reload"], ["enable", unit], ["restart", unit]))


# -- Windows

def windows_file():
    return Path(os.environ["APPDATA"]) / "Microsoft/Windows/Start Menu/Programs/Startup" / f"{NAME}.vbs"


def windows_script():
    """A tiny script that starts the helper with no window."""
    run_ = f'""{uv()}"" run -q'
    tail = f'--script ""{HELPER}"" --no-open'
    lines = ['Set shell = CreateObject("WScript.Shell")']
    lines += [f'shell.Environment("Process")("{k}") = "{v}"' for k, v in carried().items()]
    lines += [f'If shell.Run("{run_} --upgrade {tail}", 0, True) <> 0 Then shell.Run "{run_} {tail}", 0, False']
    return "\r\n".join(lines) + "\r\n"


def windows(on):
    file = windows_file()
    if not on:
        file.unlink(missing_ok=True)
        return True
    file.parent.mkdir(parents=True, exist_ok=True)
    file.write_text(windows_script(), encoding="utf-16")
    subprocess.Popen(["wscript", str(file)])
    return True


def switch(on):
    """True if it worked."""
    try:
        return {"darwin": mac, "win32": windows}.get(sys.platform, linux)(on)
    except OSError:
        return False
