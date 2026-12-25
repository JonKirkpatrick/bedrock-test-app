"""Initialize a repository created from the Bedrock template.

Initialization changes structural Python/package metadata and writes the
established identity. It deliberately does not rebrand arbitrary application
text or rewrite the Bedrock environment-variable namespace.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import tomllib
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CONFIG_PATH = ROOT / "bedrock-init.toml"
MARKER_PATH = ROOT / ".bedrock-initialized"
METADATA_PATH = Path(".bedrock/metadata.toml")
IDENTITY_RESOURCE = Path("resources/identity.toml")
FRONTEND_RESOURCE = Path("resources/frontend")

PACKAGE_PATTERN = re.compile(r"^[A-Za-z_]\w*$")
DIST_NAME_PATTERN = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_-]*$")
APP_ID_PATTERN = re.compile(r"^[a-z][a-z0-9]*(?:-[a-z0-9]+)*$")
VERSION_PATTERN = re.compile(r"^(0|[1-9]\d*)\.(0|[1-9]\d*)\.(0|[1-9]\d*)(?:[-+][0-9A-Za-z.-]+)?$")


@dataclass(frozen=True, slots=True)
class InitConfig:
    app_name: str
    app_id: str
    description: str
    package: str
    distribution: str
    executable: str


def load_config(path: Path = CONFIG_PATH) -> InitConfig:
    """Load and validate the one-time initialization input."""
    try:
        raw = tomllib.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError as exc:
        raise ValueError(f"Configuration file not found: {path}") from exc
    except tomllib.TOMLDecodeError as exc:
        raise ValueError(f"Invalid TOML in {path}: {exc}") from exc

    try:
        application = raw["application"]
        python = raw["python"]
        config = InitConfig(
            app_name=application["name"],
            app_id=application["id"],
            description=application["description"],
            package=python["package"],
            distribution=python["distribution"],
            executable=python["executable"],
        )
    except (KeyError, TypeError) as exc:
        raise ValueError(f"Missing or invalid configuration field: {exc}") from exc

    for field_name in (
        "app_name",
        "app_id",
        "description",
        "package",
        "distribution",
        "executable",
    ):
        value = getattr(config, field_name)
        if not isinstance(value, str) or not value.strip():
            raise ValueError(f"{field_name} must be a non-empty string")

    if not APP_ID_PATTERN.fullmatch(config.app_id):
        raise ValueError("application.id must be a lowercase hyphen-separated identifier")
    if not PACKAGE_PATTERN.fullmatch(config.package):
        raise ValueError("python.package must be a valid Python identifier")
    if not DIST_NAME_PATTERN.fullmatch(config.distribution):
        raise ValueError(
            "python.distribution may contain letters, digits, hyphens, and underscores"
        )
    if not DIST_NAME_PATTERN.fullmatch(config.executable):
        raise ValueError("python.executable may contain letters, digits, hyphens, and underscores")

    return config


def _python_files(root: Path):
    """Yield Python source and test files whose package imports need rewriting."""
    for directory in (root / "src", root / "tests"):
        if not directory.exists():
            continue
        for path in directory.rglob("*.py"):
            if any(
                part in {".git", ".venv", "__pycache__", "build", "dist"}
                for part in path.relative_to(root).parts
            ):
                continue
            yield path


def _load_template_python_identity(root: Path) -> dict[str, str]:
    """Read and validate the package-owned identity and Bedrock console entry point."""
    identity_paths = list((root / "src").glob("*/resources/identity.toml"))
    if len(identity_paths) != 1:
        raise ValueError("Expected exactly one package-owned Bedrock identity resource in src/")

    try:
        identity = tomllib.loads(identity_paths[0].read_text(encoding="utf-8"))
        python = identity["python"]
        values = {
            "package": python["package"],
            "distribution": python["distribution"],
            "executable": python["executable"],
        }
        project_data = tomllib.loads((root / "pyproject.toml").read_text(encoding="utf-8"))
        project = project_data["project"]
        scripts = project["scripts"]
    except (OSError, tomllib.TOMLDecodeError, KeyError, TypeError) as exc:
        raise ValueError(
            f"Template identity or project metadata is incomplete or invalid: {exc}"
        ) from exc
    if not all(isinstance(value, str) and value.strip() for value in values.values()):
        raise ValueError("Template Python identity fields must be non-empty strings")
    if not PACKAGE_PATTERN.fullmatch(values["package"]):
        raise ValueError("Template identity package must be a valid Python identifier")
    expected_identity_path = root / "src" / values["package"] / IDENTITY_RESOURCE
    if identity_paths[0].resolve() != expected_identity_path.resolve():
        raise ValueError(
            "Template identity package does not match the directory containing identity.toml"
        )
    if project.get("name") != values["distribution"]:
        raise ValueError(
            "Template identity distribution does not match pyproject.toml project.name"
        )
    expected_entry_point = f"{values['package']}.desktop.launcher:main"
    if not isinstance(scripts, dict) or scripts.get(values["executable"]) != expected_entry_point:
        raise ValueError(
            "Unexpected or missing Bedrock console entry point; "
            "refusing to rewrite an unfamiliar project"
        )
    return values


def build_changes(root: Path, config: InitConfig) -> dict[Path, str]:
    """Build proposed structural changes without modifying the project."""
    pyproject_path = root / "pyproject.toml"
    template_identity = _load_template_python_identity(root)
    template_package = template_identity["package"]
    template_distribution = template_identity["distribution"]
    template_executable = template_identity["executable"]
    old_package_dir = root / "src" / template_package
    if not pyproject_path.is_file():
        raise ValueError(f"Not a Bedrock project: {pyproject_path} is missing")
    if not old_package_dir.is_dir():
        raise ValueError(f"Expected template package directory: {old_package_dir}")

    try:
        project_data = tomllib.loads(pyproject_path.read_text(encoding="utf-8"))
        project = project_data["project"]
        scripts = project["scripts"]
        current_distribution = project["name"]
        current_entry_point = scripts[template_executable]
    except (OSError, tomllib.TOMLDecodeError, KeyError, TypeError) as exc:
        raise ValueError(f"Invalid Bedrock pyproject.toml: {exc}") from exc

    expected_entry_point = f"{template_package}.desktop.launcher:main"
    if current_entry_point != expected_entry_point:
        raise ValueError(
            "Unexpected Bedrock console entry point; refusing to rewrite an unfamiliar project"
        )
    if current_distribution != template_distribution:
        raise ValueError(
            "Unexpected Bedrock distribution name; refusing to rewrite an unfamiliar project"
        )

    original_pyproject = pyproject_path.read_text(encoding="utf-8")
    pyproject = original_pyproject.replace(
        f"name = {json.dumps(current_distribution)}",
        f"name = {json.dumps(config.distribution)}",
        1,
    )
    old_description = project.get("description", "")
    pyproject = pyproject.replace(
        f"description = {json.dumps(old_description)}",
        f"description = {json.dumps(config.description)}",
        1,
    )
    pyproject = pyproject.replace(
        f'{template_executable} = "{expected_entry_point}"',
        f'{config.executable} = "{config.package}.desktop.launcher:main"',
        1,
    )

    changes: dict[Path, str] = {}
    if pyproject != original_pyproject:
        changes[pyproject_path] = pyproject

    if config.package != template_package:
        for path in _python_files(root):
            original = path.read_text(encoding="utf-8")
            updated = original.replace(f"{template_package}.", f"{config.package}.")
            if updated != original:
                changes[path] = updated

    return changes


def _identity_content(config: InitConfig) -> str:
    return (
        "# Authoritative application identity. Updated only by initialization or rebranding.\n\n"
        "[application]\n"
        f"name = {json.dumps(config.app_name)}\n"
        f"id = {json.dumps(config.app_id)}\n"
        f"description = {json.dumps(config.description)}\n\n"
        "[python]\n"
        f"package = {json.dumps(config.package)}\n"
        f"distribution = {json.dumps(config.distribution)}\n"
        f"executable = {json.dumps(config.executable)}\n"
    )


def validate_initialized_project(root: Path) -> None:
    """Verify identity, package layout, distribution metadata, and template provenance."""
    try:
        coordinates = _load_template_python_identity(root)
        package_dir = root / "src" / coordinates["package"]
        identity = tomllib.loads((package_dir / IDENTITY_RESOURCE).read_text(encoding="utf-8"))
        metadata = tomllib.loads((root / METADATA_PATH).read_text(encoding="utf-8"))
        application = identity["application"]
        python = identity["python"]
        bedrock = metadata["bedrock"]
        project_data = tomllib.loads((root / "pyproject.toml").read_text(encoding="utf-8"))
        project = project_data["project"]
        scripts = project["scripts"]
    except (OSError, tomllib.TOMLDecodeError, KeyError, TypeError) as exc:
        raise ValueError(f"Initialized project metadata is incomplete or invalid: {exc}") from exc

    if not isinstance(project.get("version"), str) or not project["version"].strip():
        raise ValueError("pyproject.toml must define an application version")
    if project.get("name") != python.get("distribution"):
        raise ValueError("Identity distribution does not match pyproject.toml project.name")
    if scripts.get(python.get("executable")) != (f"{python.get('package')}.desktop.launcher:main"):
        raise ValueError(
            "Identity package/executable does not match the pyproject console entry point"
        )
    if not package_dir.is_dir():
        raise ValueError("Identity package does not match the src package directory")
    if not (package_dir / FRONTEND_RESOURCE / "index.html").is_file():
        raise ValueError("Packaged frontend entry point is missing")
    if not (package_dir / FRONTEND_RESOURCE / "assets").is_dir():
        raise ValueError("Packaged frontend assets directory is missing")
    if not all(application.get(key) for key in ("name", "id", "description")):
        raise ValueError("Application identity fields must be populated")
    if not isinstance(python.get("package"), str) or not PACKAGE_PATTERN.fullmatch(
        python["package"]
    ):
        raise ValueError("Identity package must be a valid Python identifier")
    if not isinstance(python.get("distribution"), str) or not DIST_NAME_PATTERN.fullmatch(
        python["distribution"]
    ):
        raise ValueError("Identity distribution contains unsupported characters")
    if not isinstance(python.get("executable"), str) or not DIST_NAME_PATTERN.fullmatch(
        python["executable"]
    ):
        raise ValueError("Identity executable contains unsupported characters")
    if not isinstance(application.get("id"), str) or not APP_ID_PATTERN.fullmatch(
        application["id"]
    ):
        raise ValueError("Application ID must be a lowercase hyphen-separated identifier")
    if bedrock.get("metadata_schema_version") != 1:
        raise ValueError("Unsupported Bedrock metadata schema version")
    version = bedrock.get("version")
    if not isinstance(version, str) or not VERSION_PATTERN.fullmatch(version):
        raise ValueError("Bedrock template version must be a semantic version")
    if (root / "bedrock-init.toml").exists():
        raise ValueError("One-time bedrock-init.toml must be removed after initialization")


def _replace_file(path: Path, content: str) -> None:
    """Replace one file atomically using a temporary sibling file."""
    temporary = path.with_name(f".{path.name}.bedrock-init-tmp")
    try:
        temporary.write_text(content, encoding="utf-8")
        temporary.replace(path)
    finally:
        temporary.unlink(missing_ok=True)


def initialize(root: Path, config: InitConfig, *, dry_run: bool = False) -> list[str]:
    """Apply identity changes transactionally and refuse to run twice."""
    marker = root / MARKER_PATH.name
    config_path = root / CONFIG_PATH.name
    if marker.exists():
        raise ValueError(
            f"This project was already initialized (marker exists: {marker.name}). "
            "Do not rerun the initializer."
        )
    if not config_path.is_file():
        raise ValueError(f"One-time initialization input is missing: {config_path.name}")

    changes = build_changes(root, config)
    template_identity = _load_template_python_identity(root)
    old_package_dir = root / "src" / template_identity["package"]
    new_package_dir = root / "src" / config.package

    if config.package != template_identity["package"] and new_package_dir.exists():
        raise ValueError(f"Target package directory already exists: {new_package_dir}")

    identity_path = old_package_dir / IDENTITY_RESOURCE
    changes[identity_path] = _identity_content(config)

    actions = [f"Update {path.relative_to(root)}" for path in changes]
    if config.package != template_identity["package"]:
        actions.append(f"Rename src/{template_identity['package']} to src/{config.package}")
    actions.extend(
        [
            "Remove bedrock-init.toml after successful initialization",
            "Validate identity, package layout, distribution, and Bedrock metadata",
            f"Create {marker.name}",
        ]
    )

    if dry_run:
        return actions

    originals = {path: path.read_bytes() for path in changes if path.exists()}
    originals[config_path] = config_path.read_bytes()
    created_paths = {path for path in changes if not path.exists()}
    renamed = False
    try:
        for path, content in changes.items():
            path.parent.mkdir(parents=True, exist_ok=True)
            _replace_file(path, content)
        if config.package != template_identity["package"]:
            old_package_dir.rename(new_package_dir)
            renamed = True
        config_path.unlink()
        validate_initialized_project(root)
        _replace_file(marker, "initialized\n")
    except Exception:
        # Restore the package directory before recreating any files beneath its
        # original path. Otherwise, restoring those files creates the destination
        # directory and makes the reverse rename fail on POSIX systems.
        if renamed:
            new_package_dir.rename(old_package_dir)
        for path, content in originals.items():
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(content)
        for path in created_paths:
            path.unlink(missing_ok=True)
        marker.unlink(missing_ok=True)
        raise

    return actions


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Initialize an application created from Bedrock.")
    parser.add_argument("--config", type=Path, default=CONFIG_PATH, help="initialization TOML file")
    parser.add_argument("--root", type=Path, default=ROOT, help="project root directory")
    parser.add_argument("--dry-run", action="store_true", help="show changes without applying them")
    args = parser.parse_args(argv)

    try:
        config = load_config(args.config)
        actions = initialize(args.root.resolve(), config, dry_run=args.dry_run)
    except (OSError, ValueError) as exc:
        print(f"Initialization failed: {exc}", file=sys.stderr)
        return 1

    print("Planned changes:" if args.dry_run else "Applied changes:")
    for action in actions:
        print(f"  - {action}")
    if not actions:
        print("  (no changes)")
    if args.dry_run:
        print("\nDry run only; no files were modified.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
