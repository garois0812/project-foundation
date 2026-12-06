"""Exercise the initializer against a local Foundation snapshot."""

from concurrent.futures import ThreadPoolExecutor
import os
from pathlib import Path
import shlex
import shutil
import subprocess
import sys
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]
SCRIPT = Path("skills/initialize-project/scripts/initialize-project.py")
DISTRIBUTION = {
    "templates/project/README.md": "README.md",
    "templates/project/AGENTS.md": "AGENTS.md",
    "CONTRIBUTING.md": "CONTRIBUTING.md",
    ".editorconfig": ".editorconfig",
    ".gitignore": ".gitignore",
    ".agents/skills/develop-feature/SKILL.md": ".agents/skills/develop-feature/SKILL.md",
    ".agents/skills/release-version/SKILL.md": ".agents/skills/release-version/SKILL.md",
    "LICENSE": "LICENSE.foundation",
}
GIT_ENV = {
    **{key: value for key, value in os.environ.items() if not key.startswith("GIT_")},
    "GIT_CONFIG_GLOBAL": os.devnull,
    "GIT_CONFIG_NOSYSTEM": "1",
    "GIT_AUTHOR_NAME": "Fixture",
    "GIT_AUTHOR_EMAIL": "fixture@example.invalid",
    "GIT_COMMITTER_NAME": "Fixture",
    "GIT_COMMITTER_EMAIL": "fixture@example.invalid",
}


def git(directory, *args):
    result = subprocess.run(
        ["git", *args], cwd=directory, env=GIT_ENV,
        capture_output=True, check=True, timeout=15,
    )
    return result.stdout


class InitializeProjectTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.workspace = Path(temporary.name).resolve()
        self.foundation = self.workspace / "Foundation checkout"
        self.foundation.mkdir()
        for relative in (*DISTRIBUTION, SCRIPT):
            path = self.foundation / relative
            path.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(ROOT / relative, path)
        git(self.foundation, "init", "--initial-branch=main", "--template=")
        git(self.foundation, "add", "--", *DISTRIBUTION)
        self.sha = self.commit_staged_snapshot()
        git(self.foundation, "update-ref", "refs/heads/main", self.sha)
        self.destination = self.workspace / "new project"
        self.command = [sys.executable, str(self.foundation / SCRIPT)]

    def commit_staged_snapshot(self):
        tree = git(self.foundation, "write-tree").decode().strip()
        return git(self.foundation, "commit-tree", tree, "-m", "Fixture").decode().strip()

    def initialize(self, *args, destination=None, env=None, ref="main"):
        return subprocess.run(
            [*self.command, "--ref", ref, *args, str(destination or self.destination)],
            cwd=self.workspace, env=env or GIT_ENV, capture_output=True,
            text=True, timeout=20,
        )

    def assert_initialized(self):
        self.assertEqual(
            (self.destination / ".foundation-version").read_text(encoding="ascii"),
            self.sha + "\n",
        )

    def test_new_destination_uses_committed_content_and_sha(self):
        (self.foundation / "CONTRIBUTING.md").write_bytes(b"uncommitted changes\n")
        (self.foundation / "LICENSE").write_bytes(b"uncommitted license\n")
        result = self.initialize()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assert_initialized()
        for source, target in DISTRIBUTION.items():
            with self.subTest(target=target):
                self.assertEqual(
                    (self.destination / target).read_bytes(),
                    git(self.foundation, "show", f"{self.sha}:{source}"),
                )
        self.assertFalse((self.destination / ".git").exists())
        self.assertFalse((self.destination / "LICENSE").exists())

    def test_older_snapshot_without_license_is_supported(self):
        git(self.foundation, "update-index", "--force-remove", "LICENSE")
        old_sha = self.commit_staged_snapshot()
        result = self.initialize(ref=old_sha)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(
            (self.destination / ".foundation-version").read_text(encoding="ascii"),
            old_sha + "\n",
        )
        self.assertFalse((self.destination / "LICENSE.foundation").exists())
        self.assertFalse((self.destination / "LICENSE").exists())
        self.assertTrue((self.destination / "CONTRIBUTING.md").is_file())

    def test_rejects_license_symlink_in_snapshot(self):
        blob = git(self.foundation, "rev-parse", f"{self.sha}:LICENSE").decode().strip()
        git(self.foundation, "update-index", "--cacheinfo", f"120000,{blob},LICENSE")
        result = self.initialize(ref=self.commit_staged_snapshot())
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("LICENSE must be a regular file", result.stderr)
        self.assertFalse(self.destination.exists())

    def test_existing_empty_destination_with_git(self):
        self.destination.mkdir()
        self.destination.chmod(0o750)
        result = self.initialize("--git")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assert_initialized()
        self.assertEqual(self.destination.stat().st_mode & 0o777, 0o750)
        self.assertEqual(git(self.destination, "symbolic-ref", "--short", "HEAD"), b"main\n")
        self.assertEqual(git(self.destination, "remote"), b"")

    def test_project_documents_are_optional_overrides(self):
        readme = self.workspace / "readme draft.md"
        agents = self.workspace / "agents draft.md"
        readme.write_bytes("# 新規プロジェクト\r\n\r\n目的と設計原則".encode("utf-8"))
        agents.write_text("# AGENTS.md\n\n- [共通規約](CONTRIBUTING.md)\n", encoding="utf-8")
        result = self.initialize("--readme-file", str(readme), "--agents-file", str(agents))
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assert_initialized()
        self.assertEqual(
            (self.destination / "README.md").read_bytes(),
            "# 新規プロジェクト\n\n目的と設計原則\n".encode("utf-8"),
        )
        self.assertEqual((self.destination / "AGENTS.md").read_bytes(), agents.read_bytes())
        self.assertEqual(
            (self.destination / "LICENSE.foundation").read_bytes(),
            git(self.foundation, "show", f"{self.sha}:LICENSE"),
        )
        self.assertEqual(
            (self.destination / "CONTRIBUTING.md").read_bytes(),
            git(self.foundation, "show", f"{self.sha}:CONTRIBUTING.md"),
        )

    def test_replacement_refs_do_not_change_pinned_content(self):
        original = git(self.foundation, "rev-parse", f"{self.sha}:CONTRIBUTING.md").decode().strip()
        expected = git(self.foundation, "cat-file", "blob", original)
        changed = self.foundation / "CONTRIBUTING.md"
        changed.write_bytes(b"local replacement\n")
        replacement = git(self.foundation, "hash-object", "-w", str(changed)).decode().strip()
        git(self.foundation, "replace", original, replacement)
        self.assertEqual(git(self.foundation, "cat-file", "blob", original), changed.read_bytes())
        result = self.initialize()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assert_initialized()
        self.assertEqual((self.destination / "CONTRIBUTING.md").read_bytes(), expected)

    def test_invalid_document_leaves_no_destination(self):
        readme = self.workspace / "readme.md"
        for invalid in (b" \n", b"\xff"):
            with self.subTest(invalid=invalid):
                readme.write_bytes(invalid)
                result = self.initialize("--readme-file", str(readme))
                self.assertNotEqual(result.returncode, 0)
                self.assertFalse(self.destination.exists())

    def test_nonempty_destination_keeps_existing_file(self):
        self.destination.mkdir()
        existing = self.destination / "README.md"
        existing.write_bytes(b"existing\n")
        license_file = self.destination / "LICENSE"
        license_file.write_bytes(b"project license\n")
        result = self.initialize("--git")
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(set(self.destination.iterdir()), {existing, license_file})
        self.assertEqual(existing.read_bytes(), b"existing\n")
        self.assertEqual(license_file.read_bytes(), b"project license\n")

    def test_rejects_destination_and_parent_symlinks(self):
        real = self.workspace / "real"
        real.mkdir()
        link = self.workspace / "link"
        link.symlink_to(real, target_is_directory=True)
        dangling = self.workspace / "dangling"
        missing = self.workspace / "missing"
        dangling.symlink_to(missing, target_is_directory=True)
        for destination in (link, link / "descendant", dangling):
            with self.subTest(destination=destination):
                result = self.initialize(destination=destination)
                self.assertNotEqual(result.returncode, 0)
        self.assertEqual(list(real.iterdir()), [])
        self.assertFalse(missing.exists())
        self.assertTrue(link.is_symlink() and dangling.is_symlink())

    def test_simultaneous_initializations_publish_once(self):
        self.destination.mkdir()
        with ThreadPoolExecutor(max_workers=2) as executor:
            jobs = [executor.submit(self.initialize, "--git") for _ in range(2)]
            results = [job.result() for job in jobs]
        self.assertEqual(sum(result.returncode == 0 for result in results), 1, results)
        self.assert_initialized()
        self.assertEqual(git(self.destination, "symbolic-ref", "--short", "HEAD"), b"main\n")
        self.assertEqual(list(self.workspace.glob(".foundation-*")), [])

    def git_wrapper(self, overrides):
        real_git = shlex.quote(shutil.which("git"))
        bin_dir = self.workspace / "test bin"
        bin_dir.mkdir()
        wrapper = bin_dir / "git"
        wrapper.write_text(f'#!/bin/sh\n{overrides}\nexec {real_git} "$@"\n', encoding="utf-8")
        wrapper.chmod(0o700)
        return {**GIT_ENV, "PATH": f"{bin_dir}{os.pathsep}{GIT_ENV['PATH']}"}

    def test_retry_after_git_init_failure(self):
        self.destination.mkdir()
        inode = self.destination.stat().st_ino
        env = self.git_wrapper('if [ "$1" = init ]; then exit 42; fi')
        failed = self.initialize("--git", env=env)
        self.assertNotEqual(failed.returncode, 0)
        self.assertIn("Git failed", failed.stderr)
        self.assertEqual(list(self.destination.iterdir()), [])
        self.assertEqual(self.destination.stat().st_ino, inode)
        self.assertEqual(list(self.workspace.glob(".foundation-*")), [])
        retried = self.initialize("--git")
        self.assertEqual(retried.returncode, 0, retried.stderr)
        self.assert_initialized()

    def test_git_version_below_minimum_leaves_no_destination(self):
        env = self.git_wrapper('if [ "$1" = --version ]; then echo "git version 2.31.7"; exit 0; fi')
        result = self.initialize(env=env)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("Git 2.32 or newer is required", result.stderr)
        self.assertFalse(self.destination.exists())

    def test_ignores_git_environment_pointing_to_other_repository(self):
        other = self.workspace / "unrelated repo"
        other.mkdir()
        git(other, "init", "--initial-branch=unrelated", "--template=")
        previous_config = (other / ".git/config").read_bytes()
        invalid_config = self.workspace / "invalid-git-config"
        invalid_config.write_bytes(b"[invalid\n")
        index = other / ".git/unexpected-index"
        env = {
            **GIT_ENV,
            "GIT_DIR": str(other / ".git"),
            "GIT_WORK_TREE": str(other),
            "GIT_INDEX_FILE": str(index),
            "GIT_CONFIG_GLOBAL": str(invalid_config),
            "GIT_CONFIG_COUNT": "1",
            "GIT_CONFIG_KEY_0": "core.bare",
            "GIT_CONFIG_VALUE_0": "true",
        }
        result = self.initialize("--git", env=env)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assert_initialized()
        self.assertEqual(git(self.destination, "symbolic-ref", "--short", "HEAD"), b"main\n")
        self.assertEqual(git(other, "symbolic-ref", "--short", "HEAD"), b"unrelated\n")
        self.assertEqual((other / ".git/config").read_bytes(), previous_config)
        self.assertFalse(index.exists())
