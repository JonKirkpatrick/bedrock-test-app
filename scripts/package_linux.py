"""Build Bedrock's Linux PyInstaller proof-of-concept artifact."""

from __future__ import annotations

import argparse
import json
import platform
import shutil
import subprocess
import sys
from dataclasses import dataclass
from importlib.util import find_spec
from pathlib import Path
from tempfile import TemporaryDirectory

try:
    from scripts.package_common import PackageConfig, load_config, render_entry
except ModuleNotFoundError:
    from package_common import PackageConfig, load_config, render_entry


@dataclass(frozen=True, slots=True)
class LinuxBuildPlan:
    config: PackageConfig
    entry_path: Path
    spec_path: Path
    dist_path: Path
    work_path: Path
    artifact_path: Path
    archive_path: Path
    command: tuple[str, ...]


def linux_build_plan(config: PackageConfig) -> LinuxBuildPlan:
    """Construct deterministic Linux paths and the PyInstaller command."""
    build_root = config.root / "build" / "pyinstaller-linux"
    dist_path = config.root / "dist" / "linux"
    artifact_path = dist_path / config.executable
    archive_name = f"{config.executable}-{config.version}-linux-{platform.machine()}.zip"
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
        str(build_root / f"{config.package}-linux.spec"),
    )
    return LinuxBuildPlan(
        config=config,
        entry_path=build_root / "entry.py",
        spec_path=build_root / f"{config.package}-linux.spec",
        dist_path=dist_path,
        work_path=build_root / "work",
        artifact_path=artifact_path,
        archive_path=dist_path / archive_name,
        command=command,
    )


def check_linux_prerequisites() -> dict[str, str]:
    """Check the GTK/WebKitGTK Python bindings required by PyWebView."""
    if sys.platform != "linux":
        raise RuntimeError("Linux packaging prerequisites can only be checked on Linux")
    if find_spec("gi") is None:
        raise RuntimeError(
            'PyGObject is missing; install with `pip install "pywebview[gtk]"` '
            "and the documented system packages"
        )

    import gi

    try:
        gi.require_version("Gtk", "3.0")
        gi.require_version("WebKit2", "4.1")
        from gi.repository import Gtk, WebKit2
    except (ImportError, ValueError) as exc:
        raise RuntimeError(
            "GTK 3 and WebKit2 4.1 introspection libraries are required for Linux packaging"
        ) from exc

    return {
        "pygobject": gi.__version__,
        "gtk": f"{Gtk.get_major_version()}.{Gtk.get_minor_version()}",
        "webkit2": f"{WebKit2.get_major_version()}.{WebKit2.get_minor_version()}",
    }


def render_spec(config: PackageConfig, entry_path: Path) -> str:
    """Render the one-directory Linux PyInstaller specification."""
    return f"""# Generated for the Bedrock Stage 6 Linux proof.
from PyInstaller.utils.hooks import collect_all

datas, binaries, hiddenimports = collect_all({config.package!r})

analysis = Analysis(
    [{str(entry_path)!r}],
    pathex=[{str(config.source_directory)!r}],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    hooksconfig={{
        "gi": {{
            "icons": ["Adwaita"],
            "themes": ["Adwaita"],
            "module-versions": {{"Gtk": "3.0"}},
        }},
    }},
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
    name={config.executable!r},
)
"""


def _write_build_inputs(plan: LinuxBuildPlan) -> None:
    plan.entry_path.parent.mkdir(parents=True, exist_ok=True)
    plan.entry_path.write_text(render_entry(plan.config), encoding="utf-8")
    plan.spec_path.write_text(
        render_spec(plan.config, plan.entry_path),
        encoding="utf-8",
    )


def verify_bundle(plan: LinuxBuildPlan) -> None:
    """Verify the frozen Linux executable and package-owned resources."""
    executable = plan.artifact_path / plan.config.executable
    if not executable.is_file():
        raise RuntimeError(f"Expected Linux executable is missing: {executable}")

    required_suffixes = (
        f"{plan.config.package}/resources/identity.toml",
        f"{plan.config.package}/resources/frontend/index.html",
        f"{plan.config.package}/resources/frontend/assets/app.js",
    )
    bundled_files = [path.as_posix() for path in plan.artifact_path.rglob("*") if path.is_file()]
    for suffix in required_suffixes:
        if not any(path.endswith(suffix) for path in bundled_files):
            raise RuntimeError(f"Bundled package resource is missing: {suffix}")

    with TemporaryDirectory(prefix="bedrock-linux-verify-") as temporary:
        subprocess.run(
            [str(executable), "--show-paths"],
            cwd=temporary,
            capture_output=True,
            check=True,
            text=True,
        )


def create_archive(plan: LinuxBuildPlan) -> Path:
    """Create a versioned ZIP of the one-directory Linux bundle."""
    plan.archive_path.parent.mkdir(parents=True, exist_ok=True)
    shutil.make_archive(
        str(plan.archive_path.with_suffix("")),
        "zip",
        root_dir=plan.dist_path,
        base_dir=plan.artifact_path.name,
    )
    return plan.archive_path


def package(
    root: Path,
    *,
    archive: bool = False,
    dry_run: bool = False,
) -> tuple[LinuxBuildPlan, dict[str, str] | None]:
    """Prepare and, on Linux, execute the Stage 6 build."""
    config = load_config(root)
    plan = linux_build_plan(config)
    compile(render_entry(config), str(plan.entry_path), "exec")
    compile(render_spec(config, plan.entry_path), str(plan.spec_path), "exec")

    if dry_run:
        return plan, None
    if sys.platform != "linux":
        raise RuntimeError("The Linux native package can only be built on Linux")
    if find_spec("PyInstaller") is None:
        raise RuntimeError('PyInstaller is missing; install with `pip install -e ".[packaging]"`')
    prerequisites = check_linux_prerequisites()
    _write_build_inputs(plan)
    subprocess.run(plan.command, cwd=config.root, check=True)
    verify_bundle(plan)
    if archive:
        create_archive(plan)
    return plan, prerequisites


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Build the Bedrock Linux PyInstaller bundle.")
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument(
        "--archive",
        action="store_true",
        help="also create a versioned ZIP of the one-directory artifact",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="validate metadata and show the build plan without invoking PyInstaller",
    )
    args = parser.parse_args(argv)

    try:
        plan, prerequisites = package(
            args.root.resolve(),
            archive=args.archive,
            dry_run=args.dry_run,
        )
    except (OSError, ValueError, RuntimeError, subprocess.CalledProcessError) as exc:
        print(f"Linux packaging failed: {exc}", file=sys.stderr)
        return 1

    output = {
        "application": plan.config.name,
        "version": plan.config.version,
        "package": plan.config.package,
        "entry": str(plan.entry_path),
        "spec": str(plan.spec_path),
        "artifact": str(plan.artifact_path),
        "archive": str(plan.archive_path) if args.archive else None,
        "command": list(plan.command),
        "prerequisites": prerequisites,
    }
    print(json.dumps(output, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
