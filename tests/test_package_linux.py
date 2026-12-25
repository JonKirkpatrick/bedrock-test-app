import json
import shutil
import sys
from pathlib import Path
from types import SimpleNamespace
from zipfile import ZipFile

import pytest

from scripts.initialize import InitConfig, initialize
from scripts.package_common import load_config, render_entry
from scripts.package_linux import (
    check_linux_prerequisites,
    create_archive,
    linux_build_plan,
    main,
    package,
    render_spec,
    verify_bundle,
)

REPOSITORY = Path(__file__).resolve().parents[1]


def test_dry_run_generates_valid_linux_spec_without_writing(tmp_path, capsys):
    root = tmp_path / "project"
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
    plan, prerequisites = package(root, dry_run=True)

    assert prerequisites is None
    assert not plan.entry_path.exists()
    assert not plan.spec_path.exists()
    compile(render_spec(plan.config, plan.entry_path), str(plan.spec_path), "exec")
    assert main(["--root", str(root), "--dry-run"]) == 0
    output = json.loads(capsys.readouterr().out)
    assert output["artifact"].endswith("dist/linux/bedrock")
    assert output["archive"] is None


def test_non_linux_build_fails_before_writing(monkeypatch, tmp_path):
    root = tmp_path / "project"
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
    monkeypatch.setattr("scripts.package_linux.sys.platform", "darwin")

    with pytest.raises(RuntimeError, match="only be built on Linux"):
        package(root)

    assert not (root / "build" / "pyinstaller-linux").exists()


def test_packager_follows_initialized_package_identity(tmp_path):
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

    config = load_config(root)
    plan = linux_build_plan(config)

    assert config.package == "forma"
    assert plan.artifact_path.name == "forma-app"
    assert "collect_all('forma')" in render_spec(config, plan.entry_path)
    assert '"icons": ["Adwaita"]' in render_spec(config, plan.entry_path)
    assert '"themes": ["Adwaita"]' in render_spec(config, plan.entry_path)
    assert render_entry(config) == (
        "from forma.desktop.launcher import main\n\nraise SystemExit(main())\n"
    )


def test_prerequisite_check_reports_missing_gi(monkeypatch):
    monkeypatch.setattr("scripts.package_linux.sys.platform", "linux")
    monkeypatch.setattr(
        "scripts.package_linux.find_spec", lambda name: None if name == "gi" else True
    )

    with pytest.raises(RuntimeError, match="PyGObject"):
        check_linux_prerequisites()


def test_verifies_completed_linux_bundle(monkeypatch, tmp_path):
    config = load_config(REPOSITORY)
    plan = linux_build_plan(config)
    artifact = tmp_path / config.executable
    executable = artifact / config.executable
    executable.parent.mkdir(parents=True)
    executable.write_text("#!/bin/sh\nexit 0\n")
    resource_root = artifact / "internal" / config.package / "resources" / "frontend" / "assets"
    resource_root.mkdir(parents=True)
    (resource_root.parent / "index.html").write_text("index")
    (resource_root / "app.js").write_text("asset")
    (artifact / "internal" / config.package / "resources" / "identity.toml").write_text("identity")
    completed = type(plan)(
        config=plan.config,
        entry_path=plan.entry_path,
        spec_path=plan.spec_path,
        dist_path=tmp_path,
        work_path=plan.work_path,
        artifact_path=artifact,
        archive_path=plan.archive_path,
        command=plan.command,
    )
    monkeypatch.setattr("scripts.package_linux.subprocess.run", lambda *args, **kwargs: None)

    verify_bundle(completed)


def test_creates_versioned_archive_from_bundle(tmp_path):
    config = load_config(REPOSITORY)
    plan = linux_build_plan(config)
    artifact = tmp_path / config.executable
    artifact.mkdir()
    (artifact / "marker.txt").write_text("artifact")
    completed = type(plan)(
        config=plan.config,
        entry_path=plan.entry_path,
        spec_path=plan.spec_path,
        dist_path=tmp_path,
        work_path=plan.work_path,
        artifact_path=artifact,
        archive_path=tmp_path / f"{config.executable}-{config.version}-linux-test.zip",
        command=plan.command,
    )

    archive_path = create_archive(completed)

    with ZipFile(archive_path) as archive:
        assert f"{config.executable}/marker.txt" in archive.namelist()


def test_prerequisite_check_reports_available_native_dependencies(monkeypatch):
    required_versions = []
    fake_repository = SimpleNamespace(
        Gtk=SimpleNamespace(
            get_major_version=lambda: 3,
            get_minor_version=lambda: 24,
        ),
        WebKit2=SimpleNamespace(
            get_major_version=lambda: 2,
            get_minor_version=lambda: 52,
        ),
    )
    fake_gi = SimpleNamespace(
        __version__="3.50.0",
        require_version=lambda name, version: required_versions.append((name, version)),
        repository=fake_repository,
    )
    monkeypatch.setattr("scripts.package_linux.sys.platform", "linux")
    monkeypatch.setattr("scripts.package_linux.find_spec", lambda name: object())
    monkeypatch.setitem(sys.modules, "gi", fake_gi)
    monkeypatch.setitem(sys.modules, "gi.repository", fake_repository)

    prerequisites = check_linux_prerequisites()

    assert required_versions == [("Gtk", "3.0"), ("WebKit2", "4.1")]
    assert prerequisites == {
        "pygobject": "3.50.0",
        "gtk": "3.24",
        "webkit2": "2.52",
    }
