import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

from scripts.initialize import InitConfig, initialize
from scripts.package import main

REPOSITORY = Path(__file__).resolve().parents[1]


def test_dispatches_linux_dry_run(monkeypatch, capsys):
    monkeypatch.setattr("scripts.package._current_platform", lambda: "linux")
    monkeypatch.setattr(
        "scripts.package.package_linux",
        lambda arguments: 0 if arguments == ["--root", str(REPOSITORY), "--dry-run"] else 1,
    )

    assert main(["--dry-run"]) == 0
    assert "Selected linux packaging workflow." in capsys.readouterr().err


def test_dispatches_macos_options(monkeypatch, tmp_path, capsys):
    icon = tmp_path / "application.icns"
    monkeypatch.setattr("scripts.package._current_platform", lambda: "darwin")
    observed = {}

    def fake_macos(arguments):
        observed["arguments"] = arguments
        return 0

    monkeypatch.setattr("scripts.package.package_macos", fake_macos)
    monkeypatch.setattr("scripts.package._current_platform", lambda: "macos")

    assert main(["--icon", str(icon), "--dry-run"]) == 0
    assert observed["arguments"] == [
        "--root",
        str(REPOSITORY),
        "--dry-run",
        "--icon",
        str(icon),
    ]
    assert "Selected macos packaging workflow." in capsys.readouterr().err


def test_rejects_platform_specific_option_on_other_platform(monkeypatch, capsys):
    monkeypatch.setattr("scripts.package._current_platform", lambda: "linux")

    assert main(["--icon", "application.icns"]) == 2
    assert "--icon is only supported for macOS" in capsys.readouterr().err


def test_rejects_unsupported_current_platform(monkeypatch, capsys):
    monkeypatch.setattr("scripts.package._current_platform", lambda: "win32")

    assert main([]) == 2
    assert "unsupported platform 'win32'" in capsys.readouterr().err


def test_initialized_project_invokes_common_packaging_command(tmp_path):
    root = tmp_path / "derived"
    shutil.copytree(
        REPOSITORY,
        root,
        ignore=shutil.ignore_patterns(
            ".git",
            ".pytest_cache",
            ".venv",
            "__pycache__",
            "*.egg-info",
            "build",
            "dist",
        ),
    )
    initialize(
        root,
        InitConfig(
            app_name="Forma",
            app_id="forma-app",
            description="A derived application",
            package="forma",
            distribution="forma-distribution",
            executable="forma-app",
        ),
    )
    environment = os.environ.copy()
    environment.pop("PYTHONPATH", None)

    result = subprocess.run(
        [
            sys.executable,
            str(root / "scripts" / "package.py"),
            "--platform",
            "linux",
            "--root",
            str(root),
            "--dry-run",
        ],
        cwd=tmp_path,
        env=environment,
        capture_output=True,
        check=False,
        text=True,
    )

    assert result.returncode == 0, result.stdout + result.stderr
    output = json.loads(result.stdout)
    assert output["application"] == "Forma"
    assert output["package"] == "forma"
    assert output["artifact"].endswith("dist/linux/forma-app")
