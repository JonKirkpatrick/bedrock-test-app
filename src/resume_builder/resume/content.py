"""Resolve, load, and validate resume content and writable output paths."""

from __future__ import annotations

import hashlib
import os
import shutil
import tomllib
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml

from resume_builder.paths import AppPaths

CONFIG_FILENAME = "content.toml"
BUCKET_FILENAME = "resume-bucket.yaml"
PROFILE_FILENAME = "profile.yaml"


@dataclass(frozen=True, slots=True)
class ResumePaths:
    """Filesystem paths used by one running application lifespan."""

    content: Path
    build: Path
    saved: Path

    @property
    def bucket(self) -> Path:
        return self.content / BUCKET_FILENAME

    @property
    def profile(self) -> Path:
        return self.content / PROFILE_FILENAME


def resolve_content_dir(app_paths: AppPaths, default: Path) -> Path:
    """Resolve custom content from environment/config, or use packaged data."""
    environment_value = os.getenv("RESUME_CONTENT_DIR")
    if environment_value is not None:
        return _resolve_path(environment_value, Path.cwd())

    config_path = app_paths.config / CONFIG_FILENAME
    if not config_path.exists():
        return default

    try:
        raw = tomllib.loads(config_path.read_text(encoding="utf-8"))
    except (OSError, tomllib.TOMLDecodeError) as exc:
        raise ValueError(f"Unable to read content configuration: {config_path}") from exc

    resume = raw.get("resume")
    if not isinstance(resume, dict):
        raise TypeError(f"Missing [resume] configuration in {config_path}")
    configured = resume.get("content_dir", resume.get("CONTENT_DIR"))
    if not isinstance(configured, str) or not configured.strip():
        raise ValueError(f"[resume] content_dir cannot be empty in {config_path}")
    return _resolve_path(configured, config_path.parent)


def _resolve_path(value: str, relative_to: Path) -> Path:
    candidate = Path(value.strip()).expanduser()
    if not candidate.is_absolute():
        candidate = relative_to / candidate
    return candidate.resolve()


def validate_content_dir(content_dir: Path) -> None:
    """Require a content directory to contain a bucket and profile pair."""
    missing = [
        filename
        for filename in (BUCKET_FILENAME, PROFILE_FILENAME)
        if not (content_dir / filename).is_file()
    ]
    if missing:
        raise FileNotFoundError(
            f"CONTENT_DIR '{content_dir}' is missing required file(s): {', '.join(missing)}"
        )


def load_yaml(path: Path) -> dict[str, Any]:
    """Load and require a YAML mapping from disk."""
    try:
        with path.open("r", encoding="utf-8") as stream:
            parsed = yaml.safe_load(stream) or {}
    except FileNotFoundError as exc:
        raise FileNotFoundError(f"Missing required file: {path}") from exc
    except yaml.YAMLError as exc:
        raise ValueError(f"Invalid YAML in {path}: {exc}") from exc
    if not isinstance(parsed, dict):
        raise TypeError(f"Expected a YAML mapping in {path}")
    return parsed


def validate_resume_bucket(bucket: dict[str, Any]) -> None:
    """Validate IDs and relationships used by matching and rendering."""
    summaries = _mapping_list(bucket, "summaries")
    sections = _mapping_list(bucket, "sections")
    entries = _mapping_list(bucket, "entries")
    presets = bucket.get("presets", {})
    if not isinstance(presets, dict):
        raise TypeError("Bucket 'presets' must be a mapping")

    summary_ids = _require_ids(summaries, "summary")
    section_ids = _require_ids(sections, "section")
    entry_ids = _require_ids(entries, "entry")
    all_ids = summary_ids | section_ids | entry_ids
    bullet_ids: set[str] = set()

    for entry in entries:
        entry_id = str(entry["id"])
        section_id = entry.get("section_id")
        if not isinstance(section_id, str) or section_id not in section_ids:
            raise ValueError(
                f"Entry '{entry_id}' references unknown section_id '{section_id}'"
            )
        tech = entry.get("tech", {})
        if not isinstance(tech, dict):
            raise TypeError(f"Entry '{entry_id}' tech must be a mapping")
        bullets = _mapping_list(entry, "bullets", owner_name=f"entry '{entry_id}'")
        for bullet in bullets:
            bullet_id = _require_id(bullet, "bullet")
            if bullet_id in all_ids or bullet_id in bullet_ids:
                raise ValueError(f"Duplicate resume content id: {bullet_id}")
            bullet_ids.add(bullet_id)
            tech_keys = bullet.get("tech", [])
            if not isinstance(tech_keys, list) or not all(
                isinstance(key, str) for key in tech_keys
            ):
                raise ValueError(f"Bullet '{bullet_id}' tech must be a list of keys")

    for preset_name, preset in presets.items():
        if not isinstance(preset, dict):
            raise TypeError(f"Preset '{preset_name}' must be a mapping")
        _validate_selection_ids(
            preset, "summary_id", summary_ids, f"preset '{preset_name}'"
        )
        for field_name, allowed in (
            ("section_ids", section_ids),
            ("entry_ids", entry_ids),
            ("bullet_ids", bullet_ids),
        ):
            values = preset.get(field_name, [])
            if not isinstance(values, list) or not all(isinstance(item, str) for item in values):
                raise ValueError(
                    f"Preset '{preset_name}' field '{field_name}' must be a string list"
                )
            unknown = [value for value in values if value not in allowed]
            if unknown:
                raise ValueError(
                    f"Preset '{preset_name}' field '{field_name}' has unknown ids: "
                    f"{', '.join(unknown)}"
                )


