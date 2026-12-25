import json
import tomllib
from pathlib import Path

import pytest

from scripts.initialize import (
    InitConfig,
    build_changes,
    initialize,
    load_config,
    validate_initialized_project,
)

TEMPLATE_PACKAGE = "bed" + "rock"
TEMPLATE_APP_NAME = "Bedrock" + " Example"
TEMPLATE_APP_ID = "bedrock" + "-example"
TEMPLATE_ENV_PREFIX = "BEDROCK" + "_"
TEMPLATE_DISTRIBUTION = "bedrock" + "-desktop-app"
TEMPLATE_DESCRIPTION = "A desktop application built from the " + "Bedrock template"
TEMPLATE_EYEBROW = "BEDROCK" + " STARTER"


def config(**overrides):
    values = {
        "app_name": 'Forma: A "Better" Tool',
        "app_id": "forma-tool",
        "description": 'A tool for "structured" work',
        "package": "forma",
        "distribution": "forma-distribution",
        "executable": "forma-tool",
    }
    values.update(overrides)
    return InitConfig(**values)


def make_project(root: Path):
    package_dir = root / "src" / TEMPLATE_PACKAGE
    package_dir.mkdir(parents=True)
    resource_dir = package_dir / "resources"
    frontend_dir = resource_dir / "frontend"
    (frontend_dir / "assets").mkdir(parents=True)
    (root / "tests").mkdir()
    (root / ".bedrock").mkdir()
    (root / "pyproject.toml").write_text(
        "[project]\n"
        f"name = {json.dumps(TEMPLATE_DISTRIBUTION)}\n"
        f"description = {json.dumps(TEMPLATE_DESCRIPTION)}\n"
        'version = "0.1.0"\n'
        "[project.scripts]\n"
        f"{TEMPLATE_PACKAGE} = {json.dumps(TEMPLATE_PACKAGE + '.desktop.launcher:main')}\n",
        encoding="utf-8",
    )
    (package_dir / "config.py").write_text(
        f"APP = {json.dumps(TEMPLATE_APP_NAME)}\n"
        f"IDENTIFIER = {json.dumps(TEMPLATE_APP_ID)}\n"
        f"ENV = {json.dumps(TEMPLATE_ENV_PREFIX + 'DEBUG')}\n"
        f"from {TEMPLATE_PACKAGE}.identity import ApplicationIdentity\n",
        encoding="utf-8",
    )
    (root / "tests" / "test_example.py").write_text(
        f"from {TEMPLATE_PACKAGE}.config import Settings\n",
        encoding="utf-8",
    )
    (frontend_dir / "index.html").write_text(
        "<!doctype html>\n"
        '<html lang="en">\n'
        "  <head>\n"
        '    <meta charset="utf-8" />\n'
        f"    <title>{TEMPLATE_APP_NAME}</title>\n"
        "  </head>\n"
        "  <body>\n"
        f'    <p class="eyebrow">{TEMPLATE_EYEBROW}</p>\n'
        "  </body>\n"
        "</html>\n",
        encoding="utf-8",
    )
    (frontend_dir / "assets" / "app.js").write_text(
        "export const starter = true;\n",
        encoding="utf-8",
    )
    (root / "bedrock-init.toml").write_text(
        '[application]\nname = "Example"\nid = "example"\n'
        'description = "Example"\n[python]\npackage = "example"\n'
        'distribution = "example-dist"\nexecutable = "example"\n',
        encoding="utf-8",
    )
    (root / ".bedrock" / "metadata.toml").write_text(
        '[bedrock]\nmetadata_schema_version = 1\nversion = "0.1.0"\n',
        encoding="utf-8",
    )
    (resource_dir / "identity.toml").write_text(
        '[application]\nname = "Bedrock Example"\nid = "bedrock-example"\n'
        'description = "A desktop application built from the Bedrock template"\n'
        '[python]\npackage = "bedrock"\ndistribution = "bedrock-desktop-app"\n'
        'executable = "bedrock"\n',
        encoding="utf-8",
    )


