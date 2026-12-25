import json
import plistlib
import shutil
from pathlib import Path

import pytest

from scripts.initialize import InitConfig, initialize
from scripts.package_common import load_config, render_entry
from scripts.package_macos import (
    build_plan,
    main,
    package,
    render_spec,
    verify_app,
)

REPOSITORY = Path(__file__).resolve().parents[1]


def test_loads_current_macos_package_configuration():
    config = load_config(REPOSITORY)

    assert config.name == "Bedrock Example"
    assert config.bundle_identifier == "bedrock-example"
    assert config.package == "bedrock"
    assert config.executable == "bedrock"
    assert config.version == "0.1.0"


def test_dry_run_generates_valid_macos_spec_without_writing(capsys):
    plan = package(REPOSITORY, dry_run=True)

    assert not plan.entry_path.exists()
    assert not plan.spec_path.exists()
    compile(render_spec(plan.config, plan.entry_path), str(plan.spec_path), "exec")
    assert main(["--root", str(REPOSITORY), "--dry-run"]) == 0
    output = json.loads(capsys.readouterr().out)
    assert output["bundle_identifier"] == "bedrock-example"
    assert output["dist"].endswith("dist/macos")
    assert output["command"][-1].endswith("bedrock-macos.spec")


def test_non_macos_build_fails_before_writing(monkeypatch, tmp_path):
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
    monkeypatch.setattr("scripts.package_macos.sys.platform", "linux")

    with pytest.raises(RuntimeError, match="only be built on macOS"):
        package(root)

    assert not (root / "build" / "pyinstaller-macos").exists()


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
    plan = package(root, dry_run=True)

    assert config.package == "forma"
    assert config.executable == "forma-app"
    assert config.bundle_identifier == "forma-app"
    spec = render_spec(config, plan.entry_path)
    assert "collect_all('forma')" in spec
    assert render_entry(config) == (
        "from forma.desktop.launcher import main\n\nraise SystemExit(main())\n"
    )
    assert "'Forma.app'" in spec


def test_packager_rejects_non_icns_icon(tmp_path):
    icon = tmp_path / "icon.png"
    icon.write_bytes(b"not-an-icon")

    with pytest.raises(ValueError, match=r"\.icns"):
        package(REPOSITORY, icon=icon, dry_run=True)


def test_verifies_completed_app_metadata_and_resources(tmp_path):
    config = load_config(REPOSITORY)
    plan = build_plan(config)
    contents = tmp_path / "macos" / f"{config.name}.app" / "Contents"
    (contents / "MacOS").mkdir(parents=True)
    (contents / "MacOS" / config.executable).write_text("#!/bin/sh\n")
    resource_root = (
        contents / "Resources" / "app" / config.package / "resources" / "frontend" / "assets"
    )
    resource_root.mkdir(parents=True)
    (resource_root.parent / "index.html").write_text("index")
    (resource_root / "app.js").write_text("asset")
    (contents / "Resources" / "app" / config.package / "resources" / "identity.toml").write_text(
        "identity"
    )
    with (contents / "Info.plist").open("wb") as stream:
        plistlib.dump(
            {
                "CFBundleIdentifier": config.bundle_identifier,
                "CFBundleDisplayName": config.name,
                "CFBundleShortVersionString": config.version,
                "CFBundleGetInfoString": config.description,
            },
            stream,
        )

    synthetic = type(plan)(
        config=plan.config,
        entry_path=plan.entry_path,
        spec_path=plan.spec_path,
        dist_path=tmp_path / "macos",
        work_path=plan.work_path,
        command=plan.command,
    )
    verify_app(synthetic)
