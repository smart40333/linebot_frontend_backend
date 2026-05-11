"""Start a cloudflared tunnel for the LINE bot.

Default formal-test hostname is https://bot.psccbas.com. The LINE Developer
Console webhook URL should be:
    https://bot.psccbas.com/webhook/line-bot

If --hostname is empty, this falls back to a Cloudflare Quick Tunnel and prints
the random https://*.trycloudflare.com URL for temporary dev testing.

Usage:
    python scripts/start_tunnel.py --port 8000 --hostname bot.psccbas.com
    python scripts/start_tunnel.py --port 8000 --hostname ""
"""

from __future__ import annotations

import argparse
import os
import re
import subprocess
import sys
import time
from pathlib import Path


def load_dotenv_if_present() -> None:
    """Load simple KEY=VALUE pairs from project .env without printing secrets."""
    env_path = PROJECT_ROOT / ".env"
    if not env_path.is_file():
        return
    for raw in env_path.read_text(encoding="utf-8", errors="ignore").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        if key and key not in os.environ:
            os.environ[key] = value

PROJECT_ROOT = Path(__file__).resolve().parent.parent

CF_CANDIDATES = [
    Path(os.environ.get("LOCALAPPDATA", ""))
    / "Microsoft/WinGet/Packages/Cloudflare.cloudflared_Microsoft.Winget.Source_8wekyb3d8bbwe/cloudflared.exe",
    Path("C:/Program Files (x86)/cloudflared/cloudflared.exe"),
    Path("C:/Program Files/cloudflared/cloudflared.exe"),
]


def find_cloudflared() -> Path:
    for p in CF_CANDIDATES:
        if p.is_file():
            return p
    raise FileNotFoundError(
        "cloudflared.exe not found. Install with: winget install --id Cloudflare.cloudflared"
    )


URL_RX = re.compile(r"https://[a-z0-9-]+\.trycloudflare\.com", re.IGNORECASE)
CONNECTED_RX = re.compile(
    r"Registered tunnel connection|Updated to new configuration|Connection registered",
    re.IGNORECASE,
)
ERROR_RX = re.compile(
    r"Provided Tunnel token is not valid|failed to unmarshal quick Tunnel|error unmarshaling|ERR ",
    re.IGNORECASE,
)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, default=8000,
                        help="Local port to tunnel (default 8000 = bot webhook).")
    parser.add_argument("--hostname", default="bot.psccbas.com",
                        help="Public hostname to route to the bot. Use empty string for a temporary quick tunnel.")
    parser.add_argument("--log", type=Path, default=PROJECT_ROOT / "logs" / "cf_tunnel.log")
    args = parser.parse_args()

    cf = find_cloudflared()
    load_dotenv_if_present()
    args.log.parent.mkdir(parents=True, exist_ok=True)
    log_f = args.log.open("w", encoding="utf-8")

    hostname = (args.hostname or "").strip()
    public_url: str | None = f"https://{hostname}" if hostname else None
    tunnel_token = (
        os.environ.get("CLOUDFLARED_TUNNEL_TOKEN")
        or os.environ.get("TUNNEL_TOKEN")
        or ""
    ).strip()

    print(f"[tunnel] cloudflared = {cf}")
    print(f"[tunnel] tunneling   → http://localhost:{args.port}")
    if public_url:
        print(f"[tunnel] hostname    → {public_url}")
        print(f"[tunnel] webhook     → {public_url}/webhook/line-bot")
    print(f"[tunnel] log         → {args.log}")

    # cloudflared writes connection info to STDERR. Merge to one stream we
    # both watch (for the URL) and tee into the log file.
    # NOTE: --protocol http2  →  bypass QUIC. Required when the corporate
    # network blocks egress UDP/7844 (we saw this on the prod machine too).
    env = os.environ.copy()
    if hostname:
        if not tunnel_token:
            print("[tunnel] ERROR: fixed hostname requires a Cloudflare named tunnel token.")
            print("[tunnel] Set CLOUDFLARED_TUNNEL_TOKEN in .env, with Public Hostname:")
            print(f"[tunnel]   hostname: {hostname}")
            print(f"[tunnel]   service : http://localhost:{args.port}")
            print("[tunnel] For temporary testing only, run with --hostname \"\" to use Quick Tunnel.")
            log_f.close()
            return 2
        env["TUNNEL_TOKEN"] = tunnel_token
        # Token comes from environment, not command line, so it will not show in process lists.
        cmd = [
            str(cf), "tunnel",
            "--protocol", "http2",
            "--no-autoupdate", "--logfile", str(args.log),
            "run",
        ]
    else:
        # Account-less quick tunnel for temporary dev only. It cannot serve bot.psccbas.com.
        cmd = [
            str(cf), "tunnel",
            "--url", f"http://localhost:{args.port}",
            "--protocol", "http2",
            "--no-autoupdate", "--logfile", str(args.log),
        ]

    proc = subprocess.Popen(
        cmd,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        encoding="utf-8",
        errors="replace",
        bufsize=1,
        env=env,
    )

    started = time.time()
    connected = False
    if public_url:
        (PROJECT_ROOT / "tunnel_url.txt").write_text(public_url, encoding="utf-8")
        print("[tunnel] waiting for cloudflared connection …", flush=True)
    else:
        print("[tunnel] waiting for URL …", flush=True)

    try:
        for line in proc.stdout:  # type: ignore[arg-type]
            log_f.write(line)
            log_f.flush()
            stripped = line.strip()
            if stripped and ERROR_RX.search(stripped):
                print(f"[tunnel] cloudflared: {stripped}", flush=True)
            if not connected and CONNECTED_RX.search(line):
                connected = True
                print("[tunnel] connected to Cloudflare", flush=True)
                if public_url:
                    print(f"[tunnel] public health → {public_url}/health", flush=True)
                    print(f"[tunnel] webhook       → {public_url}/webhook/line-bot", flush=True)
            m = URL_RX.search(line)
            if m and not public_url:
                public_url = m.group(0)
                print()
                print("=" * 64)
                print("  PUBLIC URL  :", public_url)
                print("  WEBHOOK URL :", public_url + "/webhook/line-bot")
                print("=" * 64)
                print(flush=True)
                # write to file for other scripts to pick up
                (PROJECT_ROOT / "tunnel_url.txt").write_text(public_url, encoding="utf-8")
            # bail if quick tunnel cannot produce a URL within 60s
            if not public_url and time.time() - started > 60:
                print("[tunnel] timed out waiting for URL — see log", flush=True)
                break
        proc.wait()
    except KeyboardInterrupt:
        print("\n[tunnel] stopping…")
        proc.terminate()
        try:
            proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            proc.kill()
    finally:
        log_f.close()
    return proc.returncode or 0


if __name__ == "__main__":
    sys.exit(main())
