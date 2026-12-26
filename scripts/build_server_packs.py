#!/usr/bin/env python3
"""Build matched local Fabric server packs and a runtime benchmark matrix.

Minecraft files stay on the ephemeral runner. Only the small build manifest,
checksums, logs and measurement results should be uploaded as workflow artifacts.
"""
import argparse
import hashlib
import json
import os
import queue
import re
import shutil
import subprocess
import sys
import threading
import time
import urllib.parse
import urllib.request
from copy import deepcopy
from pathlib import Path

# Direct execution sets sys.path[0] to scripts/, not the repository root.
# Resolve imports relative to this file so the builder works in GitHub Actions
# and when invoked from another working directory.
REPOSITORY_ROOT = Path(__file__).resolve().parents[1]
if str(REPOSITORY_ROOT) not in sys.path:
    sys.path.insert(0, str(REPOSITORY_ROOT))

from adapters.pack_hash import sha256_directory

USER_AGENT = "Minecraft-Runtime-Testing-Modpack-Comparisons/1.0 (GitHub Actions)"
FABRIC_META = "https://meta.fabricmc.net"
MODRINTH_API = "https://api.modrinth.com/v2"
SERVER_ENVIRONMENTS = {
    "client_and_server",
    "server_only",
    "dedicated_server_only",
    "server_only_client_optional",
    "client_or_server",
    "client_or_server_prefers_both",
}


def fetch_json(url):
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(request, timeout=45) as response:
        final_url = urllib.parse.urlparse(response.geturl())
        if final_url.scheme != "https":
            raise ValueError(f"Metadata endpoint redirected to a non-HTTPS URL: {response.geturl()}")
        payload = response.read(8 * 1024 * 1024 + 1)
    if len(payload) > 8 * 1024 * 1024:
        raise ValueError(f"Metadata response is unexpectedly large: {url}")
    return json.loads(payload.decode("utf-8"))


def download_file(url, destination, *, expected_hash=None, algorithm="sha256", allowed_hosts=None):
    parsed = urllib.parse.urlparse(url)
    if parsed.scheme != "https" or not parsed.hostname:
        raise ValueError(f"Downloads must use HTTPS: {url}")
    if allowed_hosts and parsed.hostname not in allowed_hosts:
        raise ValueError(f"Download host is not trusted for this file: {parsed.hostname}")

    destination = Path(destination)
    destination.parent.mkdir(parents=True, exist_ok=True)
    temporary = destination.with_name(destination.name + ".part")
    digest = hashlib.new(algorithm)
    size = 0
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    try:
        with urllib.request.urlopen(request, timeout=90) as response, temporary.open("wb") as output:
            final_host = urllib.parse.urlparse(response.geturl()).hostname
            if allowed_hosts and final_host not in allowed_hosts:
                raise ValueError(f"Download redirected to an untrusted host: {final_host}")
            while True:
                chunk = response.read(1024 * 1024)
                if not chunk:
                    break
                output.write(chunk)
                digest.update(chunk)
                size += len(chunk)
        actual_hash = digest.hexdigest()
        if expected_hash and actual_hash.lower() != expected_hash.lower():
            raise ValueError(
                f"Downloaded file checksum mismatch: expected {expected_hash}, got {actual_hash}"
            )
        if size == 0:
            raise ValueError(f"Downloaded file is empty: {url}")
        temporary.replace(destination)
        return {"sha256" if algorithm == "sha256" else algorithm: actual_hash, "size": size}
    except Exception:
        temporary.unlink(missing_ok=True)
        raise


def verify_fabric_versions(config):
    game = config["minecraft_version"]
    loader_version = config["fabric_loader_version"]
    installer_version = config["fabric_installer_version"]

    games = fetch_json(f"{FABRIC_META}/v2/versions/game")
    if not any(item.get("version") == game and item.get("stable") is True for item in games):
        raise ValueError(f"Minecraft {game} is not listed as a stable Fabric-supported game version.")

    loaders = fetch_json(f"{FABRIC_META}/v2/versions/loader/{urllib.parse.quote(game, safe='')}")
    loader = next(
        (item.get("loader") for item in loaders
         if item.get("loader", {}).get("version") == loader_version),
        None,
    )
    if not loader or loader.get("stable") is not True:
        raise ValueError(f"Fabric Loader {loader_version} is not a stable release for Minecraft {game}.")

    installers = fetch_json(f"{FABRIC_META}/v2/versions/installer")
    installer = next((item for item in installers if item.get("version") == installer_version), None)
    if not installer or installer.get("stable") is not True:
        raise ValueError(f"Fabric Installer {installer_version} is not a stable installer release.")

    return {
        "minecraft_version": game,
        "loader_version": loader_version,
        "loader_stable": loader["stable"],
        "installer_version": installer_version,
        "installer_stable": installer["stable"],
    }