def test_load_config_validates_identifiers_and_distribution(tmp_path):
    path = tmp_path / "bedrock-init.toml"
    path.write_text(
        '[application]\nname = "My App"\nid = "my-app"\n'
        'description = "A test"\n[python]\npackage = "my_app"\n'
        'distribution = "my-distribution"\nexecutable = "my-app"\n',
        encoding="utf-8",
    )

    loaded = load_config(path)

    assert loaded.package == "my_app"
    assert loaded.distribution == "my-distribution"
    assert loaded.executable == "my-app"


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("package", "not-valid"),
        ("package", "1package"),
        ("distribution", "bad name"),
        ("executable", "bad name"),
        ("app_id", "Bad_ID"),
    ],
)
def test_load_config_rejects_invalid_identifiers(tmp_path, field, value):
    path = tmp_path / "bedrock-init.toml"
    data = {
        "app_name": "Example",
        "app_id": "example",
        "description": "Example",
        "package": "example",
        "distribution": "example-dist",
        "executable": "example",
    }
    data[field] = value
    path.write_text(
        f'[application]\nname = "{data["app_name"]}"\nid = "{data["app_id"]}"\n'
        f'description = "{data["description"]}"\n[python]\npackage = "{data["package"]}"\n'
        f'distribution = "{data["distribution"]}"\nexecutable = "{data["executable"]}"\n',
        encoding="utf-8",
    )

    with pytest.raises(ValueError):
        load_config(path)


def test_build_changes_only_rewrites_structural_python_and_packaging_identity(tmp_path):
    make_project(tmp_path)

    changes = build_changes(tmp_path, config())

    pyproject = changes[tmp_path / "pyproject.toml"]
    assert 'name = "forma-distribution"' in pyproject
    assert 'description = "A tool for \\"structured\\" work"' in pyproject
    assert 'forma-tool = "forma.desktop.launcher:main"' in pyproject
    module = changes[tmp_path / "src" / TEMPLATE_PACKAGE / "config.py"]
    assert "from forma.identity import ApplicationIdentity" in module
    assert f"APP = {json.dumps(TEMPLATE_APP_NAME)}" in module
    assert f"IDENTIFIER = {json.dumps(TEMPLATE_APP_ID)}" in module
    assert f"ENV = {json.dumps(TEMPLATE_ENV_PREFIX + 'DEBUG')}" in module
    assert (
        tmp_path / "src" / TEMPLATE_PACKAGE / "resources" / "frontend" / "index.html" not in changes
    )


def test_build_changes_rejects_identity_package_directory_mismatch(tmp_path):
    make_project(tmp_path)
    identity_path = tmp_path / "src" / TEMPLATE_PACKAGE / "resources" / "identity.toml"
    identity = identity_path.read_text(encoding="utf-8")
    identity_path.write_text(
        identity.replace('package = "bedrock"', 'package = "some_other_package"'),
        encoding="utf-8",
    )
    (tmp_path / "src" / "some_other_package").mkdir()

    with pytest.raises(ValueError, match="does not match the directory"):
        build_changes(tmp_path, config())


def test_initialize_preserves_unrelated_console_scripts(tmp_path):
    make_project(tmp_path)
    pyproject_path = tmp_path / "pyproject.toml"
    pyproject = pyproject_path.read_text(encoding="utf-8")
    pyproject_path.write_text(
        pyproject.replace(
            "[project.scripts]\n",
            '[project.scripts]\nforma-admin = "forma.admin:main"\n',
            1,
        ),
        encoding="utf-8",
    )

    initialize(tmp_path, config())

    initialized_pyproject = (tmp_path / "pyproject.toml").read_text(encoding="utf-8")
    scripts = tomllib.loads(initialized_pyproject)["project"]["scripts"]
    assert scripts == {
        "forma-tool": "forma.desktop.launcher:main",
        "forma-admin": "forma.admin:main",
    }
    assert 'forma-admin = "forma.admin:main"' in initialized_pyproject


