from __future__ import annotations

import argparse
import json
import os
import platform
import shlex
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
VENV = ROOT / "venv"
REQUIREMENTS = ROOT / "requirements.txt"
GUI = ROOT / "gui.py"
MANIFEST = ROOT / ".install_manifest.json"


def python_in_venv() -> Path:
    if os.name == "nt":
        return VENV / "Scripts" / "python.exe"
    return VENV / "bin" / "python"


def run(command: list[str]) -> None:
    subprocess.run([str(part) for part in command], check=True)


def check_python() -> None:
    if sys.version_info < (3, 10):
        raise SystemExit("PulseCore requires Python 3.10 or newer")


def create_venv() -> Path:
    if not python_in_venv().exists():
        print("Creating virtual environment...")
        run([sys.executable, "-m", "venv", str(VENV)])
    return python_in_venv()


def install_dependencies(python: Path) -> None:
    print("Installing dependencies...")
    run([python, "-m", "pip", "install", "--upgrade", "pip"])
    run([python, "-m", "pip", "install", "-r", str(REQUIREMENTS)])


def desktop_entry(python: Path) -> list[Path]:
    apps_dir = Path.home() / ".local" / "share" / "applications"
    apps_dir.mkdir(parents=True, exist_ok=True)
    entry = apps_dir / "PulseCore.desktop"
    entry.write_text(
        "[Desktop Entry]\n"
        "Type=Application\n"
        "Name=PulseCore\n"
        "Comment=System cleanup and performance utility\n"
        f"Exec={shlex.quote(str(python))} {shlex.quote(str(GUI))}\n"
        "Terminal=false\n"
        "Categories=Utility;\n",
        encoding="utf-8",
    )
    entry.chmod(0o755)
    return [entry]


def mac_application(python: Path) -> list[Path]:
    bundle = Path.home() / "Applications" / "PulseCore.app"
    contents = bundle / "Contents"
    launcher_dir = contents / "MacOS"
    launcher_dir.mkdir(parents=True, exist_ok=True)
    launcher = launcher_dir / "PulseCore"
    launcher.write_text(
        "#!/bin/sh\n"
        f'exec "{python}" "{GUI}" "$@"\n',
        encoding="utf-8",
    )
    launcher.chmod(0o755)
    (contents / "Info.plist").write_text(
        "<?xml version=\"1.0\" encoding=\"UTF-8\"?>\n"
        "<!DOCTYPE plist PUBLIC \"-//Apple//DTD PLIST 1.0//EN\" "
        "\"http://www.apple.com/DTDs/PropertyList-1.0.dtd\">\n"
        "<plist version=\"1.0\"><dict>\n"
        "<key>CFBundleName</key><string>PulseCore</string>\n"
        "<key>CFBundleExecutable</key><string>PulseCore</string>\n"
        "<key>CFBundlePackageType</key><string>APPL</string>\n"
        "</dict></plist>\n",
        encoding="utf-8",
    )
    return [bundle]


def windows_shortcut(python: Path) -> list[Path]:
    desktop = Path(os.getenv("USERPROFILE", Path.home())) / "Desktop"
    desktop.mkdir(parents=True, exist_ok=True)
    launcher_python = python.with_name("pythonw.exe")
    if not launcher_python.exists():
        launcher_python = python
    shortcut = desktop / "PulseCore.bat"
    shortcut.write_text(
        "@echo off\n"
        f'start "" "{launcher_python}" "{GUI}" %*\n',
        encoding="utf-8",
    )
    return [shortcut]


def create_shortcuts(python: Path) -> list[Path]:
    system = platform.system()
    if system == "Windows":
        return windows_shortcut(python)
    if system == "Darwin":
        return mac_application(python)
    return desktop_entry(python)


def uninstall() -> None:
    try:
        paths = json.loads(MANIFEST.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        paths = []
    for item in paths:
        path = Path(item)
        if path.is_dir() and not path.is_symlink():
            shutil.rmtree(path, ignore_errors=True)
        elif path.exists():
            path.unlink(missing_ok=True)
    MANIFEST.unlink(missing_ok=True)
    shutil.rmtree(VENV, ignore_errors=True)
    print("PulseCore removed")


def main() -> None:
    parser = argparse.ArgumentParser(description="Install PulseCore in one step")
    parser.add_argument("--no-shortcut", action="store_true", help="Do not create a desktop launcher")
    parser.add_argument("--uninstall", action="store_true", help="Remove PulseCore and its launcher")
    args = parser.parse_args()
    if args.uninstall:
        uninstall()
        return
    check_python()
    python = create_venv()
    install_dependencies(python)
    created: list[str] = []
    if not args.no_shortcut:
        created = [str(path) for path in create_shortcuts(python)]
        print(f"Launcher created: {', '.join(created)}")
    MANIFEST.write_text(json.dumps(created, indent=2), encoding="utf-8")
    print("PulseCore installed. Run it from the desktop launcher or:")
    print(f"  {python} {GUI}")


if __name__ == "__main__":
    main()
