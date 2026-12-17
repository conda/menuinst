"""Unit tests for the ``.desktop`` file written by ``LinuxMenuItem``."""

from __future__ import annotations

import shlex
import subprocess
import sys

import pytest
from conftest import PLATFORM

from menuinst.platforms.linux import LinuxMenu, LinuxMenuItem

pytestmark = pytest.mark.skipif(
    PLATFORM != "linux", reason="This file contains tests that are Linux only."
)


@pytest.fixture()
def desktop_entry(tmp_path, monkeypatch):
    """Return a factory that writes a desktop entry and hands back its contents."""
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "config"))
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path / "data"))
    base_prefix = tmp_path / "base"
    prefix = base_prefix / "envs" / "test"
    prefix.mkdir(parents=True)

    def factory(**metadata) -> dict[str, str]:
        menu = LinuxMenu("Test Menu", prefix=str(prefix), base_prefix=str(base_prefix))
        menu._ensure_directories_exist()
        metadata = {"name": "Test Item", "activate": False, **metadata}
        item = LinuxMenuItem(menu, metadata)
        item._write_desktop_file()
        return dict(
            line.split("=", 1) for line in item.location.read_text().splitlines() if "=" in line
        )

    return factory


def test_no_mime_type_has_no_field_code(desktop_entry):
    entry = desktop_entry(command=["echo", "hi"])
    assert not entry["Exec"].endswith(("%f", "%F", "%u", "%U"))


def test_mime_type_adds_file_field_code(desktop_entry):
    entry = desktop_entry(
        command=["echo", "hi"],
        platforms={"linux": {"MimeType": ["application/x-menuinst"]}},
    )
    assert entry["Exec"].endswith('"$@"\' name_placeholder %f')


@pytest.mark.parametrize(
    "mime_type",
    (
        pytest.param(["x-scheme-handler/menuinst"], id="url-only"),
        pytest.param(["x-scheme-handler/menuinst", "application/x-menuinst"], id="url-first"),
        pytest.param(["application/x-menuinst", "x-scheme-handler/menuinst"], id="file-first"),
        pytest.param("application/x-menuinst;x-scheme-handler/menuinst;", id="string"),
    ),
)
def test_url_scheme_handler_adds_url_field_code(desktop_entry, mime_type):
    entry = desktop_entry(command=["echo", "hi"], platforms={"linux": {"MimeType": mime_type}})
    assert entry["Exec"].endswith('"$@"\' name_placeholder %u')


@pytest.mark.parametrize("field_code", ("%f", "%F", "%u", "%U"))
def test_existing_field_code_is_not_duplicated(desktop_entry, field_code):
    entry = desktop_entry(
        command=["echo", field_code],
        platforms={"linux": {"MimeType": ["application/x-menuinst", "x-scheme-handler/menuinst"]}},
    )
    assert entry["Exec"].count("%") == 1
    assert field_code in entry["Exec"]
    for other in ("%f", "%F", "%u", "%U"):
        if other != field_code:
            assert other not in entry["Exec"]
    assert '"$@"' not in entry["Exec"]


def test_field_code_argument_reaches_the_command(desktop_entry, tmp_path):
    """The launcher's argument must survive `bash -c` and land in the command."""
    written = tmp_path / "written.txt"
    entry = desktop_entry(
        command=[
            sys.executable,
            "-c",
            f"import pathlib, sys; pathlib.Path({str(written)!r}).write_text(sys.argv[1])",
        ],
        platforms={"linux": {"MimeType": ["application/x-menuinst"]}},
    )
    opened = tmp_path / "opened.menuinst"
    opened.touch()
    # Stand in for the file manager, which substitutes the field code before
    # splitting `Exec` into arguments.
    subprocess.run(shlex.split(entry["Exec"].replace("%f", str(opened))), check=True)
    assert written.read_text() == str(opened)
