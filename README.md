# Resume Builder

A local desktop resume builder migrated onto the Bedrock application
foundation. Resume content stays in YAML, job descriptions can drive automatic
selection, and the browser interface previews LuaLaTeX PDFs and saves LaTeX/JSON
artifacts.

The application uses:

- **PyWebView** for the native desktop window.
- **FastAPI + Uvicorn** for the required loopback-only local backend.
- **HTML, CSS, and JavaScript** for the packaged frontend.
- **PyYAML** for resume and profile data.
- **LuaLaTeX + pypdf** for real PDF builds and page counts.
- Bedrock's package resources, lifecycle, per-user paths, and packaging scripts.

## Features

- Select presets or manually choose and reorder summaries, sections, entries,
  and bullets.
- Match job-posting text against tags and inspect match scores.
- Review terms supported in prose, supported only by tags, or missing.
- Import a plain selection or saved JSON sidecar, with a bucket-fingerprint
  warning when the source bucket changed.
- Preview a LuaLaTeX PDF in the browser/native window.
- Save generated LaTeX and selection metadata, organized by company.
- Use fictional packaged starter content without copying any private resume data
  into the repository.

## Requirements

- Python 3.11 or later.
- LuaLaTeX and the TeX packages used by the document
  (`fontspec`, `geometry`, `xcolor`, `titlesec`, `enumitem`, `hyperref`,
  `tabularx`).
- The configured profile fonts, defaulting to Avenir Next and Georgia. The
  bundled fictional profile uses Latin Modern fonts.
- Linux native launch: PyWebView's GTK/WebKitGTK host prerequisites and the
  `pywebview[gtk]` Python extra.
- macOS native launch: the operating system's Cocoa/WebKit support.

## Development setup

Create and activate a virtual environment, then install the application:

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install -e ".[dev]"
```

On Linux, install the GTK/WebKitGTK prerequisites described in Bedrock's
original development notes, then install PyWebView's GTK extra:

```bash
python -m pip install "pywebview[gtk]"
```

## Content and privacy

The packaged defaults are fictional:

```text
src/resume_builder/resources/examples/starter/
├── profile.yaml
└── resume-bucket.yaml
```

To use private content, create a directory containing both files. Resolve the
application's per-user paths:

```bash
resume-builder --show-paths
```

Then copy [content.toml.example](content.toml.example) to
`<Configuration>/content.toml` and set:

```toml
[resume]
content_dir = "/absolute/path/to/private-resume-content"
```

Alternatively, set `RESUME_CONTENT_DIR` for a process. Relative environment
paths are resolved from the current working directory; relative paths in
`content.toml` are resolved from that file's directory.

The active directory must contain `resume-bucket.yaml` and `profile.yaml`.
`RESUME_MAIN_FONT` and `RESUME_DISPLAY_FONT` can override the profile fonts.
Do not commit contact details, job-search records, personal resume content, or
generated artifacts.

## Run in a browser

From the repository:

```bash
uvicorn resume_builder.backend.app:app --host 127.0.0.1 --port 8765 --reload
```

Open <http://127.0.0.1:8765/>. This preserves the development workflow while the
native desktop application remains the primary deployment target.

## Run the desktop application

After installing the project:

```bash
resume-builder
```

The launcher binds Uvicorn to an OS-selected port on `127.0.0.1`, verifies the
health response and application identity, and starts the PyWebView GUI on the
main thread. Closing the window performs bounded backend shutdown. A
second launch uses a new `LocalServer` instance.

## Using the application

1. Start with a preset or select content manually.
2. Paste a job description and use **Auto-select**; optionally inspect the score
   meters and matcher JSON.
3. Use **Gap report** to review evidence coverage.
4. Use **Compile PDF** and review the preview. A multi-page result is reported.
5. Use **Save .tex + .json** to create artifacts organized by company.
6. Import a selection or sidecar in **Presets & import**. A fingerprint mismatch
   remains a warning; the selection is still applied.

The API includes:

| Method | Path | Purpose |
| --- | --- | --- |
| `GET` | `/api/bucket` | Active validated resume bucket |
| `POST` | `/api/match` | Select relevant IDs; `?debug=true` adds scores |
| `GET` | `/api/bucket-fingerprint` | Current bucket fingerprint |
| `POST` | `/api/gaps` | Resume-coverage gap report |
| `POST` | `/api/build` | Compile and preview a PDF |
| `POST` | `/api/save` | Save LaTeX and JSON artifacts |
| `GET` | `/build/{filename}` | Serve generated PDF preview |

## Writable locations

Bedrock's `AppPaths` resolves operating-system-specific locations:

- Configuration: user config directory.
- Saved resumes: user data directory / `saved-resumes`.
- Temporary PDF/LaTeX build cache: user cache directory / `resume-build`.
- Logs: user log directory / `application.log`.

Generated build files are cleared on normal application shutdown. Saved
resumes are persistent user data and are never removed by application cleanup.

## Tests

```bash
python -m pytest -v
python -m ruff check .
```

The automated suite validates the reference-derived matching, gaps, ordering,
fingerprints, saves, mocked PDF builds, packaged resources, lifecycle, wheel
contents, clean installation, and packaging plans. It does not create a native
window and does not substitute for real LuaLaTeX or platform packaging checks.

## Build distributions

Build the Python source distribution and wheel:

```bash
python -m build
```

Install packaging tooling:

```bash
python -m pip install -e ".[packaging]"
```

Dry-run or build the current platform:

```bash
python scripts/package.py --dry-run
python scripts/package.py
```

Expected native outputs are:

- Linux: `dist/linux/resume-builder/`
- macOS: `dist/macos/Resume Builder.app`

See [ARCHITECTURE.md](ARCHITECTURE.md), the
[desktop smoke test](docs/desktop-smoke-test.md), and the
[migration validation report](docs/VALIDATION_REPORT.md) for precise
guarantees and recorded evidence.
