from __future__ import annotations

import argparse
import hmac
import html
import json
import os
import signal
import subprocess
import threading
import time
import urllib.parse
import urllib.request
from dataclasses import dataclass
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

MAX_GPU_TEMP = 76
DAY_PROFILE = {"power": "150", "fan": "65", "coff": "135", "threads": "10"}
NIGHT_PROFILE = {"power": "115", "fan": "42", "coff": "100", "threads": "4"}


@dataclass
class Config:
    wallet: str
    worker: str
    password: str
    gpu_host: str
    cpu_host: str
    gpu_binary: Path
    api_url: str
    host: str
    port: int
    panel_token: str
    allow_mining: bool

    @classmethod
    def from_env(cls, args: argparse.Namespace) -> "Config":
        host = args.host or os.getenv("PULSECORE_PANEL_HOST", "127.0.0.1")
        token = args.panel_token or os.getenv("PULSECORE_PANEL_TOKEN", "")
        if host not in ("127.0.0.1", "localhost", "::1") and not token:
            raise SystemExit("Set PULSECORE_PANEL_TOKEN when exposing the panel beyond localhost")
        return cls(
            wallet=os.getenv("PULSECORE_WALLET", "").strip(),
            worker=os.getenv("PULSECORE_WORKER", os.uname().nodename if hasattr(os, "uname") else "worker"),
            password=os.getenv("PULSECORE_POOL_PASSWORD", "x"),
            gpu_host=os.getenv("PULSECORE_GPU_POOL", "zelhash.unmineable.com:3333"),
            cpu_host=os.getenv("PULSECORE_CPU_POOL", "rx.unmineable.com:3333"),
            gpu_binary=Path(os.getenv("PULSECORE_GPU_BINARY", Path(__file__).with_name("miners") / "lolMiner")),
            api_url=os.getenv("PULSECORE_POOL_API", "").strip(),
            host=host,
            port=args.port,
            panel_token=token,
            allow_mining=args.i_own_this_hardware,
        )

    def user(self, suffix: str) -> str:
        return f"TRX:{self.wallet}.{self.worker}_{suffix}#{self.password}"


@dataclass
class MinerState:
    paused: bool = True
    night: bool = False
    gpu_proc: subprocess.Popen | None = None
    cpu_proc: subprocess.Popen | None = None
    start_balance: float | None = None
    last_overheat: float = 0.0


def is_night() -> bool:
    now = datetime.now()
    minutes = now.hour * 60 + now.minute
    return minutes >= 23 * 60 or minutes < 6 * 60 + 30


def get_gpu_info() -> tuple[int, str, str]:
    try:
        output = subprocess.check_output(
            [
                "nvidia-smi",
                "--query-gpu=temperature.gpu,power.draw,fan.speed",
                "--format=csv,noheader,nounits",
            ],
            encoding="utf-8",
            timeout=5,
        )
        temperature, power, fan = (part.strip() for part in output.split(",")[:3])
        return int(float(temperature)), f"{power}W", f"{fan}%"
    except (OSError, ValueError, subprocess.SubprocessError):
        return 0, "N/A", "N/A"


def get_pool_stats(config: Config) -> tuple[float | None, float | None]:
    if not config.api_url:
        return None, None
    try:
        request = urllib.request.Request(config.api_url, headers={"User-Agent": "PulseCore/1.0"})
        with urllib.request.urlopen(request, timeout=10) as response:
            payload = json.loads(response.read().decode("utf-8"))
        data = payload.get("data", payload)
        if not isinstance(data, dict):
            return None, None
        balance = float(data.get("balance", 0.0))
        paid = float(data.get("paid", 0.0))
        return balance, paid
    except (OSError, ValueError, TypeError):
        return None, None


def set_power_limit(limit: str) -> None:
    subprocess.run(
        ["nvidia-smi", "-pl", limit],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        check=False,
        timeout=5,
    )


def stop_procs(state: MinerState) -> None:
    for process in (state.gpu_proc, state.cpu_proc):
        if process is not None and process.poll() is None:
            process.terminate()
            try:
                process.wait(timeout=4)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait(timeout=4)
    state.gpu_proc = None
    state.cpu_proc = None


