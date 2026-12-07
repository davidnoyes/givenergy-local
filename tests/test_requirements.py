"""Guard against pip resolving the test toolchain to ancient releases.

homeassistant is deliberately unpinned, so when it moves past the version that
pytest-homeassistant-custom-component pins, pip can backtrack the plugin all the
way to 0.2.1 (pytest 6), which cannot even compile tests on Python 3.14. The
floor in requirements_test.txt prevents that; these tests keep it in place.
"""

from __future__ import annotations

from importlib.metadata import version
from pathlib import Path

from packaging.requirements import Requirement
from packaging.version import Version

_REQUIREMENTS_TEST = Path(__file__).parent.parent / "requirements_test.txt"
_PLUGIN = "pytest-homeassistant-custom-component"


def _plugin_requirement() -> Requirement:
    for line in _REQUIREMENTS_TEST.read_text().splitlines():
        line = line.split("#", 1)[0].strip()
        if line and Requirement(line).name == _PLUGIN:
            return Requirement(line)
    raise AssertionError(f"{_PLUGIN} missing from requirements_test.txt")


def test_plugin_requirement_has_lower_bound() -> None:
    """The plugin must carry a >= floor so pip cannot fall back to old releases."""
    specs = _plugin_requirement().specifier
    assert any(spec.operator == ">=" for spec in specs), (
        f"{_PLUGIN} needs a lower bound in requirements_test.txt"
    )


def test_installed_plugin_satisfies_floor() -> None:
    """The resolver actually honoured the floor in this environment."""
    requirement = _plugin_requirement()
    installed = version(_PLUGIN)
    assert requirement.specifier.contains(installed, prereleases=True), (
        f"installed {_PLUGIN} {installed} does not satisfy {requirement}"
    )


def test_installed_pytest_is_modern() -> None:
    """Old pytest (<8) cannot rewrite assertions on current Python."""
    assert Version(version("pytest")).major >= 8