@pytest.mark.parametrize("missing", [False, True])
def test_initialize_rejects_missing_or_modified_bedrock_launcher_entry(tmp_path, missing):
    make_project(tmp_path)
    pyproject_path = tmp_path / "pyproject.toml"
    pyproject = pyproject_path.read_text(encoding="utf-8")
    if missing:
        pyproject = pyproject.replace(
            f'{TEMPLATE_PACKAGE} = "{TEMPLATE_PACKAGE}.desktop.launcher:main"\n',
            "",
        )
    else:
        pyproject = pyproject.replace(
            f"{TEMPLATE_PACKAGE}.desktop.launcher:main",
            f"{TEMPLATE_PACKAGE}.desktop.other:main",
        )
    pyproject_path.write_text(pyproject, encoding="utf-8")

    with pytest.raises(ValueError, match="Bedrock console entry point"):
        initialize(tmp_path, config())


def test_dry_run_does_not_modify_project(tmp_path):
    make_project(tmp_path)
    before = (tmp_path / "src" / TEMPLATE_PACKAGE / "config.py").read_text()
    config_before = (tmp_path / "bedrock-init.toml").read_text()

    actions = initialize(tmp_path, config(), dry_run=True)

    assert any("Rename src/bedrock to src/forma" in action for action in actions)
    assert any("Remove bedrock-init.toml" in action for action in actions)
    assert (tmp_path / "src" / TEMPLATE_PACKAGE / "config.py").read_text() == before
    assert (tmp_path / "bedrock-init.toml").read_text() == config_before
    assert not (tmp_path / ".bedrock-initialized").exists()


def test_initialize_renames_package_writes_identity_and_removes_input(tmp_path):
    make_project(tmp_path)
    settings = config()

    actions = initialize(tmp_path, settings)

    initialized_package = tmp_path / "src" / settings.package
    assert (initialized_package / "config.py").is_file()
    assert not (tmp_path / "src" / TEMPLATE_PACKAGE).exists()
    assert not (tmp_path / "bedrock-init.toml").exists()
    pyproject = tomllib.loads((tmp_path / "pyproject.toml").read_text())
    assert pyproject["project"]["name"] == settings.distribution
    assert pyproject["project"]["version"] == "0.1.0"
    assert pyproject["project"]["scripts"] == {
        settings.executable: f"{settings.package}.desktop.launcher:main"
    }
    assert (
        f"from {settings.package}.config import Settings"
        in (tmp_path / "tests" / "test_example.py").read_text()
    )
    assert (
        f"from {settings.package}.identity import ApplicationIdentity"
        in (initialized_package / "config.py").read_text()
    )

    identity = tomllib.loads((initialized_package / "resources" / "identity.toml").read_text())
    assert identity["application"]["name"] == settings.app_name
    assert identity["application"]["id"] == settings.app_id
    assert identity["python"] == {
        "package": settings.package,
        "distribution": settings.distribution,
        "executable": settings.executable,
    }
    metadata = tomllib.loads((tmp_path / ".bedrock" / "metadata.toml").read_text())
    assert metadata["bedrock"] == {"metadata_schema_version": 1, "version": "0.1.0"}
    assert (tmp_path / ".bedrock-initialized").read_text() == "initialized\n"
    assert any("identity.toml" in action for action in actions)
    assert any("Remove bedrock-init.toml" in action for action in actions)
    validate_initialized_project(tmp_path)


def test_initialize_refuses_to_run_twice(tmp_path):
    make_project(tmp_path)
    initialize(tmp_path, config())

    with pytest.raises(ValueError, match="already initialized"):
        initialize(tmp_path, config())