def select_modrinth_file(version, expected, minecraft_version):
    if not isinstance(version, dict):
        raise ValueError("Modrinth version metadata must be a JSON object.")
    if version.get("id") != expected["version_id"]:
        raise ValueError("Modrinth returned a different version ID than the pinned build config.")
    if version.get("project_id") != expected["project_id"]:
        raise ValueError("Modrinth version does not belong to the pinned project ID.")
    if version.get("version_number") != expected["version_number"]:
        raise ValueError("Modrinth version number differs from the pinned build config.")
    if version.get("version_type") != "release":
        raise ValueError("Only a published Modrinth release can be used in the benchmark candidate.")
    if minecraft_version not in version.get("game_versions", []):
        raise ValueError(f"Pinned mod version does not declare Minecraft {minecraft_version} compatibility.")
    if "fabric" not in version.get("loaders", []):
        raise ValueError("Pinned mod version does not declare Fabric loader compatibility.")
    if version.get("environment") not in SERVER_ENVIRONMENTS:
        raise ValueError(
            "Pinned mod version is not declared compatible with dedicated/server-side use: "
            f"{version.get('environment')!r}"
        )
    required = [
        dependency for dependency in version.get("dependencies", [])
        if dependency.get("dependency_type") == "required"
    ]
    if required:
        raise ValueError(
            "Pinned mod version declares required dependencies not listed in this build lock: "
            + ", ".join(str(item.get("project_id") or item.get("version_id")) for item in required)
        )

    files = version.get("files")
    if not isinstance(files, list) or not files:
        raise ValueError("Pinned Modrinth version has no downloadable files.")
    primary = next((item for item in files if item.get("primary") is True), files[0])
    filename = primary.get("filename", "")
    hashes = primary.get("hashes") or {}
    sha512 = hashes.get("sha512", "")
    url = primary.get("url", "")
    parsed = urllib.parse.urlparse(url)
    if not filename.lower().endswith(".jar"):
        raise ValueError("Pinned Modrinth primary file is not a JAR.")
    if not re.fullmatch(r"[0-9a-fA-F]{128}", sha512):
        raise ValueError("Modrinth did not provide a valid SHA-512 hash for the pinned file.")
    if parsed.scheme != "https" or parsed.hostname != "cdn.modrinth.com":
        raise ValueError("Modrinth mod files must be downloaded directly from cdn.modrinth.com over HTTPS.")
    return {
        "project_id": version["project_id"],
        "version_id": version["id"],
        "version_number": version["version_number"],
        "version_type": version["version_type"],
        "environment": version["environment"],
        "filename": filename,
        "url": url,
        "sha512": sha512.lower(),
        "size": primary.get("size"),
        "published_at": version.get("date_published"),
    }


def output_reader(stream, lines, log_path):
    with Path(log_path).open("a", encoding="utf-8", errors="replace") as log:
        for line in iter(stream.readline, ""):
            log.write(line)
            log.flush()
            lines.put(line.rstrip("\r\n"))


def bootstrap_world(server_root, log_path, timeout_seconds):
    """First-boot the vanilla Fabric server, generate spawn chunks, then stop cleanly."""
    command = ["java", "-Xms2G", "-Xmx2G", "-jar", "fabric-server-launcher.jar", "nogui"]
    lines = queue.Queue()
    process = subprocess.Popen(
        command,
        cwd=server_root,
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        bufsize=1,
    )
    reader = threading.Thread(target=output_reader, args=(process.stdout, lines, log_path), daemon=True)
    reader.start()
    ready = False
    tail = []
    deadline = time.monotonic() + timeout_seconds
    try:
        while time.monotonic() < deadline:
            if process.poll() is not None:
                raise RuntimeError(f"Fabric server exited during first boot (exit {process.returncode}).")
            try:
                line = lines.get(timeout=0.5)
            except queue.Empty:
                continue
            tail.append(line)
            tail = tail[-40:]
            if re.search(r"Done \(", line, re.IGNORECASE):
                ready = True
                break
        if not ready:
            raise TimeoutError(
                f"Fabric server did not reach the readiness line within {timeout_seconds}s. "
                + "\n".join(tail[-20:])
            )
        process.stdin.write("save-all flush\n")
        process.stdin.flush()
        time.sleep(2)
        process.stdin.write("stop\n")
        process.stdin.flush()
        try:
            exit_code = process.wait(timeout=180)
        except subprocess.TimeoutExpired as exc:
            raise TimeoutError("Fabric server did not stop cleanly after world generation.") from exc
        if exit_code != 0:
            raise RuntimeError(f"Fabric server exited with code {exit_code} after world generation.")
    finally:
        if process.poll() is None:
            process.terminate()
            try:
                process.wait(timeout=10)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait(timeout=10)
        reader.join(timeout=5)
        for stream in (process.stdin, process.stdout):
            if stream is not None:
                stream.close()


