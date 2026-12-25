from zipfile import Path as ZipPath
from zipfile import ZipFile

from resume_builder import runtime_resources


def test_frontend_directory_materializes_non_filesystem_resources(tmp_path, monkeypatch):
    archive_path = tmp_path / "application.zip"
    with ZipFile(archive_path, "w") as archive:
        archive.writestr("resources/frontend/index.html", "index")
        archive.writestr("resources/frontend/assets/app.js", "app")

    with ZipFile(archive_path) as archive:
        archive_root = ZipPath(archive)
        monkeypatch.setattr(
            runtime_resources,
            "resource",
            lambda *parts: archive_root.joinpath(*("resources", *parts)),
        )

        with runtime_resources.frontend_directory() as frontend:
            assert (frontend / "index.html").read_text(encoding="utf-8") == "index"
            assert (frontend / "assets" / "app.js").read_text(encoding="utf-8") == "app"
