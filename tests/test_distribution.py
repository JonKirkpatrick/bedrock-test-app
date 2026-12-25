import os
import shutil
import subprocess
import sys
from pathlib import Path
from tarfile import open as open_tar
from zipfile import ZipFile

from scripts.initialize import InitConfig, initialize

REPOSITORY = Path(__file__).resolve().parents[1]
PACKAGE_NAME = "bedrock"
REQUIRED_RUNTIME_PATHS = {
    "bedrock/backend/app.py",
    "bedrock/config.py",
    "bedrock/desktop/launcher.py",
    "bedrock/identity.py",
    "bedrock/paths.py",
    "bedrock/runtime_resources.py",
    "bedrock/resources/identity.toml",
    "bedrock/resources/frontend/index.html",
    "bedrock/resources/frontend/assets/api.js",
    "bedrock/resources/frontend/assets/app.js",
    "bedrock/resources/frontend/assets/styles.css",
}
SDIST_PROJECT_FILES = {
    "LICENSE",
    "README.md",
    "pyproject.toml",
}
SDIST_EXCLUDED_PREFIXES = (
    ".bedrock/",
    ".devcontainer/",
    ".git/",
    ".github/",
    ".pytest_cache/",
    ".venv/",
    "build/",
    "dist/",
    "docs/",
    "scripts/",
)


def _source_runtime_files() -> set[str]:
    package_root = REPOSITORY / "src" / PACKAGE_NAME
    return {
        path.relative_to(REPOSITORY / "src").as_posix()
        for path in package_root.rglob("*")
        if path.is_file()
        and "__pycache__" not in path.parts
        and path.suffix not in {".pyc", ".pyo"}
    }


def _archive_paths(archive) -> set[str]:
    return {
        member.name.partition("/")[2]
        for member in archive.getmembers()
        if "/" in member.name and not member.isdir()
    }


def _build_distributions(project: Path, output: Path) -> tuple[Path, Path]:
    output.mkdir()
    environment = os.environ.copy()
    environment.pop("PYTHONPATH", None)

    result = subprocess.run(
        [sys.executable, "-m", "build", "--outdir", str(output)],
        cwd=project,
        env=environment,
        capture_output=True,
        check=False,
        text=True,
    )

    assert result.returncode == 0, result.stdout + result.stderr
    wheels = list(output.glob("*.whl"))
    source_distributions = list(output.glob("*.tar.gz"))
    assert len(wheels) == 1
    assert len(source_distributions) == 1
    return wheels[0], source_distributions[0]


def test_distributions_contain_complete_runtime_package(tmp_path):
    output = tmp_path / "dist"
    wheel_path, source_distribution_path = _build_distributions(REPOSITORY, output)

    with ZipFile(wheel_path) as wheel:
        wheel_paths = set(wheel.namelist())
        assert REQUIRED_RUNTIME_PATHS <= wheel_paths
        expected_runtime_files = _source_runtime_files()
        expected_modules = {path for path in expected_runtime_files if path.endswith(".py")}
        wheel_modules = {
            path
            for path in wheel_paths
            if path.startswith(f"{PACKAGE_NAME}/") and path.endswith(".py")
        }
        assert wheel_modules == expected_modules
        wheel_runtime_files = {path for path in wheel_paths if path.startswith(f"{PACKAGE_NAME}/")}
        assert wheel_runtime_files == expected_runtime_files
        assert "bedrock/__init__.py" in wheel_paths
        assert not any(
            path.startswith(("bedrock/tests/", "tests/", "docs/")) for path in wheel_paths
        )
        assert not any("/.bedrock/" in path or path.endswith("/.bedrock") for path in wheel_paths)
        entry_point_files = [
            path for path in wheel_paths if path.endswith(".dist-info/entry_points.txt")
        ]
        assert len(entry_point_files) == 1
        entry_points = wheel.read(entry_point_files[0]).decode("utf-8")
        assert "bedrock = bedrock.desktop.launcher:main" in entry_points

    with open_tar(source_distribution_path, "r:gz") as source_distribution:
        source_paths = _archive_paths(source_distribution)
        assert REQUIRED_RUNTIME_PATHS <= {
            path.removeprefix("src/") for path in source_paths if path.startswith("src/")
        }
        sdist_runtime_files = {
            path.removeprefix("src/")
            for path in source_paths
            if path.startswith(f"src/{PACKAGE_NAME}/")
        }
        expected_runtime_files = _source_runtime_files()
        assert sdist_runtime_files == expected_runtime_files
        sdist_runtime_modules = {path for path in sdist_runtime_files if path.endswith(".py")}
        assert sdist_runtime_modules == {
            path for path in expected_runtime_files if path.endswith(".py")
        }
        assert SDIST_PROJECT_FILES <= source_paths
        expected_tests = {
            path.relative_to(REPOSITORY).as_posix()
            for path in (REPOSITORY / "tests").rglob("*.py")
            if "__pycache__" not in path.parts
        }
        included_tests = {path for path in source_paths if path.startswith("tests/")}
        assert included_tests == expected_tests
        assert not any(path.startswith(SDIST_EXCLUDED_PREFIXES) for path in source_paths)
        assert not any(
            path.endswith((".pyc", ".pyo")) or "__pycache__/" in path for path in source_paths
        )


def test_initialized_distribution_discovers_renamed_package_and_nested_resources(tmp_path):
    project = tmp_path / "derived"
    shutil.copytree(
        REPOSITORY,
        project,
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
    config = InitConfig(
        app_name="Forma",
        app_id="forma",
        description="A derived application",
        package="forma",
        distribution="forma-distribution",
        executable="forma-app",
    )
    initialize(project, config)
    nested_asset = (
        project / "src" / "forma" / "resources" / "frontend" / "assets" / "images" / "mark.txt"
    )
    nested_asset.parent.mkdir()
    nested_asset.write_text("derived asset\n", encoding="utf-8")

    wheel_path, _ = _build_distributions(project, tmp_path / "derived-dist")

    with ZipFile(wheel_path) as wheel:
        wheel_paths = set(wheel.namelist())
        assert "forma/__init__.py" in wheel_paths
        assert "forma/resources/identity.toml" in wheel_paths
        assert "forma/resources/frontend/index.html" in wheel_paths
        assert "forma/resources/frontend/assets/images/mark.txt" in wheel_paths
        assert not any(path.startswith("bedrock/") for path in wheel_paths)
        entry_point_path = next(
            path for path in wheel_paths if path.endswith(".dist-info/entry_points.txt")
        )
        assert "forma-app = forma.desktop.launcher:main" in wheel.read(entry_point_path).decode(
            "utf-8"
        )
