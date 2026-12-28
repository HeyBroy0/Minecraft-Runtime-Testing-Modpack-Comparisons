#!/usr/bin/env python3
"""Fail-closed structural validation for an exported full-modpack lock."""
import argparse
import json
import re
from pathlib import Path

BLOCKED_PROJECT_IDS = {"fQEb0iXm"}
BLOCKED_VERSION_IDS = {"UugdIYJw"}


def validate_lock(data):
    errors = []
    if not isinstance(data, dict):
        return ["lock root must be a JSON object"]
    for name in ("minecraft_version", "loader_version"):
        if not isinstance(data.get(name), str) or not data[name].strip():
            errors.append(f"{name} must be a non-empty string")
    if data.get("loader") != "fabric":
        errors.append("loader must be 'fabric'")
    if type(data.get("java_major")) is not int or data["java_major"] < 1:
        errors.append("java_major must be a positive integer")
    if data.get("schema_version") != 1:
        errors.append("schema_version must equal 1")
    digest = data.get("source_pack_sha256")
    if not isinstance(digest, str) or not re.fullmatch(r"[0-9a-fA-F]{64}", digest):
        errors.append("source_pack_sha256 must be a 64-character SHA-256")
    mods = data.get("mods")
    if not isinstance(mods, list) or not mods:
        return errors + ["mods must be a non-empty array"]
    seen = set()
    for index, mod in enumerate(mods):
        label = f"mods[{index}]"
        if not isinstance(mod, dict):
            errors.append(f"{label} must be an object")
            continue
        for field in ("mod_id", "name", "version", "filename"):
            if not isinstance(mod.get(field), str) or not mod[field].strip():
                errors.append(f"{label}.{field} must be a non-empty string")
        mod_id = mod.get("mod_id")
        if isinstance(mod_id, str):
            if mod_id in seen:
                errors.append(f"duplicate Fabric mod id: {mod_id}")
            seen.add(mod_id)
        if mod.get("side") not in {"client", "server", "both"}:
            errors.append(f"{label}.side must be client, server, or both")
        if mod.get("source") not in {"modrinth", "curseforge", "local"}:
            errors.append(f"{label}.source must be modrinth, curseforge, or local")
        sha = mod.get("sha256")
        if not isinstance(sha, str) or not re.fullmatch(r"[0-9a-fA-F]{64}", sha):
            errors.append(f"{label}.sha256 must be a 64-character SHA-256")
        if mod.get("source") == "modrinth":
            if not mod.get("project_id") or not isinstance(mod.get("version_id"), str) or not mod["version_id"].strip():
                errors.append(f"{label} requires project_id and version_id for Modrinth")
            if mod.get("project_id") in BLOCKED_PROJECT_IDS or mod.get("version_id") in BLOCKED_VERSION_IDS:
                errors.append("Krypton is user-blocked and must not appear in a new modpack lock")
        elif mod.get("source") == "curseforge":
            if not mod.get("project_id") or not mod.get("file_id"):
                errors.append(f"{label} requires project_id and file_id for CurseForge")
        dependencies = mod.get("required_dependencies", [])
        if not isinstance(dependencies, list) or any(not isinstance(dep, str) or not dep.strip() for dep in dependencies):
            errors.append(f"{label}.required_dependencies must be an array of mod_id strings")
    return errors


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("lock", type=Path)
    args = parser.parse_args()
    try:
        lock = json.loads(args.lock.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise SystemExit(f"unable to read modpack lock: {exc}") from exc
    errors = validate_lock(lock)
    if errors:
        raise SystemExit("\n".join(f"ERROR: {item}" for item in errors))
    print(f"Modpack lock is structurally valid: {len(lock['mods'])} exact mod entries.")


if __name__ == "__main__":
    main()
