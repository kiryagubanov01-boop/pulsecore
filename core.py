from __future__ import annotations

import json
import os
import platform
import tempfile
import time
from dataclasses import dataclass, field
from pathlib import Path

import psutil

from licensing import config_dir

HEAVY_APPS = {
    "chrome", "chromium", "firefox", "brave", "opera", "msedge", "yandex",
    "discord", "telegram", "spotify", "steamwebhelper", "epicgameslauncher", "obs",
}
PROTECTED_APPS = {"python", "python3", "pulsecore", "explorer", "winlogon", "system", "init", "launchd"}

CATEGORIES = {
    "Images": {".jpg", ".jpeg", ".png", ".gif", ".webp", ".svg", ".bmp", ".heic"},
    "Documents": {".pdf", ".doc", ".docx", ".txt", ".xlsx", ".pptx", ".csv", ".odt"},
    "Archives": {".zip", ".rar", ".7z", ".tar", ".gz", ".xz", ".bz2"},
    "Installers": {".exe", ".msi", ".deb", ".rpm", ".dmg", ".pkg", ".appimage"},
    "Media": {".mp4", ".mkv", ".avi", ".mov", ".mp3", ".wav", ".flac", ".aac"},
}


@dataclass(frozen=True)
class JunkTarget:
    key: str
    label: str
    path: Path


@dataclass
class JunkPreview:
    target: JunkTarget
    files: list[Path] = field(default_factory=list)
    size: int = 0
    errors: int = 0

    @property
    def count(self) -> int:
        return len(self.files)


@dataclass
class CleanupResult:
    freed_bytes: int = 0
    deleted_items: int = 0
    errors: list[str] = field(default_factory=list)

    def as_dict(self) -> dict:
        return {
            "freed_mb": round(self.freed_bytes / (1024 ** 2), 2),
            "deleted_items": self.deleted_items,
            "errors": self.errors,
        }


@dataclass(frozen=True)
class ProcessInfo:
    pid: int
    name: str
    memory_mb: float


@dataclass
class GameModeResult:
    processes: list[ProcessInfo] = field(default_factory=list)
    closed_apps: int = 0
    freed_bytes: int = 0
    errors: list[str] = field(default_factory=list)

    def as_dict(self) -> dict:
        return {
            "closed_apps": self.closed_apps,
            "freed_ram_mb": round(self.freed_bytes / (1024 ** 2), 1),
            "processes": self.processes,
            "errors": self.errors,
        }


@dataclass
class Move:
    source: Path
    destination: Path


@dataclass
class SortResult:
    moves: list[Move] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)

    @property
    def moved(self) -> int:
        return len(self.moves)


