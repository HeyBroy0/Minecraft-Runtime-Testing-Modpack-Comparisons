#!/usr/bin/env python3
"""Launch a disposable Fabric dedicated server and verify MCRT commands are registered."""
from __future__ import annotations

import argparse
import json
import queue
import re
import subprocess
import threading
import time
from pathlib import Path


READY = re.compile(r"Done \([^)]+\)! For help, type \"help\"")
ACK = "MCRT counters reset."


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--server-root", required=True, type=Path)
    parser.add_argument("--output", default="results/mcrt-server-smoke.json", type=Path)
    parser.add_argument("--startup-timeout", type=int, default=900)
    parser.add_argument("--command-timeout", type=int, default=30)
    args = parser.parse_args()

    server_root = args.server_root.resolve()
    if not (server_root / "start.sh").is_file() or not (server_root / "fabric-server-launcher.jar").is_file():
        raise SystemExit("server root is not a built Fabric dedicated-server pack")

    proc = subprocess.Popen(
        ["bash", "start.sh"],
        cwd=server_root,
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        bufsize=1,
    )
    lines: list[str] = []
    events: queue.Queue[str] = queue.Queue()

    def reader() -> None:
        assert proc.stdout is not None
        for line in proc.stdout:
            lines.append(line)
            events.put(line)

    thread = threading.Thread(target=reader, daemon=True)
    thread.start()
    started = time.monotonic()
    ready = False
    acknowledged = False
    try:
        while time.monotonic() - started < args.startup_timeout:
            if proc.poll() is not None:
                raise RuntimeError(f"server exited before readiness with code {proc.returncode}")
            try:
                line = events.get(timeout=0.25)
            except queue.Empty:
                continue
            if READY.search(line):
                ready = True
                break
        if not ready:
            raise TimeoutError("server did not reach the Minecraft ready line within the startup timeout")

        assert proc.stdin is not None
        proc.stdin.write("mcrt reset\n")
        proc.stdin.flush()
        command_started = time.monotonic()
        while time.monotonic() - command_started < args.command_timeout:
            try:
                line = events.get(timeout=0.25)
            except queue.Empty:
                if proc.poll() is not None:
                    raise RuntimeError(f"server exited during MCRT command check with code {proc.returncode}")
                continue
            if ACK in line:
                acknowledged = True
                break
        if not acknowledged:
            raise TimeoutError("MCRT reset command was not acknowledged; the mod may not have initialized or registered commands")
    finally:
        if proc.poll() is None:
            try:
                assert proc.stdin is not None
                proc.stdin.write("stop\n")
                proc.stdin.flush()
                proc.wait(timeout=60)
            except Exception:
                proc.terminate()
                try:
                    proc.wait(timeout=10)
                except subprocess.TimeoutExpired:
                    proc.kill()
                    proc.wait(timeout=10)
        thread.join(timeout=2)

    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text("".join(lines), encoding="utf-8")
    result = {
        "schema_version": 1,
        "server_ready": ready,
        "mcrt_command_registered": acknowledged,
        "server_exit_code": proc.returncode,
        "server_log_path": str(args.output),
        "minecraft_version": "26.3",
    }
    summary_path = args.output.with_suffix(".summary.json")
    summary_path.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(result, indent=2))
    if not ready or not acknowledged or proc.returncode != 0:
        raise SystemExit("MCRT dedicated-server smoke validation failed")


if __name__ == "__main__":
    main()