def _mapping_list(
    owner: dict[str, Any], key: str, *, owner_name: str | None = None
) -> list[dict[str, Any]]:
    values = owner.get(key, [])
    label = f"{owner_name} " if owner_name else "Bucket "
    if not isinstance(values, list) or not all(isinstance(value, dict) for value in values):
        raise ValueError(f"{label}'{key}' must be a list of mappings")
    return values


def _require_ids(items: list[dict[str, Any]], kind: str) -> set[str]:
    found: set[str] = set()
    for item in items:
        item_id = _require_id(item, kind)
        if item_id in found:
            raise ValueError(f"Duplicate {kind} id: {item_id}")
        found.add(item_id)
    return found


def _require_id(item: dict[str, Any], kind: str) -> str:
    item_id = item.get("id")
    if not isinstance(item_id, str) or not item_id.strip():
        raise ValueError(f"Every {kind} requires a non-empty string id")
    return item_id


def _validate_selection_ids(
    owner: dict[str, Any], key: str, allowed: set[str], label: str
) -> None:
    value = owner.get(key)
    if value is not None and value not in allowed:
        raise ValueError(f"{label} {key} references unknown id '{value}'")


def validate_profile(profile: dict[str, Any]) -> None:
    """Validate profile sections needed by the renderer."""
    for key in ("fonts", "contact"):
        value = profile.get(key, {})
        if not isinstance(value, dict):
            raise TypeError(f"Profile '{key}' must be a mapping")
    links = profile.get("contact", {}).get("links", [])
    if not isinstance(links, list) or not all(isinstance(link, dict) for link in links):
        raise ValueError("Profile contact.links must be a list of mappings")


def load_resume_content(paths: ResumePaths) -> tuple[dict[str, Any], dict[str, Any]]:
    """Load and validate the active bucket/profile pair."""
    validate_content_dir(paths.content)
    bucket = load_yaml(paths.bucket)
    profile = load_yaml(paths.profile)
    validate_resume_bucket(bucket)
    validate_profile(profile)
    return bucket, profile


def bucket_fingerprint(paths: ResumePaths) -> str:
    """Return a SHA-256 fingerprint for the active bucket."""
    if not paths.bucket.exists():
        return ""
    return "sha256:" + hashlib.sha256(paths.bucket.read_bytes()).hexdigest()


def clear_build_directory(build_dir: Path) -> None:
    """Clear generated cache content without removing the cache directory."""
    if not build_dir.exists():
        return
    if build_dir.is_symlink():
        raise RuntimeError(f"Refusing to clear symlinked build directory: {build_dir}")
    build_dir.mkdir(parents=True, exist_ok=True)
    for path in build_dir.iterdir():
        if path.is_symlink() or not path.is_dir():
            path.unlink()
        else:
            shutil.rmtree(path)


def resolve_company_save_dir(saved_dir: Path, company: str | None) -> Path:
    """Constrain company-organized artifacts beneath the saved root."""
    root = saved_dir.resolve()
    company_slug = sanitize_slug(company, "no_company")
    candidate = (root / company_slug).resolve()
    if not candidate.is_relative_to(root):
        return (root / "no_company").resolve()
    return candidate


def sanitize_slug(value: str | None, fallback: str) -> str:
    """Convert a value into a safe lowercase filename component."""
    cleaned = __import__("re").sub(
        r"[^a-zA-Z0-9_-]+", "_", (value or "").strip()
    ).strip("_").lower()
    return cleaned or fallback
