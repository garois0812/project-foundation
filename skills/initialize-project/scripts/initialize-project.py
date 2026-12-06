#!/usr/bin/env python3
"""Initialize a local project from a committed Foundation snapshot."""

import argparse
import os
from pathlib import Path
import re
import shutil
import stat
import subprocess
import sys
import tempfile


FOUNDATION = Path(__file__).resolve().parents[3]
FILES = {
    "templates/project/README.md": "README.md",
    "templates/project/AGENTS.md": "AGENTS.md",
    "CONTRIBUTING.md": "CONTRIBUTING.md",
    ".editorconfig": ".editorconfig",
    ".gitignore": ".gitignore",
    ".agents/skills/develop-feature/SKILL.md": ".agents/skills/develop-feature/SKILL.md",
    ".agents/skills/release-version/SKILL.md": ".agents/skills/release-version/SKILL.md",
}
DIRECTORY_FLAGS = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW


def git(directory, *args):
    # Inherited Git routing variables must never select a different repository.
    env = {key: value for key, value in os.environ.items() if not key.startswith("GIT_")}
    env.update(GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull, GIT_NO_REPLACE_OBJECTS="1")
    result = subprocess.run(
        ["git", *args], cwd=directory, env=env, capture_output=True, check=True
    )
    return result.stdout


def check_versions():
    if sys.version_info < (3, 11):
        raise ValueError("Python 3.11 or newer is required")
    version = re.match(rb"git version (\d+)\.(\d+)", git(FOUNDATION, "--version"))
    if version is None or tuple(map(int, version.groups())) < (2, 32):
        raise ValueError("Git 2.32 or newer is required")


def snapshot(ref):
    sha = git(
        FOUNDATION, "rev-parse", "--verify", "--end-of-options", f"{ref}^{{commit}}"
    ).decode("ascii").strip()
    sources = {**FILES, "LICENSE": "LICENSE.foundation"}
    entries = git(FOUNDATION, "ls-tree", "-r", "-t", "-z", sha, "--", *sources)
    blobs = {}
    for entry in entries.split(b"\0"):
        if entry:
            metadata, path = entry.split(b"\t", 1)
            source = path.decode("utf-8")
            mode, kind, oid = metadata.split()
            if kind == b"blob" and mode in (b"100644", b"100755"):
                blobs[source] = oid.decode("ascii")
            elif source == "LICENSE":
                raise ValueError(f"{sha}: LICENSE must be a regular file")

    missing = FILES.keys() - blobs.keys()
    if missing:
        raise ValueError(f"{sha} is missing regular template files: {', '.join(sorted(missing))}")

    files = {
        destination: git(FOUNDATION, "cat-file", "blob", blobs[source])
        for source, destination in sources.items()
        if source in blobs
    }
    files[".foundation-version"] = f"{sha}\n".encode("ascii")
    return sha, files


def project_document(path):
    document = path.read_text(encoding="utf-8")
    if not document.strip():
        raise ValueError(f"Project document is empty: {path}")
    if not document.endswith("\n"):
        document += "\n"
    return document.encode("utf-8")


def enter_parent(parent):
    # Open each component relative to the preceding directory to reject symlinks.
    fd = os.open(parent.anchor, DIRECTORY_FLAGS)
    try:
        for component in parent.parts[1:]:
            child = os.open(component, DIRECTORY_FLAGS, dir_fd=fd)
            os.close(fd)
            fd = child
        os.fchdir(fd)
    finally:
        os.close(fd)


def empty_directory(path):
    try:
        fd = os.open(path, DIRECTORY_FLAGS)
    except FileNotFoundError:
        return None
    try:
        if os.listdir(fd):
            raise ValueError(f"Destination is not empty: {path}")
        return os.fstat(fd)
    finally:
        os.close(fd)


def publish(destination, files, init_git):
    enter_parent(destination.parent)
    target = destination.name
    existing = empty_directory(target)
    stage = Path(tempfile.mkdtemp(prefix=".foundation-", dir=".")).name
    try:
        for relative, contents in files.items():
            path = Path(stage, relative)
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(contents)
        if init_git:
            git(stage, "init", "--initial-branch=main", "--template=", ".")

        current = empty_directory(target)
        if (existing is None) != (current is None) or (
            existing is not None and not os.path.samestat(existing, current)
        ):
            raise ValueError(f"Destination changed during initialization: {destination}")
        if existing is not None:
            os.chmod(stage, stat.S_IMODE(existing.st_mode))

        # A directory rename cannot replace a symlink or a nonempty directory.
        os.replace(stage, target)
    except BaseException:
        if os.path.lexists(stage):
            os.chmod(stage, 0o700)
            shutil.rmtree(stage)
        raise


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("destination", type=Path)
    parser.add_argument("--ref", required=True, help="Foundation commit, tag, or branch")
    parser.add_argument("--git", action="store_true", help="initialize local Git on main")
    parser.add_argument("--readme-file", type=Path, help="project-specific UTF-8 README")
    parser.add_argument("--agents-file", type=Path, help="project-specific UTF-8 AGENTS.md")
    args = parser.parse_args()

    try:
        destination = args.destination.expanduser().absolute()
        if not destination.name or ".." in destination.parts:
            parser.error("destination must name a directory and cannot contain '..'")
        check_versions()
        sha, files = snapshot(args.ref)
        for name, path in (("README.md", args.readme_file), ("AGENTS.md", args.agents_file)):
            if path is not None:
                files[name] = project_document(path.expanduser())
        publish(destination, files, args.git)
    except subprocess.CalledProcessError as error:
        parser.exit(1, f"Git failed: {error.stderr.decode(errors='replace').strip()}\n")
    except (OSError, RuntimeError, ValueError) as error:
        parser.exit(1, f"Initialization failed: {error}\n")

    print(f"Initialized {destination} from Foundation {sha}")


if __name__ == "__main__":
    main()