class SystemCore:
    def __init__(self) -> None:
        self.os_type = platform.system()
        psutil.cpu_percent(None)

    def get_system_stats(self) -> dict:
        cpu_percent = psutil.cpu_percent(None)
        ram = psutil.virtual_memory()
        disk_path = self._disk_path()
        try:
            disk = psutil.disk_usage(disk_path)
            disk_free = round(disk.free / (1024 ** 3), 2)
            disk_total = round(disk.total / (1024 ** 3), 2)
            disk_percent = int(disk.percent)
        except OSError:
            disk_free, disk_total, disk_percent = 0.0, 0.0, 0
        return {
            "os": "macOS" if self.os_type == "Darwin" else self.os_type,
            "cpu": cpu_percent,
            "ram_used_gb": round(ram.used / (1024 ** 3), 2),
            "ram_total_gb": round(ram.total / (1024 ** 3), 2),
            "ram_percent": ram.percent,
            "disk_free_gb": disk_free,
            "disk_total_gb": disk_total,
            "disk_percent": disk_percent,
            "disk_path": disk_path,
        }

    def _disk_path(self) -> str:
        if os.name == "nt":
            return os.getenv("SystemDrive", "C:") + os.sep
        return "/"

    def get_junk_targets(self) -> list[JunkTarget]:
        targets: list[JunkTarget] = []
        temp_path = Path(tempfile.gettempdir())
        if temp_path.exists():
            targets.append(JunkTarget("temp", "Системные временные файлы", temp_path))

        home = Path.home()
        if self.os_type == "Linux":
            candidates = [
                ("thumbnails", "Миниатюры", home / ".cache" / "thumbnails"),
                ("chrome", "Кэш Chrome", home / ".cache" / "google-chrome" / "Default" / "Code Cache"),
                ("chromium", "Кэш Chromium", home / ".cache" / "chromium" / "Default" / "Code Cache"),
                ("firefox", "Кэш Firefox", home / ".cache" / "mozilla" / "firefox"),
            ]
        elif self.os_type == "Windows":
            local = os.getenv("LOCALAPPDATA")
            local_app = Path(local) if local else None
            candidates = []
            if local_app:
                candidates = [
                    ("app_temp", "Временные файлы приложений", local_app / "Temp"),
                    ("chrome", "Кэш Chrome", local_app / "Google" / "Chrome" / "User Data" / "Default" / "Code Cache"),
                    ("edge", "Кэш Edge", local_app / "Microsoft" / "Edge" / "User Data" / "Default" / "Code Cache"),
                    ("yandex", "Кэш Яндекс.Браузера", local_app / "Yandex" / "YandexBrowser" / "User Data" / "Default" / "Code Cache"),
                ]
            windows_temp = Path("C:/Windows/Temp")
            if windows_temp.exists():
                candidates.append(("win_temp", "Системный кэш Windows", windows_temp))
        elif self.os_type == "Darwin":
            caches = home / "Library" / "Caches"
            candidates = [
                ("user_caches", "Пользовательский кэш", caches),
                ("chrome", "Кэш Chrome", home / "Library" / "Caches" / "Google" / "Chrome"),
            ]
        else:
            candidates = []

        for key, label, path in candidates:
            if path.exists() and not path.is_symlink():
                targets.append(JunkTarget(key, label, path))

        unique: dict[Path, JunkTarget] = {}
        for target in targets:
            unique.setdefault(target.path.resolve(), target)
        return sorted(unique.values(), key=lambda item: item.label)

    def scan_junk(self, older_than_hours: int = 24, max_files: int = 20000) -> dict[str, JunkPreview]:
        cutoff = time.time() - max(0, older_than_hours) * 3600
        previews: dict[str, JunkPreview] = {}
        for target in self.get_junk_targets():
            preview = JunkPreview(target=target)
            for root, dirs, files in os.walk(target.path, followlinks=False):
                dirs[:] = [name for name in dirs if not (Path(root) / name).is_symlink()]
                if len(preview.files) >= max_files:
                    break
                for name in files:
                    file_path = Path(root) / name
                    try:
                        if file_path.is_symlink():
                            continue
                        stat = file_path.stat()
                        if stat.st_mtime > cutoff:
                            continue
                        preview.files.append(file_path)
                        preview.size += stat.st_size
                    except OSError:
                        preview.errors += 1
            previews[target.key] = preview
        return previews

    def clean_junk(self, previews: dict[str, JunkPreview] | None = None, older_than_hours: int = 24) -> CleanupResult:
        result = CleanupResult()
        selected = previews if previews is not None else self.scan_junk(older_than_hours)
        for preview in selected.values():
            removed_dirs: set[Path] = set()
            for file_path in preview.files:
                try:
                    size = file_path.stat().st_size
                    file_path.unlink()
                    result.freed_bytes += size
                    result.deleted_items += 1
                    removed_dirs.add(file_path.parent)
                except OSError as error:
                    result.errors.append(f"{file_path.name}: {error.strerror or error}")
            protected = {preview.target.path.resolve() for preview in selected.values()}
            for directory in sorted(removed_dirs, key=lambda path: len(path.parts), reverse=True):
                if directory.resolve() in protected:
                    continue
                try:
                    directory.rmdir()
                except OSError:
                    pass
        return result

    def find_heavy_processes(self) -> list[ProcessInfo]:
        found: list[ProcessInfo] = []
        own_pid = os.getpid()
        parent_pid = os.getppid()
        for proc in psutil.process_iter(["pid", "name", "memory_info"]):
            try:
                pid = proc.info["pid"]
                name = (proc.info["name"] or "").lower().removesuffix(".exe")
                if not name or name in PROTECTED_APPS or pid in (own_pid, parent_pid):
                    continue
                if any(name == app or name.startswith(app + "_") for app in HEAVY_APPS):
                    memory = proc.info["memory_info"].rss if proc.info["memory_info"] else 0
                    found.append(ProcessInfo(pid, name, memory / (1024 ** 2)))
            except (psutil.NoSuchProcess, psutil.AccessDenied, psutil.ZombieProcess):
                continue
        return sorted(found, key=lambda item: item.memory_mb, reverse=True)

    def activate_game_mode(self, pids: list[int] | None = None, dry_run: bool = False) -> GameModeResult:
        result = GameModeResult()
        candidates = self.find_heavy_processes()
        if pids is not None:
            allowed = {item.pid for item in candidates}
            selected = [item for item in candidates if item.pid in set(pids) & allowed]
        else:
            selected = candidates
        result.processes = selected
        if dry_run:
            result.freed_bytes = sum(item.memory_mb * 1024 ** 2 for item in selected)
            return result
        own_pid = os.getpid()
        for item in selected:
            if item.pid == own_pid:
                continue
            try:
                proc = psutil.Process(item.pid)
                proc.terminate()
                try:
                    proc.wait(timeout=2)
                except psutil.TimeoutExpired:
                    proc.kill()
                    proc.wait(timeout=2)
                result.closed_apps += 1
                result.freed_bytes += item.memory_mb * 1024 ** 2
            except (psutil.NoSuchProcess, psutil.AccessDenied, psutil.ZombieProcess, psutil.TimeoutExpired) as error:
                result.errors.append(f"{item.name} ({item.pid}): {error}")
        return result

    def downloads_path(self) -> Path:
        return Path.home() / "Downloads"

    def plan_downloads(self) -> SortResult:
        result = SortResult()
        downloads = self.downloads_path()
        if not downloads.exists():
            return result
        for item in sorted(downloads.iterdir(), key=lambda path: path.name.lower()):
            if not item.is_file() or item.is_symlink():
                continue
            extension = item.suffix.lower()
            for folder_name, extensions in CATEGORIES.items():
                if extension not in extensions:
                    continue
                target_dir = downloads / folder_name
                destination = target_dir / item.name
                counter = 1
                while destination.exists():
                    destination = target_dir / f"{item.stem}_{counter}{item.suffix}"
                    counter += 1
                result.moves.append(Move(item, destination))
                break
        return result

    def sort_downloads(self, dry_run: bool = False) -> SortResult:
        result = self.plan_downloads()
        if dry_run:
            return result
        successful: list[Move] = []
        for move in result.moves:
            try:
                move.destination.parent.mkdir(parents=True, exist_ok=True)
                move.source.rename(move.destination)
                successful.append(move)
            except OSError as error:
                result.errors.append(f"{move.source.name}: {error.strerror or error}")
        result.moves = successful
        if successful:
            self._append_sort_history(successful)
        return result

    def _history_path(self) -> Path:
        return config_dir() / "sort_history.json"

    def _append_sort_history(self, moves: list[Move]) -> None:
        path = self._history_path()
        path.parent.mkdir(parents=True, exist_ok=True)
        try:
            history = json.loads(path.read_text(encoding="utf-8"))
            if not isinstance(history, list):
                history = []
        except (OSError, ValueError):
            history = []
        history.append(
            {
                "at": int(time.time()),
                "moves": [{"from": str(move.source), "to": str(move.destination)} for move in moves],
            }
        )
        path.write_text(json.dumps(history[-20:], ensure_ascii=False, indent=2), encoding="utf-8")

    def can_undo_sort(self) -> bool:
        try:
            history = json.loads(self._history_path().read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return False
        return bool(history) and bool(history[-1].get("moves"))

    def undo_last_sort(self) -> tuple[int, list[str]]:
        path = self._history_path()
        try:
            history = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return 0, ["История сортировки недоступна"]
        if not history:
            return 0, ["Нет операций для отмены"]
        entry = history.pop()
        undone = 0
        errors: list[str] = []
        for move in entry.get("moves", []):
            source = Path(move["from"])
            destination = Path(move["to"])
            try:
                if destination.exists() and not source.exists():
                    destination.rename(source)
                    undone += 1
            except OSError as error:
                errors.append(f"{destination.name}: {error.strerror or error}")
        try:
            path.write_text(json.dumps(history, ensure_ascii=False, indent=2), encoding="utf-8")
        except OSError as error:
            errors.append(str(error))
        return undone, errors
