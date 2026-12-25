import json
import os
import shutil
import subprocess
import sys
from pathlib import Path
from textwrap import dedent
from zipfile import ZipFile

from fastapi.testclient import TestClient

from resume_builder.backend.app import create_app
from resume_builder.config import Settings
from resume_builder.identity import ApplicationIdentity, load_identity


def test_health_endpoint_reports_application_identity():
    identity = ApplicationIdentity(
        name="Test App",
        app_id="test-app",
        description="Test",
        package="test_app",
        distribution="test-distribution",
        executable="test-app",
    )
    app = create_app(Settings(identity=identity))

    with TestClient(app) as client:
        response = client.get("/api/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok", "application": "test-app"}


def test_identity_endpoint_reports_authoritative_identity():
    identity = load_identity()

    with TestClient(create_app()) as client:
        response = client.get("/api/identity")

    assert response.status_code == 200
    assert response.json() == {
        "name": identity.name,
        "id": identity.app_id,
        "description": identity.description,
    }


def test_root_serves_frontend_entry_point():
    with TestClient(create_app()) as client:
        response = client.get("/")

    assert response.status_code == 200
    assert "<title>Resume Builder</title>" in response.text
    assert 'id="preview"' in response.text


def test_frontend_assets_are_served():
    with TestClient(create_app()) as client:
        response = client.get("/assets/app.js")

    assert response.status_code == 200
    assert "function bindEvents()" in response.text


def test_application_resources_work_without_repository_layout(tmp_path, monkeypatch):
    repository = Path(__file__).resolve().parents[1]
    package_root = tmp_path / "isolated" / "resume_builder"
    shutil.copytree(repository / "src" / "resume_builder", package_root)
    environment = os.environ.copy()
    environment["PYTHONPATH"] = str(package_root.parent)
    monkeypatch.chdir(tmp_path)

    result = subprocess.run(
        [
            sys.executable,
            "-c",
            dedent(
                """\
                import json
                from fastapi.testclient import TestClient
                from resume_builder.backend.app import create_app
                from resume_builder.identity import load_identity

                identity = load_identity()
                with TestClient(create_app()) as client:
                    health = client.get('/api/health')
                    frontend = client.get('/')
                print(json.dumps({
                    'identity': identity.app_id,
                    'health': health.json(),
                    'frontend': frontend.text,
                }))
                """
            ),
        ],
        cwd=tmp_path,
        env=environment,
        capture_output=True,
        check=False,
        text=True,
    )

    assert result.returncode == 0, result.stderr
    output = json.loads(result.stdout)
    assert output["identity"] == "resume-builder"
    assert output["health"] == {"status": "ok", "application": "resume-builder"}
    assert "<title>Resume Builder</title>" in output["frontend"]


def test_zip_backed_app_owns_frontend_resources_for_lifespan(tmp_path):
    repository = Path(__file__).resolve().parents[1]
    package_root = repository / "src" / "resume_builder"
    archive_path = tmp_path / "application.zip"
    temporary_root = tmp_path / "temporary"
    temporary_root.mkdir()

    with ZipFile(archive_path, "w") as archive:
        for path in package_root.rglob("*"):
            if path.is_file() and "__pycache__" not in path.parts:
                archive.write(path, Path("resume_builder") / path.relative_to(package_root))

    environment = os.environ.copy()
    environment["PYTHONPATH"] = os.pathsep.join(
        [str(archive_path), environment.get("PYTHONPATH", "")]
    )
    environment["TMPDIR"] = str(temporary_root)
    result = subprocess.run(
        [
            sys.executable,
            "-c",
            dedent(
                """\
                import json
                from pathlib import Path
                from fastapi.testclient import TestClient
                from resume_builder.backend.app import app, create_app

                temporary_root = Path(__import__('os').environ['TMPDIR'])
                module_import_path = __import__('resume_builder.backend.app', fromlist=['app']).__file__
                unused_app = create_app()
                after_construction = [path.name for path in temporary_root.iterdir()]

                with TestClient(app) as client:
                    materialized = [path for path in temporary_root.iterdir()]
                    if len(materialized) != 1:
                        raise AssertionError(f'unexpected materialized resources: {materialized}')
                    materialized_path = materialized[0]
                    index = client.get('/')
                    asset = client.get('/assets/app.js')
                    available_while_serving = materialized_path.is_dir()

                print(json.dumps({
                    'module_import_path': module_import_path,
                    'after_construction': after_construction,
                    'index': index.text,
                    'asset': asset.text,
                    'available_while_serving': available_while_serving,
                    'after_shutdown': [path.name for path in temporary_root.iterdir()],
                    'unused_app_type': type(unused_app).__name__,
                }))
                """
            ),
        ],
        cwd=tmp_path,
        env=environment,
        capture_output=True,
        check=False,
        text=True,
    )

    assert result.returncode == 0, result.stderr
    output = json.loads(result.stdout)
    assert ".zip/" in output["module_import_path"]
    assert output["after_construction"] == []
    assert "<title>Resume Builder</title>" in output["index"]
    assert "function bindEvents()" in output["asset"]
    assert output["available_while_serving"] is True
    assert output["after_shutdown"] == []
    assert output["unused_app_type"] == "FastAPI"
