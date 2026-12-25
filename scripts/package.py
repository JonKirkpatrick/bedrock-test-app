"""Dispatch Bedrock's proven native packaging workflow for the current platform."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

try:
    from scripts.package_linux import main as package_linux
    from scripts.package_macos import main as package_macos
except ModuleNotFoundError:
    from package_linux import main as package_linux
    from package_macos import main as package_macos

ROOT = Path(__file__).resolve().parents[1]
SUPPORTED_PLATFORMS = ("linux", "macos")


def _current_platform() -> str:
    if sys.platform == "darwin":
        return "macos"
    if sys.platform.startswith("linux"):
        return "linux"
    return sys.platform


def _platform_arguments(
    *,
    root: Path,
    dry_run: bool,
    archive: bool,
    icon: Path | None,
    platform_name: str,
) -> list[str]:
    arguments = ["--root", str(root)]
    if dry_run:
        arguments.append("--dry-run")
    if platform_name == "linux":
        if icon is not None:
            raise ValueError("--icon is only supported for macOS packaging")
        if archive:
            arguments.append("--archive")
    else:
        if archive:
            raise ValueError("--archive is only supported for Linux packaging")
        if icon is not None:
            arguments.extend(["--icon", str(icon)])
    return arguments


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Build the native Bedrock application for the selected platform."
    )
    parser.add_argument(
        "--platform",
        choices=(*SUPPORTED_PLATFORMS, "auto"),
        default="auto",
        help="target packaging workflow; auto selects the current operating system",
    )
    parser.add_argument("--root", type=Path, default=ROOT, help="application repository root")
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="validate configuration and show the build plan without packaging",
    )
    parser.add_argument(
        "--archive",
        action="store_true",
        help="also create the versioned ZIP for a Linux build",
    )
    parser.add_argument("--icon", type=Path, help="optional .icns icon for a macOS build")
    args = parser.parse_args(argv)

    platform_name = _current_platform() if args.platform == "auto" else args.platform
    if platform_name not in SUPPORTED_PLATFORMS:
        print(
            "Packaging failed: unsupported platform "
            f"{platform_name!r}; Bedrock currently supports Linux and macOS",
            file=sys.stderr,
        )
        return 2

    try:
        platform_arguments = _platform_arguments(
            root=args.root.resolve(),
            dry_run=args.dry_run,
            archive=args.archive,
            icon=args.icon,
            platform_name=platform_name,
        )
    except ValueError as exc:
        print(f"Packaging failed: {exc}", file=sys.stderr)
        return 2

    print(f"Selected {platform_name} packaging workflow.", file=sys.stderr)
    if platform_name == "macos":
        return package_macos(platform_arguments)
    return package_linux(platform_arguments)


if __name__ == "__main__":
    raise SystemExit(main())
