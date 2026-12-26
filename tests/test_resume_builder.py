import json
import subprocess
from pathlib import Path

import pytest
import yaml
from fastapi.testclient import TestClient
from pypdf import PdfWriter

from resume_builder.backend.app import create_app
from resume_builder.paths import AppPaths
from resume_builder.resume import rendering
from resume_builder.resume.content import (
    ResumePaths,
    bucket_fingerprint,
    load_yaml,
    resolve_company_save_dir,
    resolve_content_dir,
    validate_content_dir,
    validate_resume_bucket,
)
from resume_builder.resume.matching import posting_index, tag_hits
from resume_builder.resume.models import BuildRequest
from resume_builder.resume.rendering import (
    default_output_name,
    render_latex,
    tex_escape,
)


@pytest.fixture
def sample_bucket() -> dict:
    return {
        "presets": {
            "systems": {
                "label": "Systems",
                "summary_id": "sum-systems",
                "section_ids": ["sec-projects", "sec-experience"],
                "entry_ids": ["proj-tactile", "exp-diag"],
                "bullet_ids": ["tactile-b1", "diag-b1"],
            }
        },
        "summaries": [
            {
                "id": "sum-systems",
                "tags": ["c++", "embedded", "systems"],
                "text": "Systems engineer focused on C++ and embedded firmware.",
            },
            {
                "id": "sum-ai",
                "tags": ["python", "pytorch", "machine learning"],
                "text": "Applied ML engineer building Python and PyTorch pipelines.",
            },
        ],
        "sections": [
            {
                "id": "sec-projects",
                "title": "Selected Work",
                "kind": "entries",
                "tags": ["software", "systems"],
            },
            {
                "id": "sec-experience",
                "title": "Experience",
                "kind": "entries",
                "tags": ["engineering"],
            },
        ],
        "entries": [
            {
                "id": "proj-tactile",
                "section_id": "sec-projects",
                "title": "Tactile Sensor Rig",
                "subtitle": "Embedded & Firmware",
                "meta": "2025",
                "tags": ["c++", "fpga", "kubernetes", "js"],
                "tech": {
                    "cpp": "C++23",
                    "fpga": "FPGA",
                    "k8s": "Kubernetes",
                },
                "bullets": [
                    {
                        "id": "tactile-b1",
                        "tags": ["c++", "fpga"],
                        "tech": ["cpp", "fpga"],
                        "text": "Built low-latency C++23 acquisition pipeline & FPGA DMA driver.",
                    },
                    {
                        "id": "tactile-b2",
                        "tags": ["kubernetes"],
                        "tech": ["k8s", "cpp"],
                        "text": "Deployed telemetry collector to Kubernetes cluster.",
                    },
                ],
            },
            {
                "id": "exp-diag",
                "section_id": "sec-experience",
                "title": "Diagnostic Lead",
                "subtitle": "Industrial Systems",
                "meta": "2022-2024",
                "tags": ["python", "sqlite"],
                "tech": {
                    "python": "Python",
                    "sqlite": "SQLite",
                },
                "bullets": [
                    {
                        "id": "diag-b1",
                        "tags": ["python", "sqlite"],
                        "tech": ["python", "sqlite"],
                        "text": "Automated root cause log analysis in Python & SQLite (100% coverage).",
                    }
                ],
            },
        ],
    }


@pytest.fixture
def sample_profile() -> dict:
    return {
        "fonts": {"main": "Latin Modern Sans", "display": "Latin Modern Roman"},
        "contact": {
            "name": "Example Candidate",
            "wordmark_prefix": "EC",
            "wordmark_accent": ".",
            "tagline": "SOFTWARE / AI / SYSTEMS",
            "location": "Example City",
            "phone": "555-0100",
            "email": "candidate@example.com",
            "links": [{"label": "Portfolio", "url": "https://example.com"}],
        },
    }


