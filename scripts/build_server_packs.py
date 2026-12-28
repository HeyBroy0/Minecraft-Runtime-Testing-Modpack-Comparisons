#!/usr/bin/env python3
"""Build matched local Fabric server packs and a runtime benchmark matrix.

Minecraft files stay on the ephemeral runner. Only the small build manifest,
checksums, logs and measurement results should be uploaded as workflow artifacts.
"""
import argparse
import hashlib
import secrets
import string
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
import zipfile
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
    version_type = version.get("version_type")
    if version_type == "release":
        pass
    elif version_type in {"alpha", "beta"} and expected.get("allow_prerelease") is True:
        # Prereleases are allowed only when the immutable version ID, project,
        # version number, game version, loader and file digest are all pinned.
        pass
    else:
        raise ValueError(
            "Only a stable release is accepted unless this exact prerelease pin "
            "explicitly sets allow_prerelease=true."
        )
    if minecraft_version not in version.get("game_versions", []):
        raise ValueError(f"Pinned mod version does not declare Minecraft {minecraft_version} compatibility.")
    if "fabric" not in version.get("loaders", []):
        raise ValueError("Pinned mod version does not declare Fabric loader compatibility.")
    if version.get("environment") not in SERVER_ENVIRONMENTS:
        raise ValueError(
            "Pinned mod version is not declared compatible with dedicated/server-side use: "
            f"{version.get('environment')!r}"
        )
    provided_dependencies = set(expected.get("provided_dependency_ids", []))
    required = [
        dependency for dependency in version.get("dependencies", [])
        if dependency.get("dependency_type") == "required"
        and dependency.get("project_id") not in provided_dependencies
        and dependency.get("version_id") not in provided_dependencies
    ]
    if required:
        raise ValueError(
            "Pinned mod version declares required dependencies not included in the common pack: "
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
            # Drain queued output before checking process.poll(): a short-lived
            # failed server can exit after writing its useful diagnostics.
            try:
                line = lines.get(timeout=0.25)
                tail.append(line)
                tail = tail[-80:]
                if re.search(r"Done \\(", line, re.IGNORECASE):
                    ready = True
                    break
                continue
            except queue.Empty:
                pass
            if process.poll() is not None:
                # Give the reader one final opportunity to enqueue buffered lines.
                time.sleep(0.1)
                while True:
                    try:
                        tail.append(lines.get_nowait())
                    except queue.Empty:
                        break
                tail = tail[-80:]
                raise RuntimeError(
                    f"Fabric server exited during first boot (exit {process.returncode}). "
                    "Last server log lines:\\n" + "\\n".join(tail[-50:])
                )
        if not ready:
            raise TimeoutError(
                f"Fabric server did not reach the readiness line within {timeout_seconds}s. "
                + "\\n".join(tail[-40:])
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


def prepare_management_server_config(config):
    """Generate a private, loopback-only MSMP credential for an ephemeral pack."""
    management = config.get("management_server")
    if management is None:
        return None
    if not isinstance(management, dict) or management.get("enabled") is not True:
        raise ValueError("management_server must be omitted or set enabled=true")
    alphabet = string.ascii_letters + string.digits
    management["host"] = management.get("host", "127.0.0.1")
    management["port"] = management.get("port", 25585)
    management["minecraft_protocol"] = management.get("minecraft_protocol", 777)
    management["startup_timeout_seconds"] = management.get("startup_timeout_seconds", 120)
    if management["host"] not in {"127.0.0.1", "localhost", "::1"}:
        raise ValueError("management_server.host must be loopback-only")
    if type(management["port"]) is not int or not 1 <= management["port"] <= 65535:
        raise ValueError("management_server.port must be from 1 to 65535")
    if management["minecraft_protocol"] != 777:
        raise ValueError("Minecraft 26.3 management profile requires game protocol 777")
    if type(management["startup_timeout_seconds"]) is not int or management["startup_timeout_seconds"] < 1:
        raise ValueError("management_server.startup_timeout_seconds must be positive")
    management["secret"] = "".join(secrets.choice(alphabet) for _ in range(40))
    return management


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
    root = Path(server_root)
    settings = config.get("server_properties", {})
    settings = {**settings, "level-name": "world", "level-seed": str(world_seed)}
    management = config.get("management_server")
    if management is not None:
        if not isinstance(management, dict) or management.get("enabled") is not True:
            raise ValueError("management_server must be omitted or set enabled=true")
        host = management.get("host", "127.0.0.1")
        port = management.get("port", 25585)
        secret = management.get("secret")
        if host not in {"127.0.0.1", "localhost", "::1"}:
            raise ValueError("management_server.host must be a loopback address")
        if type(port) is not int or not 1 <= port <= 65535:
            raise ValueError("management_server.port must be from 1 to 65535")
        if not isinstance(secret, str) or not re.fullmatch(r"[A-Za-z0-9]{40}", secret):
            raise ValueError("management_server.secret must be exactly 40 alphanumeric characters")
        settings.update({
            "management-server-enabled": "true",
            "management-server-host": host,
            "management-server-port": str(port),
            "management-server-secret": secret,
            "management-server-tls-enabled": "false",
        })
        credentials = root / "mcrt-management.json"
        credentials.write_text(json.dumps({
            "host": host, "port": port, "secret": secret,
        }, sort_keys=True) + "\n", encoding="utf-8")
        try:
            credentials.chmod(0o600)
        except OSError:
            pass
    lines = [f"{key}={value}" for key, value in settings.items()]
    (root / "server.properties").write_text("\n".join(lines) + "\n", encoding="utf-8")


def write_pack_manifest(server_root, common, mods):
    manifest = {**common, "mods": mods}
    (Path(server_root) / "mcrt-pack-manifest.json").write_text(
        json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )


def normalize_profiles(config):
    """Return explicit candidate profiles, preserving support for the legacy one-mod lock."""
    profiles = config.get("profiles")
    if not profiles:
        profiles = [{
            "id": config["candidate_id"],
            "template_id": config["candidate_template_id"],
            "description": f"Same Fabric server and world with pinned {config['mod']['name']} candidate only.",
            "mods": [config["mod"]],
        }]
    if not isinstance(profiles, list) or not profiles:
        raise ValueError("Build config profiles must be a non-empty array.")
    ids = [profile.get("id") for profile in profiles if isinstance(profile, dict)]
    if len(ids) != len(profiles) or any(not isinstance(value, str) or not value.strip() for value in ids):
        raise ValueError("Every candidate profile needs a non-empty id.")
    if len(ids) != len(set(ids)):
        raise ValueError("Candidate profile IDs must be unique.")
    for profile in profiles:
        if not isinstance(profile.get("mods"), list) or not profile["mods"]:
            raise ValueError(f"Candidate profile {profile['id']} must list at least one mod.")
    return profiles


def resolve_mod_file(mod_cfg, minecraft_version, download_dir):
    """Resolve one immutable Modrinth version or CurseForge file ID and download its JAR."""
    source = str(mod_cfg.get("source", "modrinth")).lower()
    if source == "modrinth":
        version_url = f"{MODRINTH_API}/version/{urllib.parse.quote(mod_cfg['version_id'], safe='')}"
        mod_version = fetch_json(version_url)
        metadata = select_modrinth_file(mod_version, mod_cfg, minecraft_version)
        filename = metadata["filename"]
        if Path(filename).name != filename or not filename.lower().endswith(".jar"):
            raise ValueError(f"Unsafe or non-JAR mod filename: {filename}")
        destination = download_dir / f"{metadata['project_id']}-{metadata['version_id']}-{filename}"
        download_file(
            metadata["url"], destination,
            expected_hash=metadata["sha512"], algorithm="sha512",
            allowed_hosts={"cdn.modrinth.com"},
        )
        metadata["source"] = "Modrinth"
        metadata["path"] = str(destination)
        metadata["slug"] = mod_cfg.get("slug")
        metadata["display_name"] = mod_cfg["name"]
        return metadata

    if source == "curseforge":
        project_id = int(mod_cfg["project_id"])
        file_id = int(mod_cfg["file_id"])
        filename = mod_cfg["filename"]
        if Path(filename).name != filename or not filename.lower().endswith(".jar"):
            raise ValueError(f"Unsafe or non-JAR CurseForge filename: {filename}")
        download_url = (
            f"https://www.curseforge.com/api/v1/mods/{project_id}/files/{file_id}/download"
        )
        destination = download_dir / f"{project_id}-{file_id}-{filename}"
        downloaded = download_file(
            download_url, destination, algorithm="sha512",
            allowed_hosts={
                "www.curseforge.com", "edge.forgecdn.net",
                "mediafilez.forgecdn.net", "media.forgecdn.net",
            },
        )
        try:
            with zipfile.ZipFile(destination) as jar:
                metadata = json.loads(jar.read("fabric.mod.json").decode("utf-8"))
        except (OSError, KeyError, zipfile.BadZipFile, json.JSONDecodeError) as exc:
            destination.unlink(missing_ok=True)
            raise ValueError(f"CurseForge file {file_id} is not a readable Fabric mod JAR.") from exc
        if metadata.get("id") != mod_cfg.get("mod_id"):
            raise ValueError(
                f"CurseForge JAR mod id mismatch: expected {mod_cfg.get('mod_id')}, "
                f"got {metadata.get('id')}"
            )
        if str(metadata.get("version")) != str(mod_cfg.get("version_number")):
            raise ValueError(
                f"CurseForge JAR version mismatch: expected {mod_cfg.get('version_number')}, "
                f"got {metadata.get('version')}"
            )
        if minecraft_version not in str((metadata.get("depends") or {}).get("minecraft", "")):
            raise ValueError("CurseForge JAR does not declare the pinned Minecraft version.")
        if "fabric-api" not in (metadata.get("depends") or {}):
            raise ValueError("Gluon JAR does not declare its Fabric API dependency.")
        return {
            "project_id": project_id,
            "file_id": file_id,
            "version_id": str(file_id),
            "version_number": str(metadata["version"]),
            "filename": filename,
            "sha512": downloaded["sha512"],
            "size": downloaded["size"],
            "source": "CurseForge",
            "url": download_url,
            "display_name": mod_cfg["name"],
            "mod_id": metadata["id"],
            "path": str(destination),
        }

    raise ValueError(f"Unsupported mod source {source!r}; use Modrinth or CurseForge.")


def resolve_local_mod_file(mod_cfg):
    """Validate a locally built Fabric mod JAR and pin its identity/checksums."""
    relative = mod_cfg.get("path")
    if not isinstance(relative, str) or not relative.strip():
        raise ValueError("local mod path must be a repository-relative file")
    candidate = Path(relative)
    if candidate.is_absolute() or ".." in candidate.parts:
        raise ValueError("local mod path must be repository-relative and remain inside the repository")
    path = (REPOSITORY_ROOT / candidate).resolve()
    if REPOSITORY_ROOT.resolve() not in path.parents or not path.is_file():
        raise ValueError(f"local mod file is missing or outside the repository: {relative}")
    filename = mod_cfg.get("filename", path.name)
    if not isinstance(filename, str) or Path(filename).name != filename or not filename.endswith(".jar"):
        raise ValueError("local mod filename must be a safe .jar basename")
    try:
        with zipfile.ZipFile(path) as archive:
            metadata = json.loads(archive.read("fabric.mod.json").decode("utf-8"))
    except (OSError, KeyError, UnicodeDecodeError, json.JSONDecodeError, zipfile.BadZipFile) as exc:
        raise ValueError(f"local mod is not a readable Fabric JAR: {relative}") from exc
    mod_id = mod_cfg.get("mod_id")
    version = str(mod_cfg.get("version", ""))
    if metadata.get("id") != mod_id or str(metadata.get("version")) != version:
        raise ValueError(
            f"local mod identity mismatch for {relative}: expected {mod_id}@{version}, "
            f"found {metadata.get('id')}@{metadata.get('version')}"
        )
    digest_sha256 = hashlib.sha256(path.read_bytes()).hexdigest()
    expected_sha256 = mod_cfg.get("sha256")
    if expected_sha256 and digest_sha256.lower() != str(expected_sha256).lower():
        raise ValueError(f"local mod SHA-256 mismatch for {relative}")
    digest_sha512 = hashlib.sha512(path.read_bytes()).hexdigest()
    return {
        "display_name": mod_cfg.get("name", metadata.get("name", mod_id)),
        "source": "LocalBuild",
        "mod_id": mod_id,
        "version_id": f"local:{mod_id}:{version}",
        "version_number": version,
        "filename": filename,
        "sha256": digest_sha256,
        "sha512": digest_sha512,
        "url": None,
        "path": str(path),
    }


def mod_manifest_entry(mod):
    """Normalize remote and locally built mod provenance for pack manifests."""
    return {
        "name": mod["display_name"],
        "source": mod["source"],
        "project_id": mod.get("project_id"),
        "version_id": mod.get("version_id"),
        "version_number": mod["version_number"],
        "filename": mod["filename"],
        "sha512": mod.get("sha512"),
        "sha256": mod.get("sha256"),
        "url": mod.get("url"),
        "mod_id": mod.get("mod_id"),
    }


def make_runtime_matrix(template, output_dir, config, pack_hashes):
    matrix = deepcopy(template)
    configurations = {item.get("id"): item for item in matrix.get("configurations", [])}
    baseline_id = config.get("baseline_id", matrix.get("baseline_config"))
    if baseline_id not in configurations:
        raise ValueError("Template matrix must contain its configured baseline configuration.")
    baseline_template = configurations[baseline_id]
    profiles = normalize_profiles(config)
    common_pack_fields = {
        "server_root": ".",
        "start_command": ["bash", "start.sh"],
        "ready_regex": r"Done \(",
        "startup_timeout_seconds": int(config["server_startup_timeout_seconds"]),
    }
    management = config.get("management_server")
    if isinstance(management, dict) and management.get("enabled") is True:
        common_pack_fields["management_protocol"] = {
            "credential_file": "mcrt-management.json",
            "expected_minecraft_version": str(config["minecraft_version"]),
            "expected_protocol": int(management.get("minecraft_protocol", 777)),
            "startup_timeout_seconds": int(management.get("startup_timeout_seconds", 120)),
        }
    management = config.get("management_server")
    if isinstance(management, dict) and management.get("enabled") is True:
        common_pack_fields["management_protocol"] = {
            "credential_file": "mcrt-management.json",
            "expected_minecraft_version": str(config["minecraft_version"]),
            "expected_protocol": int(management.get("minecraft_protocol", 777)),
            "startup_timeout_seconds": int(management.get("startup_timeout_seconds", 120)),
        }
    runtime_configs = [{
        "id": baseline_id,
        "description": f"Fabric {config['minecraft_version']} baseline with shared dependencies only.",
        "domains": baseline_template["domains"],
        "server_pack": {
            **common_pack_fields,
            "source_path": "baseline",
            "sha256": pack_hashes["baseline"],
        },
    }]
    for profile in profiles:
        template_id = profile.get("template_id", config.get("candidate_template_id"))
        if template_id not in configurations:
            raise ValueError(
                f"Template matrix must contain candidate template {template_id!r} "
                f"for profile {profile['id']}."
            )
        candidate_template = configurations[template_id]
        runtime_config = {
            "id": profile["id"],
            "description": profile.get("description", f"Matched Fabric server profile {profile['id']}."),
            "domains": candidate_template["domains"],
            "server_pack": {
                **common_pack_fields,
                "source_path": profile["id"],
                "sha256": pack_hashes[profile["id"]],
            },
        }
        overlays = profile.get("runtime_overlays", [])
        if not isinstance(overlays, list):
            raise ValueError(f"profile {profile['id']} runtime_overlays must be an array")
        if overlays:
            runtime_config["runtime_overlays"] = deepcopy(overlays)
        runtime_configs.append(runtime_config)
    matrix["baseline_config"] = baseline_id
    matrix["configurations"] = runtime_configs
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

    profiles = normalize_profiles(config)
    common_specs = config.get("common_mods", [])
    if not isinstance(common_specs, list):
        raise ValueError("common_mods must be an array.")
    fabric_info = verify_fabric_versions(config)
    management = prepare_management_server_config(config)
    download_dir = output_dir / "downloads"
    resolved_cache = {}
    common_mod_files = []

    def resolve_cached(mod_cfg):
        key = (
            str(mod_cfg.get("source", "modrinth")).lower(),
            str(mod_cfg.get("version_id") or mod_cfg.get("file_id")),
        )
        if key not in resolved_cache:
            resolved_cache[key] = resolve_mod_file(
                mod_cfg, config["minecraft_version"], download_dir
            )
        return resolved_cache[key]

    for mod_cfg in common_specs:
        common_mod_files.append(resolve_cached(mod_cfg))

    local_common_specs = config.get("common_local_mods", [])
    if not isinstance(local_common_specs, list):
        raise ValueError("common_local_mods must be an array.")
    for mod_cfg in local_common_specs:
        common_mod_files.append(resolve_local_mod_file(mod_cfg))

    resolved_profiles = []
    for profile in profiles:
        resolved_mods = []
        for mod_cfg in profile["mods"]:
            try:
                resolved_mods.append(resolve_cached(mod_cfg))
            except Exception as exc:
                raise ValueError(
                    f"Failed to resolve {mod_cfg.get('name', 'unnamed mod')} "
                    f"in profile {profile['id']}: {exc}"
                ) from exc
        resolved_profiles.append({
            "profile": profile,
            "mods": resolved_mods,
        })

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

    (base / "mods").mkdir()
    for mod_file in common_mod_files:
        shutil.copy2(mod_file["path"], base / "mods" / mod_file["filename"])
    (base / "eula.txt").write_text(
        "# Parent/legal-guardian approval was checked by the workflow gate.\neula=true\n",
        encoding="utf-8",
    )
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
    shutil.rmtree(base / "logs", ignore_errors=True)
    shutil.rmtree(base / "crash-reports", ignore_errors=True)
    common_mod_manifest = [mod_manifest_entry(mod) for mod in common_mod_files]
    write_pack_manifest(base, common_pack_manifest, common_mod_manifest)

    pack_hashes = {"baseline": sha256_directory(base)}
    profile_manifest = {}
    for resolved in resolved_profiles:
        profile = resolved["profile"]
        candidate = output_dir / profile["id"]
        shutil.copytree(base, candidate)
        manifest_mods = list(common_mod_manifest)
        for mod in resolved["mods"]:
            shutil.copy2(mod["path"], candidate / "mods" / mod["filename"])
            manifest_mods.append(mod_manifest_entry(mod))
        write_pack_manifest(candidate, common_pack_manifest, manifest_mods)
        pack_hashes[profile["id"]] = sha256_directory(candidate)
        profile_manifest[profile["id"]] = {
            "description": profile.get("description", ""),
            "mods": manifest_mods,
            "path": f"{profile['id']}/ (runner-local only)",
            "tree_sha256": pack_hashes[profile["id"]],
        }

    shutil.rmtree(download_dir, ignore_errors=True)
    matrix = make_runtime_matrix(template, output_dir, config, pack_hashes)
    matrix_path = output_dir / "server-matrix.json"
    matrix_path.write_text(json.dumps(matrix, indent=2) + "\n", encoding="utf-8")

    world_hash = sha256_directory(world)
    build_manifest = {
        "schema_version": 2,
        "source_revision": args.source_revision,
        "campaign_id": config.get("campaign_id", "custom"),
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
        "common_mods": common_mod_manifest,
        "profiles": profile_manifest,
        "packs": {
            "baseline": {"path": "baseline/ (runner-local only)", "tree_sha256": pack_hashes["baseline"]},
            **{
                profile["id"]: {
                    "path": f"{profile['id']}/ (runner-local only)",
                    "tree_sha256": pack_hashes[profile["id"]],
                }
                for profile in profiles
            },
        },
        "artifact_policy": "Server files and modded packs remain on the ephemeral runner; they are not uploaded.",
        "eula_gate": "Parent/legal-guardian standing approval variable was checked by the workflow gate.",
    }
    (output_dir / "build-manifest.json").write_text(
        json.dumps(build_manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    print(json.dumps({
        "campaign_id": build_manifest["campaign_id"],
        "minecraft_version": config["minecraft_version"],
        "fabric_loader_version": config["fabric_loader_version"],
        "fabric_installer_version": config["fabric_installer_version"],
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