def start_profile(config: Config, state: MinerState, night: bool) -> str | None:
    stop_procs(state)
    if not config.allow_mining or not config.wallet:
        return "Майнинг отключён: укажите кошелёк и подтвердите право на использование оборудования"
    if not config.gpu_binary.is_file():
        return f"Не найден исполняемый файл майнера: {config.gpu_binary}"
    state.night = night
    profile = NIGHT_PROFILE if night else DAY_PROFILE
    try:
        set_power_limit(profile["power"])
    except (OSError, subprocess.SubprocessError):
        pass
    gpu_command = [
        "nice", "-n", "19", str(config.gpu_binary), "--algo", "FLUX",
        "--coff", profile["coff"], "--fan", profile["fan"],
        "--pool", f"stratum+tcp://{config.gpu_host}", "--user", config.user("gpu"),
    ]
    cpu_command = [
        "nice", "-n", "19", "xmrig", "-o", config.cpu_host, "-a", "rx", "-k",
        "-u", config.user("cpu"), f"--threads={profile['threads']}",
    ]
    try:
        state.gpu_proc = subprocess.Popen(gpu_command, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        state.cpu_proc = subprocess.Popen(cpu_command, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except OSError as error:
        stop_procs(state)
        return f"Не удалось запустить майнер: {error}"
    state.paused = False
    return None


def render_page(config: Config, state: MinerState, error: str = "") -> str:
    temp, power, fan = get_gpu_info()
    balance, paid = get_pool_stats(config)
    balance_text = f"{balance:.5f} TRX" if balance is not None else "не доступно"
    paid_text = f"{paid:.2f} TRX" if paid is not None else "не доступно"
    status = "ПАУЗА" if state.paused else ("НОЧНОЙ ПРОФИЛЬ" if state.night else "ДНЕВНОЙ ПРОФИЛЬ")
    token = f"?token={urllib.parse.quote(config.panel_token)}" if config.panel_token else ""
    error_html = f"<p class=error>{html.escape(error)}</p>" if error else ""
    return (
        "<!doctype html><html lang=ru><head><meta charset=utf-8>"
        "<meta name=viewport content=width=device-width,initial-scale=1>"
        "<title>PulseCore Farm</title><style>"
        "body{background:#0f121b;color:#e8edf6;font-family:sans-serif;padding:24px;text-align:center}"
        ".card{background:#191e2b;padding:24px;border-radius:16px;max-width:420px;margin:auto}"
        ".btn{display:inline-block;padding:12px 20px;margin:6px;border-radius:9px;"
        "text-decoration:none;font-weight:bold;background:#00e5ff;color:#0b0d14}"
        ".danger{background:#ff5252;color:#fff}.muted{color:#8793a8}.error{color:#ff8a80}"
        "</style></head><body><div class=card><h2>PulseCore Farm</h2>"
        f"<p>Статус: <b>{status}</b></p><p>GPU: <b>{temp}C</b> "
        f"<span class=muted>({html.escape(power)}, кулер {html.escape(fan)})</span></p>"
        f"<p>Баланс: <b>{balance_text}</b></p><p>Выплачено: <b>{paid_text}</b></p>"
        f"{error_html}"
        f"<a class=btn href=/start{token}>Старт</a>"
        f"<a class='btn danger' href=/pause{token}>Пауза</a>"
        f"<a class='btn' style='background:#2b3242;color:#e8edf6' href=/{token}>Обновить</a>"
        "</div></body></html>"
    )


def make_handler(config: Config, state: MinerState):
    class WebPanel(BaseHTTPRequestHandler):
        def log_message(self, format: str, *args) -> None:
            return None

        def is_authorized(self) -> bool:
            if not config.panel_token:
                return True
            query = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)
            supplied = query.get("token", [""])[0]
            return hmac.compare_digest(supplied, config.panel_token)

        def respond(self, body: str, status: int = 200) -> None:
            self.send_response(status)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body.encode("utf-8"))

        def do_GET(self) -> None:
            if not self.is_authorized():
                self.respond("Не авторизован", 401)
                return
            route = urllib.parse.urlparse(self.path).path
            error = ""
            if route == "/pause":
                stop_procs(state)
                state.paused = True
            elif route == "/start":
                error = start_profile(config, state, is_night()) or ""
            self.respond(render_page(config, state, error))

    return WebPanel


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="PulseCore Farm monitoring panel")
    parser.add_argument("--host", default=None, help="Panel bind address (localhost by default)")
    parser.add_argument("--port", type=int, default=int(os.getenv("PULSECORE_PANEL_PORT", "8899")))
    parser.add_argument("--panel-token", default="", help="Token for remote access")
    parser.add_argument("--start", action="store_true", help="Start mining immediately")
    parser.add_argument(
        "--i-own-this-hardware",
        action="store_true",
        help="Explicit consent to run mining processes on this machine",
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    config = Config.from_env(args)
    if args.start and not config.allow_mining:
        raise SystemExit("Pass --i-own-this-hardware to allow mining on this machine")
    state = MinerState(night=is_night())
    stop_event = threading.Event()

    def shutdown(signum, frame) -> None:
        stop_event.set()

    signal.signal(signal.SIGINT, shutdown)
    signal.signal(signal.SIGTERM, shutdown)

    server = ThreadingHTTPServer((config.host, config.port), make_handler(config, state))
    server.daemon_threads = True
    threading.Thread(target=server.serve_forever, daemon=True).start()
    print(f"PulseCore Farm panel: http://{config.host}:{config.port}")

    if args.start:
        error = start_profile(config, state, state.night)
        if error:
            print(error)

    balance, _ = get_pool_stats(config)
    state.start_balance = balance
    try:
        while not stop_event.is_set():
            if not state.paused:
                night = is_night()
                temperature, power, fan = get_gpu_info()
                if night != state.night:
                    error = start_profile(config, state, night)
                    if error:
                        print(error)
                elif temperature >= MAX_GPU_TEMP:
                    try:
                        set_power_limit(NIGHT_PROFILE["power"])
                    except (OSError, subprocess.SubprocessError):
                        pass
                    if time.time() - state.last_overheat > 300:
                        stop_procs(state)
                        state.paused = True
                        state.last_overheat = time.time()
                        print("Майнинг остановлен: критическая температура GPU")
                current, paid = get_pool_stats(config)
                earned = max(0.0, (current or 0.0) - (state.start_balance or 0.0))
                print(
                    f"[{datetime.now():%H:%M:%S}] GPU {temperature}C ({power}, {fan}) | "
                    f"баланс {current if current is not None else '...'} | "
                    f"за сессию +{earned:.5f} | выплачено {paid if paid is not None else '...'}"
                )
            stop_event.wait(20)
    finally:
        stop_procs(state)
        server.shutdown()
        server.server_close()
        print("PulseCore Farm остановлен")


if __name__ == "__main__":
    main()