@pytest.fixture
def isolated_env(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    sample_bucket: dict,
    sample_profile: dict,
):
    content_dir = tmp_path / "content"
    content_dir.mkdir()
    bucket_path = content_dir / "resume-bucket.yaml"
    profile_path = content_dir / "profile.yaml"
    bucket_path.write_text(yaml.safe_dump(sample_bucket, sort_keys=False), encoding="utf-8")
    profile_path.write_text(yaml.safe_dump(sample_profile, sort_keys=False), encoding="utf-8")

    for variable, directory in (
        ("XDG_CONFIG_HOME", "config"),
        ("XDG_DATA_HOME", "data"),
        ("XDG_CACHE_HOME", "cache"),
        ("XDG_STATE_HOME", "state"),
    ):
        monkeypatch.setenv(variable, str(tmp_path / directory))
    monkeypatch.setenv("RESUME_CONTENT_DIR", str(content_dir))
    return {
        "root": tmp_path,
        "content": content_dir,
        "bucket": bucket_path,
        "profile": profile_path,
    }


@pytest.fixture
def client(isolated_env):
    with TestClient(create_app()) as test_client:
        yield test_client


def test_tex_escape_handles_special_characters():
    raw = r"R&D 100% $cost #1 _var {a} ~b ^c \end"
    escaped = tex_escape(raw)

    for expected in (
        r"\&",
        r"\%",
        r"\$",
        r"\#",
        r"\_",
        r"\{",
        r"\}",
        r"\textasciitilde{}",
        r"\textasciicircum{}",
        r"\textbackslash{}",
    ):
        assert expected in escaped
    assert tex_escape(None) == ""


@pytest.mark.parametrize(
    ("name", "expected"),
    [
        ("Jane Doe", "jdoe_resume"),
        ("Cher", "cher_resume"),
        ("Ada Byron Lovelace", "alovelace_resume"),
    ],
)
def test_default_output_name_uses_profile_name(name: str, expected: str):
    assert default_output_name({"contact": {"name": name}}) == expected