def write_start_script(server_root, java_heap_gb):
    script = (
        "#!/usr/bin/env bash\n"
        "set -euo pipefail\n"
        'cd "$(dirname "$0")"\n'
        f'exec java -Xms{java_heap_gb}G -Xmx{java_heap_gb}G -jar fabric-server-launcher.jar nogui\n'
    )
    path = Path(server_root) / "start.sh"
    path.write_text(script, encoding="utf-8")
    path.chmod(0o755)


def write_server_properties(server_root, config, world_seed):
    settings = config.get("server_properties", {})
    settings = {**settings, "level-name": "world", "level-seed": str(world_seed)}
    lines = [f"{key}={value}" for key, value in settings.items()]
    (Path(server_root) / "server.properties").write_text("\n".join(lines) + "\n", encoding="utf-8")


def write_pack_manifest(server_root, common, mods):
    manifest = {**common, "mods": mods}
    (Path(server_root) / "mcrt-pack-manifest.json").write_text(
        json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )


def make_runtime_matrix(template, output_dir, config, pack_hashes):
    matrix = deepcopy(template)
    configurations = {item.get("id"): item for item in matrix.get("configurations", [])}
    baseline_id = matrix.get("baseline_config")
    candidate_template_id = config["candidate_template_id"]
    if baseline_id not in configurations or candidate_template_id not in configurations:
        raise ValueError("Template matrix must contain its baseline and candidate template configurations.")
    baseline_template = configurations[baseline_id]
    candidate_template = configurations[candidate_template_id]
    common_pack_fields = {
        "server_root": ".",
        "start_command": ["bash", "start.sh"],
        "ready_regex": r"Done \(",
        "startup_timeout_seconds": int(config["server_startup_timeout_seconds"]),
    }
    matrix["configurations"] = [
        {
            "id": baseline_id,
            "description": f"Fabric {config['minecraft_version']} baseline built from pinned official metadata.",
            "domains": baseline_template["domains"],
            "server_pack": {
                **common_pack_fields,
                "source_path": "baseline",
                "sha256": pack_hashes["baseline"],
            },
        },
        {
            "id": config["candidate_id"],
            "description": f"Same Fabric server and world with pinned {config['mod']['name']} candidate only.",
            "domains": candidate_template["domains"],
            "server_pack": {
                **common_pack_fields,
                "source_path": "candidate-lithium",
                "sha256": pack_hashes["candidate-lithium"],
            },
        },
    ]
    return matrix


