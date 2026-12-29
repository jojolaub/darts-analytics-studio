"""VS Code Live-Preview & Vollbild-Launcher fuer das Darts Analytics Studio.

Verwendung im VS Code Terminal:
    uv run python scripts/vscode_preview.py              # Startet Server fuer VS Code Simple Browser
    uv run python scripts/vscode_preview.py --fullscreen # Startet Server + oeffnet direkt im Vollbild
    uv run python scripts/vscode_preview.py --app        # Startet Server + rahmenloses App-Fenster
"""

from __future__ import annotations

import argparse
import shutil
import signal
import subprocess
import sys
import time
import urllib.error
import urllib.request
import webbrowser
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
APP_PATH = ROOT_DIR / "app" / "dashboard.py"
SILVER_SENTINEL = ROOT_DIR / "data" / "02_silver" / "matches.parquet"

BROWSER_CANDIDATES = [
    Path(r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"),
    Path(r"C:\Program Files\Microsoft\Edge\Application\msedge.exe"),
    Path(r"C:\Program Files\Google\Chrome\Application\chrome.exe"),
    Path(r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe"),
]


def _is_healthy(url: str) -> bool:
    try:
        with urllib.request.urlopen(f"{url}/_stcore/health", timeout=1.5) as resp:
            return int(resp.status) == 200
    except (urllib.error.URLError, TimeoutError, OSError):
        return False


def _find_chromium_browser() -> str | None:
    for candidate in BROWSER_CANDIDATES:
        if candidate.exists():
            return str(candidate)
    for name in ("msedge", "chrome", "google-chrome", "chromium"):
        found = shutil.which(name)
        if found:
            return found
    return None


def _open_preview_window(url: str, fullscreen: bool, app_mode: bool) -> None:
    browser_bin = _find_chromium_browser()
    if browser_bin and (fullscreen or app_mode):
        args = [browser_bin, f"--app={url}"]
        if fullscreen:
            args.append("--start-fullscreen")
        else:
            args.append("--start-maximized")
        subprocess.Popen(args, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        return
    webbrowser.open(url)


def _ensure_silver_data() -> None:
    if SILVER_SENTINEL.exists():
        return
    print("[Preview] Silver-Daten fehlen — fuehre Pipeline aus ...")
    subprocess.run([sys.executable, "-m", "darts_stats.pipeline"], cwd=ROOT_DIR, check=True)


def main() -> int:
    parser = argparse.ArgumentParser(description="Startet das Darts Analytics Dashboard als VS Code Preview.")
    parser.add_argument("--port", type=int, default=8501, help="Lokaler Port (Standard: 8501)")
    parser.add_argument("--fullscreen", action="store_true", help="Oeffnet zusaetzlich im echten Vollbild-App-Fenster")
    parser.add_argument("--app", action="store_true", help="Oeffnet zusaetzlich im rahmenlosen App-Fenster")
    parser.add_argument("--no-browser", action="store_true", help="Nur Server starten (fuer VS Code Simple Browser)")
    args = parser.parse_args()

    url = f"http://localhost:{args.port}"
    _ensure_silver_data()

    proc: subprocess.Popen[bytes] | None = None
    if _is_healthy(url):
        print(f"[Preview] Dashboard laeuft bereits auf {url}")
    else:
        print(f"[Preview] Starte Streamlit Live-Preview auf {url} ...")
        cmd = [
            sys.executable,
            "-m",
            "streamlit",
            "run",
            str(APP_PATH),
            "--server.address=localhost",
            f"--server.port={args.port}",
            "--server.headless=true",
            "--browser.gatherUsageStats=false",
        ]
        proc = subprocess.Popen(cmd, cwd=ROOT_DIR)
        for _ in range(60):
            if _is_healthy(url):
                break
            if proc.poll() is not None:
                print("[Preview] Fehler: Streamlit-Prozess wurde unerwartet beendet.")
                return 1
            time.sleep(0.35)
        else:
            print("[Preview] Timeout beim Warten auf den lokalen Server.")
            proc.terminate()
            return 1

    print()
    print("=" * 68)
    print(f"  DARTS ANALYTICS STUDIO READY:  {url}")
    print("-" * 68)
    print("  VS Code Preview (direkt im Editor):")
    print(f"    -> Strg + Klick auf {url}  ODER")
    print("    -> Strg+Shift+P -> 'Simple Browser: Show' -> URL einfuegen")
    print("  Vollbild:")
    print("    -> Klick auf 'Vollbild' oben rechts im Dashboard (oder F11)")
    print("  Beenden: Strg + C in diesem Terminal")
    print("=" * 68)
    print()

    if args.fullscreen or args.app:
        _open_preview_window(url, fullscreen=args.fullscreen, app_mode=args.app)
    elif not args.no_browser:
        # Im Standard-VS-Code-Modus nicht ungefragt externes Fenster aufreissen,
        # sondern nur bei explizitem --fullscreen / --app; VS Code erkennt die URL im Terminal automatisch.
        pass

    if proc is None:
        return 0

    def _shutdown(_signum: int, _frame: object) -> None:
        if proc.poll() is None:
            proc.terminate()
        raise SystemExit(0)

    signal.signal(signal.SIGINT, _shutdown)
    signal.signal(signal.SIGTERM, _shutdown)
    try:
        return proc.wait()
    except KeyboardInterrupt:
        if proc.poll() is None:
            proc.terminate()
        return 0


if __name__ == "__main__":
    raise SystemExit(main())