def test_content_directory_resolution_uses_environment_and_user_config(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    paths = AppPaths(
        config=tmp_path / "config",
        data=tmp_path / "data",
        cache=tmp_path / "cache",
        logs=tmp_path / "logs",
    )
    default = tmp_path / "packaged"
    environment_dir = tmp_path / "environment"
    monkeypatch.setenv("RESUME_CONTENT_DIR", str(environment_dir))
    assert resolve_content_dir(paths, default) == environment_dir.resolve()

    monkeypatch.delenv("RESUME_CONTENT_DIR")
    paths.config.mkdir()
    (paths.config / "content.toml").write_text(
        '[resume]\ncontent_dir = "relative-content"\n', encoding="utf-8"
    )
    assert resolve_content_dir(paths, default) == (paths.config / "relative-content").resolve()


def test_validate_content_dir_requires_bucket_and_profile(tmp_path: Path):
    (tmp_path / "resume-bucket.yaml").touch()

    with pytest.raises(FileNotFoundError, match="profile.yaml"):
        validate_content_dir(tmp_path)


def test_bucket_validation_rejects_unknown_sections(sample_bucket: dict):
    sample_bucket["entries"][0]["section_id"] = "unknown"

    with pytest.raises(ValueError, match="unknown section_id"):
        validate_resume_bucket(sample_bucket)


def test_bucket_validation_rejects_duplicate_ids(sample_bucket: dict):
    sample_bucket["entries"][0]["bullets"][0]["id"] = "sum-systems"

    with pytest.raises(ValueError, match="Duplicate resume content id"):
        validate_resume_bucket(sample_bucket)


def test_render_latex_preserves_order_deduplicates_tech_and_escapes_text(
    sample_profile: dict, sample_bucket: dict
):
    request = BuildRequest(
        summary_id="sum-systems",
        section_ids=["sec-experience", "sec-projects"],
        entry_ids=["exp-diag", "proj-tactile"],
        bullet_ids=["tactile-b2", "tactile-b1", "diag-b1"],
        paper_tint=False,
    )
    tex = render_latex(sample_profile, sample_bucket, request)

    assert tex.lstrip().startswith(r"\documentclass[10pt,letterpaper]{article}")
    assert r"% \pagecolor{jkPaper}" in tex
    assert tex.index(r"\section{Experience}") < tex.index(r"\section{Selected Work}")
    assert tex.index("Deployed telemetry collector") < tex.index("Built low-latency")
    assert tex.count(r"\tech{C++23}") == 1
    assert r"\tech{FPGA}" in tex
    assert r"\tech{Kubernetes}" in tex
    assert r"\&" in tex
    assert "!TEX TS-program" not in tex


def test_empty_entry_selection_means_all_entries(sample_profile: dict, sample_bucket: dict):
    tex = render_latex(sample_profile, sample_bucket, BuildRequest())

    assert "Tactile Sensor Rig" in tex
    assert "Diagnostic Lead" in tex
    assert "Systems engineer focused" in tex


def test_matching_uses_aliases_and_debug_scores(client: TestClient):
    response = client.post(
        "/api/match?debug=true",
        json={
            "posting_text": "Seeking an embedded cpp and k8s engineer with FPGA experience.",
            "max_entries_per_section": 2,
            "max_bullets_per_entry": 2,
        },
    )
    assert response.status_code == 200
    body = response.json()
    assert body["summary_id"] == "sum-systems"
    assert "proj-tactile" in body["entry_ids"]
    assert "tactile-b1" in body["bullet_ids"]
    assert "tactile-b2" in body["bullet_ids"]
    assert "c++" in body["debug"]["posting_tokens"]
    assert "kubernetes" in body["debug"]["posting_tokens"]


@pytest.mark.parametrize(
    ("posting", "token"),
    [
        ("Experience with C/C++ required.", "c++"),
        ("React/node.js and C#/.NET and CI/CD.", "node.js"),
        ("React/node.js and C#/.NET and CI/CD.", "ci/cd"),
    ],
)
def test_matching_preserves_slash_dotted_and_language_tokens(posting: str, token: str):
    tokens, _ = posting_index(posting)

    assert token in tokens


def test_tag_hits_handles_phrases_without_partial_word_matches():
    tokens, text = posting_index("root cause analysis")

    assert tag_hits(["root cause"], tokens, text) == 1
    assert tag_hits(["root cause"], tokens, "root causeway") == 0


@pytest.mark.parametrize("field", ["max_entries_per_section", "max_bullets_per_entry"])
def test_matching_rejects_negative_limits(client: TestClient, field: str):
    response = client.post("/api/match", json={"posting_text": "C++ engineer", field: -1})

    assert response.status_code == 422


def test_gap_report_classifies_supported_tag_only_and_missing(client: TestClient):
    response = client.post(
        "/api/gaps",
        json={"posting_text": "Must know Python, Kubernetes, and Docker."},
    )

    assert response.status_code == 200
    assert response.json()["supported"] == ["Python", "Kubernetes"]
    assert response.json()["tag_only"] == []
    assert response.json()["missing"] == ["Docker"]


def test_gap_report_accepts_extra_terms_and_avoids_partial_words(
    client: TestClient, isolated_env, sample_bucket: dict
):
    sample_bucket["entries"][0]["tags"].append("terraform")
    isolated_env["bucket"].write_text(
        yaml.safe_dump(sample_bucket, sort_keys=False), encoding="utf-8"
    )

    response = client.post(
        "/api/gaps",
        json={
            "posting_text": ("Terraform and Kotlin for React/node.js; include ASP.NET Core."),
            "extra_terms": ["Terraform", "Kotlin"],
        },
    )
    assert response.status_code == 200
    body = response.json()
    assert "Terraform" in body["tag_only"]
    assert "Kotlin" in body["missing"]
    assert "JavaScript" not in body["posting_terms"]
    assert ".NET" in body["posting_terms"]


def test_ui_bucket_and_assets_are_served(client: TestClient):
    page = client.get("/")
    bucket = client.get("/api/bucket")
    script = client.get("/assets/app.js")
    stylesheet = client.get("/assets/styles.css")

    assert page.status_code == 200
    assert 'value="ecandidate_resume"' in page.text
    assert 'href="/assets/styles.css"' in page.text
    assert 'src="/assets/app.js"' in page.text
    assert bucket.json()["summaries"][0]["id"] == "sum-systems"
    assert "function bindEvents()" in script.text
    assert "grid-template-columns" in stylesheet.text


def test_bucket_fingerprint_tracks_changes(client: TestClient, isolated_env):
    first = client.get("/api/bucket-fingerprint").json()["bucket_fingerprint"]
    isolated_env["bucket"].write_text(
        isolated_env["bucket"].read_text(encoding="utf-8") + "\n# changed\n",
        encoding="utf-8",
    )
    second = client.get("/api/bucket-fingerprint").json()["bucket_fingerprint"]

    assert first.startswith("sha256:")
    assert second != first


def test_bucket_fingerprint_is_empty_for_missing_file(tmp_path: Path):
    paths = ResumePaths(
        content=tmp_path,
        build=tmp_path / "build",
        saved=tmp_path / "saved",
    )
    assert bucket_fingerprint(paths) == ""


def test_load_yaml_raises_for_missing_file(tmp_path: Path):
    with pytest.raises(FileNotFoundError, match="Missing required file"):
        load_yaml(tmp_path / "missing.yaml")


def test_company_directory_stays_inside_saved_root(tmp_path: Path):
    saved = tmp_path / "saved"
    saved.mkdir()

    assert resolve_company_save_dir(saved, "../../outside").is_relative_to(saved)
    assert resolve_company_save_dir(saved, None).name == "no_company"


def test_save_resume_writes_user_scoped_sidecar_and_tex(client: TestClient, isolated_env):
    response = client.post(
        "/api/save",
        json={
            "summary_id": "sum-systems",
            "section_ids": ["sec-projects"],
            "entry_ids": ["proj-tactile"],
            "bullet_ids": ["tactile-b1"],
            "company": "4iiii Innovations",
            "filename": "example_resume_4iiii",
        },
    )
    assert response.status_code == 200
    body = response.json()
    tex_path = Path(body["tex_path"])
    json_path = Path(body["json_path"])
    sidecar = json.loads(json_path.read_text(encoding="utf-8"))

    assert tex_path.exists() and json_path.exists()
    assert body["company_folder"] == "4iiii_innovations"
    assert tex_path.parent == json_path.parent
    assert tex_path.is_relative_to(isolated_env["root"] / "data")
    assert sidecar["bucket_fingerprint"] == body["bucket_fingerprint"]
    assert "company" not in sidecar["selection"]
    assert sidecar["selection"]["output_name"] == "example_resume_4iiii"


def _write_mock_pdf(path: Path) -> None:
    writer = PdfWriter()
    writer.add_blank_page(width=612, height=792)
    with path.open("wb") as stream:
        writer.write(stream)


def test_build_resume_and_serve_pdf_with_mocked_lualatex(
    client: TestClient, isolated_env, monkeypatch: pytest.MonkeyPatch
):
    def fake_run(command, *, capture_output, check, text, timeout):
        tex_path = Path(command[-1])
        _write_mock_pdf(tex_path.with_suffix(".pdf"))
        return subprocess.CompletedProcess(
            command, returncode=0, stdout="Output written", stderr=""
        )

    monkeypatch.setattr(rendering, "resolve_lualatex", lambda: "lualatex")
    monkeypatch.setattr(rendering.subprocess, "run", fake_run)
    response = client.post(
        "/api/build",
        json={
            "summary_id": "sum-systems",
            "section_ids": ["sec-projects"],
            "entry_ids": ["proj-tactile"],
            "bullet_ids": ["tactile-b1"],
            "output_name": "test_build",
        },
    )
    assert response.status_code == 200
    assert response.json()["pages"] == 1
    assert response.json()["pdf_url"] == "/build/test_build.pdf"
    pdf = client.get("/build/test_build.pdf")
    assert pdf.status_code == 200
    assert pdf.headers["content-type"] == "application/pdf"
    assert Path(client.app.state.paths.cache).is_relative_to(isolated_env["root"] / "cache")


def test_resolve_lualatex_uses_environment_override(monkeypatch: pytest.MonkeyPatch):
    configured = "/custom/tex/bin/lualatex"
    monkeypatch.setenv("RESUME_LUALATEX", configured)
    monkeypatch.setattr(
        rendering.shutil,
        "which",
        lambda command: configured if command == configured else None,
    )

    assert rendering.resolve_lualatex() == configured


def test_resolve_lualatex_uses_path_before_macos_fallback(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.delenv("RESUME_LUALATEX", raising=False)
    monkeypatch.setattr(rendering.sys, "platform", "darwin")
    monkeypatch.setattr(
        rendering.shutil,
        "which",
        lambda command: "/opt/homebrew/bin/lualatex" if command == "lualatex" else None,
    )

    assert rendering.resolve_lualatex() == "/opt/homebrew/bin/lualatex"


def test_resolve_lualatex_uses_standard_macos_tex_path(monkeypatch: pytest.MonkeyPatch):
    macos_path = "/Library/TeX/texbin/lualatex"
    monkeypatch.delenv("RESUME_LUALATEX", raising=False)
    monkeypatch.setattr(rendering.sys, "platform", "darwin")
    monkeypatch.setattr(
        rendering.shutil,
        "which",
        lambda command: macos_path if command == macos_path else None,
    )

    assert rendering.resolve_lualatex() == macos_path


def test_resolve_lualatex_reports_missing_executable(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.delenv("RESUME_LUALATEX", raising=False)
    monkeypatch.setattr(rendering.sys, "platform", "linux")
    monkeypatch.setattr(rendering.shutil, "which", lambda _command: None)

    with pytest.raises(rendering.PdfBuildError, match="RESUME_LUALATEX"):
        rendering.resolve_lualatex()


def test_build_resume_reports_lualatex_failure(client: TestClient, monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setattr(rendering, "resolve_lualatex", lambda: "lualatex")
    monkeypatch.setattr(
        rendering.subprocess,
        "run",
        lambda *args, **kwargs: subprocess.CompletedProcess(
            args, returncode=1, stdout="! Undefined control sequence.", stderr=""
        ),
    )

    response = client.post("/api/build", json={})

    assert response.status_code == 500
    assert "LuaLaTeX failed" in response.json()["detail"]


def test_build_cache_is_cleared_on_shutdown(isolated_env, monkeypatch: pytest.MonkeyPatch):
    def fake_run(command, *, capture_output, check, text, timeout):
        tex_path = Path(command[-1])
        _write_mock_pdf(tex_path.with_suffix(".pdf"))
        return subprocess.CompletedProcess(command, returncode=0, stdout="", stderr="")

    monkeypatch.setattr(rendering, "resolve_lualatex", lambda: "lualatex")
    monkeypatch.setattr(rendering.subprocess, "run", fake_run)
    app = create_app()
    with TestClient(app) as client:
        response = client.post("/api/build", json={"output_name": "cleanup"})
        assert response.status_code == 200
        build_dir = app.state.paths.cache / "resume-build"
        assert list(build_dir.iterdir())

    assert build_dir.is_dir()
    assert list(build_dir.iterdir()) == []


def test_missing_built_pdf_returns_404(client: TestClient):
    response = client.get("/build/missing.pdf")

    assert response.status_code == 404
    assert response.json()["detail"] == "PDF not found"
