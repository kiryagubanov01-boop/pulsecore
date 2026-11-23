import os, platform, shutil, tempfile
from pathlib import Path
import psutil

class SystemCore:
    def __init__(self):
        self.os_type = platform.system()
        self.heavy_apps = {
            "chrome", "chromium", "firefox", "brave", "opera", "msedge", "yandex",
            "discord", "telegram", "spotify", "steamwebhelper", "epicgameslauncher", "obs"
        }

    def get_system_stats(self) -> dict:
        cpu_percent = psutil.cpu_percent(interval=0.3)
        ram = psutil.virtual_memory()
        disk_path = "C:/" if self.os_type == "Windows" else "/"
        disk = psutil.disk_usage(disk_path)
        return {
            "os": "macOS" if self.os_type == "Darwin" else self.os_type,
            "cpu": cpu_percent,
            "ram_used_gb": round(ram.used / (1024 ** 3), 2),
            "ram_total_gb": round(ram.total / (1024 ** 3), 2),
            "ram_percent": ram.percent,
            "disk_free_gb": round(disk.free / (1024 ** 3), 2),
        }

    def get_junk_paths(self) -> list[Path]:
        paths = [Path(tempfile.gettempdir())]
        home = Path.home()

        if self.os_type == "Linux":
            paths.extend([
                home / ".cache" / "thumbnails",
                home / ".cache" / "google-chrome" / "Default" / "Cache",
                home / ".cache" / "chromium" / "Default" / "Cache",
                home / ".cache" / "mozilla" / "firefox",
            ])
        elif self.os_type == "Windows":
            local_app = os.getenv("LOCALAPPDATA")
            if local_app:
                la = Path(local_app)
                paths.extend([
                    la / "Temp",
                    la / "Google" / "Chrome" / "User Data" / "Default" / "Cache",
                    la / "Microsoft" / "Edge" / "User Data" / "Default" / "Cache",
                    la / "Yandex" / "YandexBrowser" / "User Data" / "Default" / "Cache",
                ])
            win_temp = Path("C:/Windows/Temp")
            if win_temp.exists():
                paths.append(win_temp)
        elif self.os_type == "Darwin":
            lib_cache = home / "Library" / "Caches"
            paths.extend([
                lib_cache,
                lib_cache / "Google" / "Chrome",
            ])

        return [p for p in paths if p.exists()]

    def scan_junk(self) -> float:
        total_bytes = 0
        for folder in self.get_junk_paths():
            for root, dirs, files in os.walk(folder):
                for file in files:
                    file_path = Path(root) / file
                    try:
                        if not file_path.is_symlink():
                            total_bytes += file_path.stat().st_size
                    except (PermissionError, FileNotFoundError, OSError):
                        continue
        return round(total_bytes / (1024 ** 2), 2)

    def clean_junk(self) -> dict:
        freed_bytes = 0
        deleted_files = 0
        for folder in self.get_junk_paths():
            for item in folder.iterdir():
                try:
                    if item.is_file() or item.is_symlink():
                        size = item.stat().st_size
                        item.unlink()
                        freed_bytes += size
                        deleted_files += 1
                    elif item.is_dir():
                        size = sum(f.stat().st_size for f in item.glob("**/*") if f.is_file())
                        shutil.rmtree(item)
                        freed_bytes += size
                        deleted_files += 1
                except (PermissionError, FileNotFoundError, OSError):
                    continue
        return {
            "freed_mb": round(freed_bytes / (1024 ** 2), 2),
            "deleted_items": deleted_files
        }

    def activate_game_mode(self) -> dict:
        closed_count = 0
        freed_ram_bytes = 0
        my_pid = os.getpid()

        for proc in psutil.process_iter(["pid", "name", "memory_info"]):
            try:
                if proc.info["pid"] == my_pid:
                    continue
                pname = (proc.info["name"] or "").lower().replace(".exe", "")
                if any(app in pname for app in self.heavy_apps):
                    mem = proc.info["memory_info"].rss if proc.info["memory_info"] else 0
                    proc.terminate()
                    freed_ram_bytes += mem
                    closed_count += 1
            except (psutil.NoSuchProcess, psutil.AccessDenied, psutil.ZombieProcess):
                continue

        return {
            "closed_apps": closed_count,
            "freed_ram_mb": round(freed_ram_bytes / (1024 ** 2), 1)
        }

    def sort_downloads(self) -> int:
        downloads = Path.home() / "Downloads"
        if not downloads.exists():
            return 0
        categories = {
            "Картинки": {".jpg", ".jpeg", ".png", ".gif", ".webp", ".svg"},
            "Документы": {".pdf", ".doc", ".docx", ".txt", ".xlsx", ".pptx", ".csv"},
            "Архивы": {".zip", ".rar", ".7z", ".tar", ".gz"},
            "Установщики": {".exe", ".msi", ".deb", ".dmg", ".pkg", ".appimage"},
            "Медиа": {".mp4", ".mkv", ".avi", ".mp3", ".wav", ".flac"}
        }
        moved = 0
        for item in downloads.iterdir():
            if item.is_file():
                ext = item.suffix.lower()
                for folder_name, exts in categories.items():
                    if ext in exts:
                        target_dir = downloads / folder_name
                        target_dir.mkdir(exist_ok=True)
                        dest = target_dir / item.name
                        if not dest.exists():
                            shutil.move(str(item), str(dest))
                            moved += 1
                        break
        return moved

    def verify_key(self, key: str) -> bool:
        parts = key.strip().upper().split("-")
        if len(parts) != 3 or parts != "PULSE" or len(parts) != 4:
            return False
        expected = str(sum(ord(c) for c in parts) * 7)
        if parts == expected:
            (Path.home() / ".pulsecore_pro").write_text(key.strip().upper())
            return True
        return False

    def check_saved_pro(self) -> bool:
        lic = Path.home() / ".pulsecore_pro"
        return lic.exists() and self.verify_key(lic.read_text())
