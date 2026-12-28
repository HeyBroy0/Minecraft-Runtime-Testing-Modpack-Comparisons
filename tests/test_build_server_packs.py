import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from adapters.pack_hash import sha256_directory
from scripts.build_server_packs import (
    make_runtime_matrix,
    prepare_management_server_config,
    resolve_local_mod_file,
    select_modrinth_file,
    write_server_properties,
)


class BuildServerPacksTests(unittest.TestCase):
    def modrinth_version(self):
        return {
            "id": "W9og9eYF",
            "project_id": "gvQqBUqZ",
            "version_number": "mc26.3-0.26.6-fabric",
            "version_type": "release",
            "game_versions": ["26.3"],
            "loaders": ["fabric"],
            "environment": "client_and_server",
            "dependencies": [],
            "files": [{
                "primary": True,
                "filename": "lithium.jar",
                "url": "https://cdn.modrinth.com/data/example/versions/example/lithium.jar",
                "hashes": {"sha512": "a" * 128},
                "size": 123,
            }],
        }

    def expected_mod(self):
        return {
            "name": "Lithium",
            "slug": "lithium",
            "project_id": "gvQqBUqZ",
            "version_id": "W9og9eYF",
            "version_number": "mc26.3-0.26.6-fabric",
        }

    def test_builder_cli_imports_when_executed_as_a_script(self):
        repository_root = Path(__file__).resolve().parents[1]
        script = repository_root / "scripts" / "build_server_packs.py"
        result = subprocess.run(
            [sys.executable, str(script), "--help"],
            cwd=repository_root,
            text=True,
            capture_output=True,
            timeout=15,
            check=False,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("--guardian-approved-eula", result.stdout)

    def test_selects_exact_compatible_server_mod_version(self):
        selected = select_modrinth_file(self.modrinth_version(), self.expected_mod(), "26.3")
        self.assertEqual(selected["version_id"], "W9og9eYF")
        self.assertEqual(selected["sha512"], "a" * 128)

    def test_allows_only_explicitly_pinned_alpha_or_beta_versions(self):
        version = self.modrinth_version()
        version["version_type"] = "alpha"
        with self.assertRaisesRegex(ValueError, "allow_prerelease=true"):
            select_modrinth_file(version, self.expected_mod(), "26.3")
        pinned = {**self.expected_mod(), "allow_prerelease": True}
        selected = select_modrinth_file(version, pinned, "26.3")
        self.assertEqual(selected["version_type"], "alpha")

        version["version_type"] = "beta"
        self.assertEqual(
            select_modrinth_file(version, pinned, "26.3")["version_type"],
            "beta",
        )

    def test_rejects_incompatible_or_non_server_mods(self):
        version = self.modrinth_version()
        version["game_versions"] = ["26.2"]
        with self.assertRaisesRegex(ValueError, "does not declare Minecraft"):
            select_modrinth_file(version, self.expected_mod(), "26.3")

        version = self.modrinth_version()
        version["environment"] = "client_only"
        with self.assertRaisesRegex(ValueError, "dedicated/server-side"):
            select_modrinth_file(version, self.expected_mod(), "26.3")

    def test_accepts_dependency_pinned_in_common_pack(self):
        version = self.modrinth_version()
        version["dependencies"] = [{"dependency_type": "required", "project_id": "fabric-api"}]
        expected = {**self.expected_mod(), "provided_dependency_ids": ["fabric-api"]}
        self.assertEqual(select_modrinth_file(version, expected, "26.3")["version_id"], "W9og9eYF")

    def test_rejects_required_dependency_without_a_lock_entry(self):
        version = self.modrinth_version()
        version["dependencies"] = [{"dependency_type": "required", "project_id": "missing"}]
        with self.assertRaisesRegex(ValueError, "required dependencies"):
            select_modrinth_file(version, self.expected_mod(), "26.3")

    def test_management_server_config_generates_private_loopback_credentials(self):
        config = {
            "management_server": {
                "enabled": True,
                "host": "127.0.0.1",
                "port": 25585,
            }
        }
        management = prepare_management_server_config(config)
        self.assertEqual(len(management["secret"]), 40)
        self.assertTrue(management["secret"].isalnum())
        self.assertEqual(management["minecraft_protocol"], 777)
        self.assertNotEqual(
            management["secret"],
            prepare_management_server_config({
                "management_server": {"enabled": True}
            })["secret"],
        )

    def test_management_server_refuses_non_loopback_host(self):
        with self.assertRaisesRegex(ValueError, "loopback-only"):
            prepare_management_server_config({
                "management_server": {"enabled": True, "host": "0.0.0.0"}
            })

    def test_management_server_writes_secret_outside_pack_manifest(self):
        import json
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            config = {
                "server_properties": {"online-mode": "false"},
                "management_server": {
                    "enabled": True, "host": "127.0.0.1", "port": 25585,
                    "secret": "A" * 40, "minecraft_protocol": 777,
                    "startup_timeout_seconds": 120,
                },
            }
            write_server_properties(root, config, "42")
            props = (root / "server.properties").read_text(encoding="utf-8")
            credentials = json.loads((root / "mcrt-management.json").read_text(encoding="utf-8"))
            self.assertIn("management-server-enabled=true", props)
            self.assertIn("management-server-tls-enabled=false", props)
            self.assertEqual(credentials["secret"], "A" * 40)
            if hasattr((root / "mcrt-management.json").stat(), "st_mode"):
                self.assertEqual((root / "mcrt-management.json").stat().st_mode & 0o777, 0o600)

    def test_runtime_matrix_adds_explicit_management_readiness_contract(self):
        template = {
            "baseline_config": "baseline",
            "configurations": [
                {"id": "baseline", "domains": ["server-tick"]},
                {"id": "candidate-example", "domains": ["server-tick"]},
            ],
            "scenarios": [{"id": "tick-sprint", "domain": "server-tick"}],
        }
        config = {
            "minecraft_version": "26.3",
            "baseline_id": "baseline",
            "candidate_template_id": "candidate-example",
            "server_startup_timeout_seconds": 900,
            "management_server": {
                "enabled": True,
                "minecraft_protocol": 777,
                "startup_timeout_seconds": 90,
            },
            "profiles": [{"id": "candidate-lithium", "mods": [{"name": "Lithium"}]}],
        }
        built = make_runtime_matrix(template, Path("/tmp"), config, {
            "baseline": "a" * 64,
            "candidate-lithium": "b" * 64,
        })
        management = built["configurations"][0]["server_pack"]["management_protocol"]
        self.assertEqual(management["expected_minecraft_version"], "26.3")
        self.assertEqual(management["expected_protocol"], 777)
        self.assertEqual(management["credential_file"], "mcrt-management.json")

    def test_runtime_matrix_supports_multiple_candidate_profiles(self):
        template = {
            "baseline_config": "baseline",
            "configurations": [
                {"id": "baseline", "domains": ["server-tick"]},
                {"id": "candidate-example", "domains": ["server-tick"]},
            ],
            "scenarios": [{"id": "tick-sprint", "domain": "server-tick"}],
        }
        config = {
            "minecraft_version": "26.3",
            "baseline_id": "baseline",
            "candidate_template_id": "candidate-example",
            "server_startup_timeout_seconds": 900,
            "profiles": [
                {"id": "candidate-lithium", "mods": [{"name": "Lithium"}]},
                {"id": "candidate-gluon", "mods": [{"name": "Gluon"}]},
            ],
        }
        built = make_runtime_matrix(template, Path("/tmp"), config, {
            "baseline": "a" * 64,
            "candidate-lithium": "b" * 64,
            "candidate-gluon": "c" * 64,
        })
        self.assertEqual(
            [item["id"] for item in built["configurations"]],
            ["baseline", "candidate-lithium", "candidate-gluon"],
        )
        self.assertEqual(
            [item["server_pack"]["source_path"] for item in built["configurations"]],
            ["baseline", "candidate-lithium", "candidate-gluon"],
        )


    def test_resolves_local_instrumentation_jar_with_exact_fabric_identity_and_sha256(self):
        import hashlib
        import json
        import zipfile

        with tempfile.TemporaryDirectory(dir=Path(__file__).resolve().parents[1]) as temporary:
            root = Path(temporary)
            jar_path = root / "mcrt-instrumentation.jar"
            metadata = {
                "schemaVersion": 1,
                "id": "mcrt_instrumentation",
                "version": "0.1.0",
                "name": "MCRT Instrumentation",
            }
            with zipfile.ZipFile(jar_path, "w") as archive:
                archive.writestr("fabric.mod.json", json.dumps(metadata))
            relative = jar_path.relative_to(Path(__file__).resolve().parents[1]).as_posix()
            digest = hashlib.sha256(jar_path.read_bytes()).hexdigest()
            resolved = resolve_local_mod_file({
                "name": "MCRT Instrumentation",
                "mod_id": "mcrt_instrumentation",
                "version": "0.1.0",
                "path": relative,
                "filename": "mcrt-instrumentation.jar",
                "sha256": digest,
            })
            self.assertEqual(resolved["source"], "LocalBuild")
            self.assertEqual(resolved["mod_id"], "mcrt_instrumentation")
            self.assertEqual(resolved["version_number"], "0.1.0")
            self.assertEqual(resolved["sha256"], digest)
            self.assertEqual(resolved["filename"], "mcrt-instrumentation.jar")

    def test_rejects_local_mod_path_traversal_and_identity_mismatch(self):
        with self.assertRaisesRegex(ValueError, "repository-relative"):
            resolve_local_mod_file({
                "name": "MCRT Instrumentation",
                "mod_id": "mcrt_instrumentation",
                "version": "0.1.0",
                "path": "../outside.jar",
            })

    def test_directory_hash_is_stable_and_changes_with_file_content(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary) / "pack"
            root.mkdir()
            (root / "b.txt").write_text("two", encoding="utf-8")
            (root / "a.txt").write_text("one", encoding="utf-8")
            first = sha256_directory(root)
            self.assertEqual(first, sha256_directory(root))
            (root / "a.txt").write_text("changed", encoding="utf-8")
            self.assertNotEqual(first, sha256_directory(root))

    def test_runtime_matrix_uses_runner_local_packs_and_shared_scenario(self):
        template = {
            "baseline_config": "baseline",
            "configurations": [
                {"id": "baseline", "domains": ["server-tick"]},
                {"id": "candidate-example", "domains": ["server-tick"]},
            ],
            "scenarios": [{"id": "tick-sprint", "domain": "server-tick"}],
        }
        config = {
            "minecraft_version": "26.3",
            "candidate_template_id": "candidate-example",
            "candidate_id": "candidate-lithium",
            "server_startup_timeout_seconds": 900,
            "mod": {"name": "Lithium"},
        }
        built = make_runtime_matrix(template, Path("/tmp"), config, {
            "baseline": "a" * 64,
            "candidate-lithium": "b" * 64,
        })
        self.assertEqual([item["id"] for item in built["configurations"]], ["baseline", "candidate-lithium"])
        self.assertEqual(built["scenarios"], template["scenarios"])
        self.assertEqual(built["configurations"][1]["server_pack"]["source_path"], "candidate-lithium")
        self.assertNotIn("url", built["configurations"][0]["server_pack"])

    def test_runtime_matrix_preserves_profile_worker_overlays(self):
        overlay = {
            "mod_id": "c2me-base",
            "expected_version": "0.4.2-alpha.0.134+26.3",
            "config_path": "config/c2me.toml",
            "worker_count": 8,
            "worker_setting": "globalExecutorParallelism",
            "settings": {"globalExecutorParallelism": 8},
            "worker_verification_regex": r"Global Executor Parallelism: (?P<workers>\\d+) configured,",
            "worker_thread_prefix": "c2me-worker-",
        }
        template = {
            "baseline_config": "baseline",
            "configurations": [
                {"id": "baseline", "domains": ["server-tick"]},
                {"id": "candidate-example", "domains": ["server-tick"]},
            ],
            "scenarios": [{"id": "tick-sprint", "domain": "server-tick"}],
        }
        config = {
            "minecraft_version": "26.3",
            "server_startup_timeout_seconds": 900,
            "baseline_id": "baseline",
            "profiles": [{
                "id": "candidate-worker-8",
                "template_id": "candidate-example",
                "mods": [{"name": "C2ME"}],
                "runtime_overlays": [overlay],
            }],
        }
        built = make_runtime_matrix(template, Path("/tmp"), config, {
            "baseline": "a" * 64,
            "candidate-worker-8": "b" * 64,
        })
        self.assertEqual(built["configurations"][1]["runtime_overlays"], [overlay])


if __name__ == "__main__":
    unittest.main()
