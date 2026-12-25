"""Access read-only resources shipped with the application package."""

from __future__ import annotations

import shutil
from collections.abc import Iterator
from contextlib import contextmanager
from importlib.resources import files
from importlib.resources.abc import Traversable
from pathlib import Path
from tempfile import TemporaryDirectory

RESOURCE_DIRECTORY = "resources"


def resource(*parts: str) -> Traversable:
    """Resolve a resource relative to the application's package."""
    current = files(__package__)
    for part in (RESOURCE_DIRECTORY, *parts):
        current = current.joinpath(part)
    return current


def read_text(*parts: str) -> str:
    """Read one UTF-8 runtime resource."""
    relative = "/".join(parts)
    try:
        return resource(*parts).read_text(encoding="utf-8")
    except (FileNotFoundError, IsADirectoryError, NotADirectoryError) as exc:
        raise RuntimeError(f"Runtime resource is missing: {relative}") from exc


@contextmanager
def resources_directory() -> Iterator[Path]:
    """Yield a filesystem directory for all packaged runtime resources."""
    resources = resource()
    if isinstance(resources, Path):
        if not resources.is_dir():
            raise RuntimeError("Runtime resources are not a directory")
        yield resources
        return

    with TemporaryDirectory(prefix=f"{__package__}-resources-") as temporary:
        destination = Path(temporary) / RESOURCE_DIRECTORY
        _copy_directory(resources, destination)
        yield destination


@contextmanager
def frontend_directory() -> Iterator[Path]:
    """Yield a filesystem directory for the packaged frontend."""
    frontend = resource("frontend")
    if isinstance(frontend, Path):
        if not frontend.is_dir():
            raise RuntimeError("Runtime frontend resource is not a directory")
        yield frontend
        return

    with TemporaryDirectory(prefix=f"{__package__}-frontend-") as temporary:
        destination = Path(temporary) / "frontend"
        _copy_directory(frontend, destination)
        yield destination


def _copy_directory(source: Traversable, destination: Path) -> None:
    destination.mkdir(parents=True, exist_ok=True)
    try:
        entries = list(source.iterdir())
    except (FileNotFoundError, NotADirectoryError) as exc:
        raise RuntimeError("Runtime resource directory is missing") from exc

    for entry in entries:
        target = destination / entry.name
        if entry.is_dir():
            _copy_directory(entry, target)
        elif entry.is_file():
            with entry.open("rb") as source_file, target.open("wb") as target_file:
                shutil.copyfileobj(source_file, target_file)
        else:
            raise RuntimeError(f"Unsupported runtime resource entry: {entry.name}")
