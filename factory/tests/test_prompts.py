"""Tests that prompts ship with the package and never go missing silently."""

import subprocess
import sys
import zipfile
from pathlib import Path
from typing import get_args

import pytest

from factory.agents import AgentName, load_prompt

PROJECT = Path(__file__).parents[1]


@pytest.mark.parametrize("name", get_args(AgentName))
def test_prompt_loads(name: AgentName) -> None:
    assert load_prompt(name).startswith("You are the ")


def test_missing_prompt_is_an_error() -> None:
    with pytest.raises(FileNotFoundError):
        load_prompt("does-not-exist")  # type: ignore[arg-type]


def test_built_wheel_contains_every_prompt(tmp_path: Path) -> None:
    subprocess.run(
        [sys.executable, "-m", "hatchling", "build", "-t", "wheel", "-d", str(tmp_path)],
        cwd=PROJECT,
        check=True,
        capture_output=True,
    )
    (wheel,) = tmp_path.glob("*.whl")
    names = zipfile.ZipFile(wheel).namelist()
    for name in get_args(AgentName):
        assert f"factory/agents/{name}/prompt.md" in names