def test_initialize_refuses_to_overwrite_existing_package(tmp_path):
    make_project(tmp_path)
    (tmp_path / "src" / config().package).mkdir()

    with pytest.raises(ValueError, match="already exists"):
        initialize(tmp_path, config())


def test_initialization_rolls_back_if_post_write_validation_fails(tmp_path, monkeypatch):
    make_project(tmp_path)
    original_pyproject = (tmp_path / "pyproject.toml").read_bytes()
    original_source = (tmp_path / "src" / TEMPLATE_PACKAGE / "config.py").read_bytes()
    original_test = (tmp_path / "tests" / "test_example.py").read_bytes()
    original_identity = (
        tmp_path / "src" / TEMPLATE_PACKAGE / "resources" / "identity.toml"
    ).read_bytes()
    original_frontend = (
        tmp_path / "src" / TEMPLATE_PACKAGE / "resources" / "frontend" / "index.html"
    ).read_bytes()
    original_metadata = (tmp_path / ".bedrock" / "metadata.toml").read_bytes()
    original_config = (tmp_path / "bedrock-init.toml").read_bytes()

    def fail_validation(root):
        raise ValueError("simulated validation failure")

    monkeypatch.setattr("scripts.initialize.validate_initialized_project", fail_validation)

    with pytest.raises(ValueError, match="simulated validation failure"):
        initialize(tmp_path, config())

    # The failed initialization must leave the original project byte-for-byte
    # intact, including its original package directory and runtime resources.
    assert (tmp_path / "pyproject.toml").read_bytes() == original_pyproject
    assert (tmp_path / "src" / TEMPLATE_PACKAGE / "config.py").read_bytes() == original_source
    assert (tmp_path / "tests" / "test_example.py").read_bytes() == original_test
    assert (
        tmp_path / "src" / TEMPLATE_PACKAGE / "resources" / "identity.toml"
    ).read_bytes() == original_identity
    assert (
        tmp_path / "src" / TEMPLATE_PACKAGE / "resources" / "frontend" / "index.html"
    ).read_bytes() == original_frontend
    assert (tmp_path / ".bedrock" / "metadata.toml").read_bytes() == original_metadata
    assert (tmp_path / "bedrock-init.toml").read_bytes() == original_config
    assert (tmp_path / "src" / TEMPLATE_PACKAGE).is_dir()
    assert not (tmp_path / "src" / config().package).exists()
    assert not (tmp_path / ".bedrock-initialized").exists()
    assert not list(tmp_path.rglob("*.bedrock-init-tmp"))


def test_initialization_preserves_packaged_frontend_resources(tmp_path):
    make_project(tmp_path)

    initialize(tmp_path, config())

    frontend = tmp_path / "src" / config().package / "resources" / "frontend"
    assert (frontend / "index.html").is_file()
    assert (frontend / "assets" / "app.js").is_file()


@pytest.mark.parametrize(
    ("mutate", "message"),
    [
        (
            lambda root: (root / "pyproject.toml").write_text(
                '[project]\nname = "wrong-dist"\nversion = "0.1.0"\n'
                '[project.scripts]\nforma-tool = "forma.desktop.launcher:main"\n'
            ),
            "distribution",
        ),
        (
            lambda root: (root / ".bedrock" / "metadata.toml").write_text(
                '[bedrock]\nmetadata_schema_version = 99\nversion = "0.1.0"\n'
            ),
            "schema version",
        ),
        (
            lambda root: (
                root / "src" / "forma" / "resources" / "frontend" / "index.html"
            ).unlink(),
            "frontend entry point",
        ),
    ],
)
def test_validation_rejects_inconsistent_or_unsupported_metadata(tmp_path, mutate, message):
    make_project(tmp_path)
    initialize(tmp_path, config())
    mutate(tmp_path)

    with pytest.raises(ValueError, match=message):
        validate_initialized_project(tmp_path)
