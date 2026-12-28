"""Minecraft 26.3 Server Management Protocol (MSMP) readiness client.

Uses the dedicated-server WebSocket JSON-RPC endpoint introduced by Mojang.
Only loopback endpoints are accepted because the benchmark topology runs the
server and its synthetic clients on the same runner.
"""
from __future__ import annotations

import ipaddress
import json
import os
import re
import socket
import stat
import time
from pathlib import Path
from urllib.parse import urlsplit

from websockets.sync.client import connect


class ManagementProtocolError(RuntimeError):
    """A non-retryable MSMP schema, authentication, or version mismatch."""


class ManagementProtocolUnavailable(RuntimeError):
    """MSMP is not yet accepting connections; caller may retry."""


def _loopback_endpoint(host: str, port: int) -> str:
    if not isinstance(host, str) or not host.strip():
        raise ValueError("management host must be non-empty")
    if type(port) is not int or not 1 <= port <= 65535:
        raise ValueError("management port must be an integer from 1 to 65535")
    try:
        addresses = {
            ipaddress.ip_address(info[4][0])
            for info in socket.getaddrinfo(host, port, type=socket.SOCK_STREAM)
        }
    except OSError as exc:
        raise ManagementProtocolUnavailable("could not resolve MSMP loopback host") from exc
    if not addresses or any(not address.is_loopback for address in addresses):
        raise ValueError("MSMP benchmark endpoint must resolve exclusively to loopback addresses")
    return f"ws://{host}:{port}/"


def read_credentials(server_root: Path, credential_file="mcrt-management.json"):
    root = Path(server_root).resolve()
    relative = Path(credential_file)
    if relative.is_absolute() or ".." in relative.parts:
        raise ValueError("MSMP credential file must be a safe relative path")
    raw_path = root
    for part in relative.parts:
        raw_path = raw_path / part
        if raw_path.is_symlink():
            raise ValueError("MSMP credential file path may not traverse symlinks")
    path = raw_path.resolve()
    if root not in path.parents or not path.is_file():
        raise ValueError("MSMP credential file is missing or outside the server root")
    try:
        if os.name == "posix" and stat.S_IMODE(path.stat().st_mode) & 0o077:
            raise ValueError("MSMP credential file must be owner-readable only (mode 0600)")
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ValueError(f"MSMP credential file is invalid: {exc}") from exc
    host = data.get("host")
    port = data.get("port")
    secret = data.get("secret")
    if not isinstance(secret, str) or not re.fullmatch(r"[A-Za-z0-9]{40}", secret):
        raise ValueError("MSMP secret must be exactly 40 alphanumeric characters")
    endpoint = _loopback_endpoint(host, port)
    return {"endpoint": endpoint, "secret": secret, "host": host, "port": port}


def probe_server(endpoint, secret, expected_minecraft_version="26.3", expected_protocol=777, timeout=3.0):
    parsed = urlsplit(endpoint)
    if parsed.scheme != "ws" or not parsed.hostname or not parsed.port:
        raise ValueError("MSMP endpoint must be a ws://host:port URL")
    _loopback_endpoint(parsed.hostname, parsed.port)
    if not isinstance(secret, str) or not re.fullmatch(r"[A-Za-z0-9]{40}", secret):
        raise ValueError("MSMP secret must be exactly 40 alphanumeric characters")
    if not isinstance(expected_minecraft_version, str) or not expected_minecraft_version:
        raise ValueError("expected Minecraft version must be non-empty")
    if type(expected_protocol) is not int or expected_protocol < 1:
        raise ValueError("expected MSMP game protocol must be a positive integer")

    request = {"jsonrpc": "2.0", "method": "minecraft:server/status", "id": 1}
    started = time.monotonic()
    try:
        with connect(
            endpoint,
            additional_headers={"Authorization": f"Bearer {secret}"},
            subprotocols=["minecraft-v1"],
            open_timeout=timeout,
            close_timeout=timeout,
            max_size=1024 * 1024,
            proxy=None,
        ) as websocket:
            websocket.send(json.dumps(request, separators=(",", ":")))
            response = json.loads(websocket.recv(timeout=timeout))
    except (OSError, TimeoutError, ConnectionError) as exc:
        raise ManagementProtocolUnavailable("MSMP endpoint is not accepting connections") from exc
    except Exception as exc:
        # Do not include the URL or Authorization header in the error text.
        if exc.__class__.__module__.startswith("websockets"):
            raise ManagementProtocolUnavailable("MSMP WebSocket connection failed") from exc
        raise ManagementProtocolError("MSMP returned a malformed JSON-RPC response") from exc

    if not isinstance(response, dict) or response.get("jsonrpc") != "2.0" or response.get("id") != 1:
        raise ManagementProtocolError("MSMP response does not match JSON-RPC request")
    if "error" in response:
        raise ManagementProtocolError("MSMP rejected the status request")
    result = response.get("result")
    if not isinstance(result, dict):
        raise ManagementProtocolError("MSMP status result must be an object")
    version = result.get("version")
    if not isinstance(version, dict):
        raise ManagementProtocolError("MSMP status did not provide a version object")
    actual_version = version.get("name")
    actual_protocol = version.get("protocol")
    if actual_version != expected_minecraft_version:
        raise ManagementProtocolError(
            f"Minecraft version mismatch: expected {expected_minecraft_version}, observed {actual_version}"
        )
    if type(actual_protocol) is not int or actual_protocol != expected_protocol:
        raise ManagementProtocolError(
            f"Minecraft protocol mismatch: expected {expected_protocol}, observed {actual_protocol}"
        )
    if result.get("started") is not True:
        raise ManagementProtocolUnavailable("MSMP server status does not report started=true")
    players = result.get("players")
    if not isinstance(players, list):
        raise ManagementProtocolError("MSMP status players must be an array")
    for index, player in enumerate(players):
        if not isinstance(player, dict) or not isinstance(player.get("id"), str) or not isinstance(player.get("name"), str):
            raise ManagementProtocolError(f"MSMP status players[{index}] is invalid")
    return {
        "ready": True,
        "minecraft_version": actual_version,
        "minecraft_protocol": actual_protocol,
        "started": True,
        "players": players,
        "player_count": len(players),
        "probe_elapsed_seconds": time.monotonic() - started,
        "protocol": "minecraft-server-management-v3.1.0",
    }


def wait_for_server(
    credentials,
    expected_minecraft_version="26.3",
    expected_protocol=777,
    timeout_seconds=120,
    poll_seconds=1.0,
    process=None,
):
    if type(timeout_seconds) not in (int, float) or timeout_seconds <= 0:
        raise ValueError("MSMP startup timeout must be positive")
    if type(poll_seconds) not in (int, float) or poll_seconds <= 0:
        raise ValueError("MSMP polling interval must be positive")
    deadline = time.monotonic() + timeout_seconds
    last_error = None
    while time.monotonic() < deadline:
        if process is not None and process.poll() is not None:
            raise ManagementProtocolError(
                f"server exited before MSMP readiness (exit {process.returncode})"
            )
        try:
            return probe_server(
                credentials["endpoint"],
                credentials["secret"],
                expected_minecraft_version,
                expected_protocol,
                timeout=min(3.0, max(0.25, deadline - time.monotonic())),
            )
        except ManagementProtocolError:
            raise
        except ManagementProtocolUnavailable as exc:
            last_error = exc
            time.sleep(min(poll_seconds, max(0.0, deadline - time.monotonic())))
    raise TimeoutError("MSMP server did not become ready before the startup deadline") from last_error