def build(args):
    if not args.guardian_approved_eula:
        raise SystemExit(
            "Refusing to download or launch Minecraft server software without the required "
            "parent/legal-guardian EULA approval. Review https://www.minecraft.net/en-us/eula first."
        )

    config = json.loads(Path(args.config).read_text(encoding="utf-8"))
    template = json.loads(Path(args.template_matrix).read_text(encoding="utf-8"))
    output_dir = Path(args.output_dir).resolve()
    if output_dir.exists():
        shutil.rmtree(output_dir)
    output_dir.mkdir(parents=True)

    fabric_info = verify_fabric_versions(config)
    mod_cfg = config["mod"]
    version_url = f"{MODRINTH_API}/version/{urllib.parse.quote(mod_cfg['version_id'], safe='')}"
    mod_version = fetch_json(version_url)
    mod_file = select_modrinth_file(mod_version, mod_cfg, config["minecraft_version"])

    launcher_url = (
        f"{FABRIC_META}/v2/versions/loader/"
        f"{urllib.parse.quote(config['minecraft_version'], safe='')}/"
        f"{urllib.parse.quote(config['fabric_loader_version'], safe='')}/"
        f"{urllib.parse.quote(config['fabric_installer_version'], safe='')}/server/jar"
    )
    base = output_dir / "baseline"
    base.mkdir()
    launcher_info = download_file(
        launcher_url,
        base / "fabric-server-launcher.jar",
        allowed_hosts={"meta.fabricmc.net", "maven.fabricmc.net"},
    )
    mod_download = output_dir / "downloads" / mod_file["filename"]
    download_file(
        mod_file["url"],
        mod_download,
        expected_hash=mod_file["sha512"],
        algorithm="sha512",
        allowed_hosts={"cdn.modrinth.com"},
    )

    (base / "mods").mkdir()
    (base / "eula.txt").write_text("# Accepted by an explicitly approved workflow dispatch.\neula=true\n", encoding="utf-8")
    write_start_script(base, int(config["java_heap_gb"]))
    world_seed = str(args.world_seed)
    write_server_properties(base, config, world_seed)
    common_pack_manifest = {
        "schema_version": 1,
        "minecraft_version": config["minecraft_version"],
        "java_version": str(config["java_version"]),
        "loader": "fabric",
        "fabric_loader_version": config["fabric_loader_version"],
        "fabric_installer_version": config["fabric_installer_version"],
        "world_seed": world_seed,
        "benchmark_scope": "dedicated-server",
        "start_command": ["bash", "start.sh"],
    }

    bootstrap_world(
        base,
        output_dir / "bootstrap-server.log",
        int(config["bootstrap_timeout_seconds"]),
    )
    world = base / "world"
    if not world.is_dir():
        raise RuntimeError("Fabric server reached readiness but did not create the expected world directory.")
    # Bootstrap logs are not part of either measured configuration.
    shutil.rmtree(base / "logs", ignore_errors=True)
    shutil.rmtree(base / "crash-reports", ignore_errors=True)
    write_pack_manifest(base, common_pack_manifest, [])

    candidate = output_dir / "candidate-lithium"
    shutil.copytree(base, candidate)
    (candidate / "mods").mkdir(exist_ok=True)
    shutil.copy2(mod_download, candidate / "mods" / mod_file["filename"])
    shutil.rmtree(output_dir / "downloads", ignore_errors=True)
    write_pack_manifest(candidate, common_pack_manifest, [{
        "name": mod_cfg["name"],
        "project_id": mod_file["project_id"],
        "version_id": mod_file["version_id"],
        "version_number": mod_file["version_number"],
        "filename": mod_file["filename"],
        "sha512": mod_file["sha512"],
        "source": "Modrinth",
        "url": f"https://modrinth.com/mod/{mod_cfg['slug']}/version/{mod_file['version_id']}",
    }])

    pack_hashes = {
        "baseline": sha256_directory(base),
        "candidate-lithium": sha256_directory(candidate),
    }
    matrix = make_runtime_matrix(template, output_dir, config, pack_hashes)
    matrix_path = output_dir / "server-matrix.json"
    matrix_path.write_text(json.dumps(matrix, indent=2) + "\n", encoding="utf-8")

    world_hash = sha256_directory(world)
    build_manifest = {
        "schema_version": 1,
        "source_revision": args.source_revision,
        "minecraft_version": config["minecraft_version"],
        "java_version": str(config["java_version"]),
        "fabric": fabric_info,
        "fabric_server_launcher": {
            "url": launcher_url,
            "sha256": launcher_info["sha256"],
            "size": launcher_info["size"],
        },
        "world_seed": world_seed,
        "world_sha256": world_hash,
        "candidate_mod": {
            key: mod_file[key]
            for key in ("project_id", "version_id", "version_number", "filename", "sha512", "size", "published_at")
        },
        "packs": {
            "baseline": {"path": "baseline/ (runner-local only)", "tree_sha256": pack_hashes["baseline"]},
            "candidate_lithium": {"path": "candidate-lithium/ (runner-local only)", "tree_sha256": pack_hashes["candidate-lithium"]},
        },
        "artifact_policy": "Server files and modded packs remain on the ephemeral runner; they are not uploaded.",
        "eula_gate": "Parent/legal-guardian approval was explicitly confirmed at workflow dispatch.",
    }
    (output_dir / "build-manifest.json").write_text(
        json.dumps(build_manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    print(json.dumps({
        "minecraft_version": config["minecraft_version"],
        "fabric_loader_version": config["fabric_loader_version"],
        "fabric_installer_version": config["fabric_installer_version"],
        "candidate_mod": mod_file["version_number"],
        "world_sha256": world_hash,
        "pack_hashes": pack_hashes,
        "matrix": str(matrix_path),
    }, indent=2))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", default="configs/server-build.json")
    parser.add_argument("--template-matrix", default="configs/server-matrix.json")
    parser.add_argument("--output-dir", default="build/server-packs")
    parser.add_argument("--world-seed", default="20261226")
    parser.add_argument("--source-revision", default="unknown")
    parser.add_argument(
        "--guardian-approved-eula",
        action="store_true",
        help="Use only after a parent/legal guardian has reviewed and approved Minecraft EULA acceptance.",
    )
    args = parser.parse_args()
    build(args)


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print(f"server pack build error: {exc}", file=sys.stderr)
        raise
