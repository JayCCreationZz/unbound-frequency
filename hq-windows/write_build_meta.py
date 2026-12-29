"""Emit version + build identity into the packaged Windows executable.

Called by GitHub Actions after tests and before PyInstaller. Does not use secrets.
"""
import os
import pathlib
import re


def write_build_identity():
    sha = os.environ.get("GITHUB_SHA", "").lower()
    if not re.fullmatch(r"[0-9a-f]{40}", sha):
        raise SystemExit("GITHUB_SHA must be a full verified 40-character commit SHA")
    version = os.environ.get("UF_RELEASE_VERSION", "2.6.0")
    if not re.fullmatch(r"[0-9]+\.[0-9]+(?:\.[0-9]+)?", version):
        raise SystemExit("UF_RELEASE_VERSION must be a numeric semantic version")
    output = pathlib.Path(__file__).with_name("build_meta.py")
    output.write_text(
        f"VERSION = {version!r}\nBUILD_SHA = {sha!r}\n",
        encoding="utf-8")
    print("Stamped Unbound Frequency HQ", version, sha)


if __name__ == "__main__":
    write_build_identity()
