import json
import plistlib
import shutil
from pathlib import Path

import pytest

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

    assert config.name == "Resume Builder"
    assert config.bundle_identifier == "resume-builder"
    assert config.package == "resume_builder"
    assert config.executable == "resume-builder"
    assert config.version == "0.1.0"


def test_dry_run_generates_valid_macos_spec_without_writing(capsys):
    plan = package(REPOSITORY, dry_run=True)

    assert not plan.entry_path.exists()
    assert not plan.spec_path.exists()
    compile(render_spec(plan.config, plan.entry_path), str(plan.spec_path), "exec")
    assert main(["--root", str(REPOSITORY), "--dry-run"]) == 0
    output = json.loads(capsys.readouterr().out)
    assert output["bundle_identifier"] == "resume-builder"
    assert output["dist"].endswith("dist/macos")
    assert output["command"][-1].endswith("resume_builder-macos.spec")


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


def test_packager_follows_initialized_package_identity():
    config = load_config(REPOSITORY)
    plan = package(REPOSITORY, dry_run=True)

    assert config.package == "resume_builder"
    assert config.executable == "resume-builder"
    assert config.bundle_identifier == "resume-builder"
    spec = render_spec(config, plan.entry_path)
    assert "collect_all('resume_builder')" in spec
    assert render_entry(config) == (
        "from resume_builder.desktop.launcher import main\n\n"
        "raise SystemExit(main())\n"
    )
    assert "'Resume Builder.app'" in spec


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
