"""One version everywhere: packages, workspace, Windows version resource, changelog."""

import re
import tomllib
from pathlib import Path

import mediabatch

ROOT = Path(__file__).parents[1]


def test_versions_agree() -> None:
    v = mediabatch.__version__
    for p in (
        "pyproject.toml",
        "packages/mediabatch-core/pyproject.toml",
        "apps/mediabatch-gui/pyproject.toml",
    ):
        assert tomllib.loads((ROOT / p).read_text(encoding="utf-8"))["project"]["version"] == v, p
    res = (ROOT / "packaging" / "version.txt").read_text(encoding="utf-8")
    assert f"'FileVersion', '{v}'" in res and f"'ProductVersion', '{v}'" in res
    nums = tuple(int(x) for x in v.split("."))
    assert f"filevers=({nums[0]}, {nums[1]}, {nums[2]}, 0)" in res
    changelog = (ROOT / "CHANGELOG.md").read_text(encoding="utf-8")
    assert re.search(rf"^## \[{re.escape(v)}\]", changelog, re.M), "CHANGELOG has no entry for this version"
