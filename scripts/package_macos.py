"""Build Bedrock's macOS PyInstaller proof-of-concept artifact."""

from __future__ import annotations

import argparse
import json
import plistlib
import subprocess
import sys
from dataclasses import dataclass
from importlib.util import find_spec
from pathlib import Path

try:
    from scripts.package_common import ROOT, PackageConfig, load_config, render_entry
except ModuleNotFoundError:
    from package_common import ROOT, PackageConfig, load_config, render_entry


@dataclass(frozen=True, slots=True)
class MacBuildPlan:
    config: PackageConfig
    entry_path: Path
    spec_path: Path
    dist_path: Path
    work_path: Path
    command: tuple[str, ...]

    @property
    def app_path(self) -> Path:
        return self.dist_path / f"{self.config.name}.app"


def build_plan(
    config: PackageConfig,
    *,
    icon: Path | None = None,
) -> MacBuildPlan:
    """Construct the deterministic Stage 5 build paths and PyInstaller command."""
    build_root = config.root / "build" / "pyinstaller-macos"
    dist_path = config.root / "dist" / "macos"
    entry_path = build_root / "entry.py"
    spec_path = build_root / f"{config.package}-macos.spec"
    if icon is not None:
        icon = icon.resolve()
        if icon.suffix.lower() != ".icns":
            raise ValueError("macOS packaging icons must use the .icns format")
        if not icon.is_file():
            raise ValueError(f"macOS packaging icon is missing: {icon}")

    command = (
        sys.executable,
        "-m",
        "PyInstaller",
        "--noconfirm",
        "--clean",
        "--distpath",
        str(dist_path),
        "--workpath",
        str(build_root / "work"),
        str(spec_path),
    )
    return MacBuildPlan(
        config=config,
        entry_path=entry_path,
        spec_path=spec_path,
        dist_path=dist_path,
        work_path=build_root / "work",
        command=command,
    )


def render_spec(config: PackageConfig, entry_path: Path, icon: Path | None = None) -> str:
    """Render the one-directory macOS app specification."""
    info_plist = {
        "CFBundleDisplayName": config.name,
        "CFBundleGetInfoString": config.description,
        "NSHighResolutionCapable": True,
    }
    icon_literal = repr(str(icon)) if icon is not None else "None"
    return f"""# Generated for the Bedrock Stage 5 macOS proof of concept.
from PyInstaller.utils.hooks import collect_all

datas, binaries, hiddenimports = collect_all({config.package!r})

analysis = Analysis(
    [{str(entry_path)!r}],
    pathex=[{str(config.source_directory)!r}],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
)
pyz = PYZ(analysis.pure)
executable = EXE(
    pyz,
    analysis.scripts,
    [],
    exclude_binaries=True,
    name={config.executable!r},
    console=False,
)
collection = COLLECT(
    executable,
    analysis.binaries,
    analysis.datas,
    name={config.name!r},
)
app = BUNDLE(
    collection,
    name={f"{config.name}.app"!r},
    icon={icon_literal},
    bundle_identifier={config.bundle_identifier!r},
    version={config.version!r},
    info_plist={info_plist!r},
)
"""


def _write_build_inputs(plan: MacBuildPlan, icon: Path | None) -> None:
    plan.entry_path.parent.mkdir(parents=True, exist_ok=True)
    plan.entry_path.write_text(render_entry(plan.config), encoding="utf-8")
    plan.spec_path.write_text(
        render_spec(plan.config, plan.entry_path, icon),
        encoding="utf-8",
    )


def verify_app(plan: MacBuildPlan) -> None:
    """Inspect the completed .app for required metadata and package resources."""
    if not plan.app_path.is_dir():
        raise RuntimeError(f"Expected macOS app bundle is missing: {plan.app_path}")

    contents = plan.app_path / "Contents"
    executable = contents / "MacOS" / plan.config.executable
    if not executable.is_file():
        raise RuntimeError(f"Expected bundle executable is missing: {executable}")

    info_path = contents / "Info.plist"
    with info_path.open("rb") as stream:
        info = plistlib.load(stream)
    expected_metadata = {
        "CFBundleIdentifier": plan.config.bundle_identifier,
        "CFBundleDisplayName": plan.config.name,
        "CFBundleShortVersionString": plan.config.version,
        "CFBundleGetInfoString": plan.config.description,
    }
    for key, value in expected_metadata.items():
        if info.get(key) != value:
            raise RuntimeError(f"Bundle metadata does not match {key}: {info.get(key)!r}")

    resource_root = f"{plan.config.package}/resources"
    required_suffixes = (
        f"{resource_root}/identity.toml",
        f"{resource_root}/frontend/index.html",
        f"{resource_root}/frontend/assets/app.js",
    )
    bundled_files = [path.as_posix() for path in contents.rglob("*") if path.is_file()]
    for suffix in required_suffixes:
        if not any(path.endswith(suffix) for path in bundled_files):
            raise RuntimeError(f"Bundled package resource is missing: {suffix}")


def package(
    root: Path = ROOT,
    *,
    icon: Path | None = None,
    dry_run: bool = False,
) -> MacBuildPlan:
    """Prepare and, on macOS, execute the Stage 5 build."""
    config = load_config(root)
    plan = build_plan(config, icon=icon)
    entry_content = render_entry(config)
    spec_content = render_spec(config, plan.entry_path, icon)
    compile(entry_content, str(plan.entry_path), "exec")
    compile(spec_content, str(plan.spec_path), "exec")

    if dry_run:
        return plan
    if sys.platform != "darwin":
        raise RuntimeError("The macOS native package can only be built on macOS")
    if find_spec("PyInstaller") is None:
        raise RuntimeError('PyInstaller is missing; install with `pip install -e ".[packaging]"`')
    _write_build_inputs(plan, icon)
    subprocess.run(plan.command, cwd=config.root, check=True)
    verify_app(plan)
    return plan


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Build the Bedrock macOS PyInstaller app.")
    parser.add_argument("--root", type=Path, default=ROOT, help="application repository root")
    parser.add_argument("--icon", type=Path, help="optional .icns application icon")
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="validate metadata and show the build plan without invoking PyInstaller",
    )
    args = parser.parse_args(argv)

    try:
        plan = package(args.root, icon=args.icon, dry_run=args.dry_run)
    except (OSError, ValueError, RuntimeError, subprocess.CalledProcessError) as exc:
        print(f"macOS packaging failed: {exc}", file=sys.stderr)
        return 1

    output = {
        "application": plan.config.name,
        "bundle_identifier": plan.config.bundle_identifier,
        "version": plan.config.version,
        "package": plan.config.package,
        "entry": str(plan.entry_path),
        "spec": str(plan.spec_path),
        "dist": str(plan.dist_path),
        "app": str(plan.app_path),
        "command": list(plan.command),
    }
    print(json.dumps(output, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
