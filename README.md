# Resume Builder — Bedrock Migration Case Study

This repository is the completed application produced by a real-world migration experiment: taking an existing, somewhat unconventional desktop application and moving it onto **[Bedrock](https://github.com/JonKirkpatrick/bedrock)**, a reusable foundation for Python desktop applications.

It is both a working application and an engineering record. The purpose was not simply to make the app run. It was to test whether an AI coding agent could inspect two unfamiliar codebases, distinguish application-specific behaviour from reusable desktop infrastructure, and carry out a substantial migration without turning Bedrock into a one-off framework for this particular project.

The experiment is documented in the [Bedrock migration case study](https://github.com/JonKirkpatrick/bedrock/tree/main/docs/migration-case-study).

## What this application does

Resume Builder is a local desktop application for assembling tailored resumes from structured content.

Resume and profile information are maintained as YAML. The application can use a job description to identify relevant experience, let the user review and refine the selection, and produce a typeset PDF. It also supports saved selections and generated LaTeX/JSON artifacts.

The migrated application includes:

- YAML resume-bucket and profile loading and validation.
- Job-description matching, tags, aliases, and match-score inspection.
- Manual selection and ordering of resume content.
- Presets and JSON selection import/export.
- Bucket fingerprints to warn when an imported selection refers to changed source content.
- Gap reporting to help identify where a resume does or does not address a job description.
- LaTeX-based PDF generation and in-app preview.
- Saving generated LaTeX and selection metadata.

The repository includes fictional starter content. It does not contain the private resume material used for the owner's local migration validation.

## Why this migration was an interesting test

The original application was not built around a conventional web-service or desktop-GUI architecture. It combines a browser-based interface, a local Python backend, structured YAML content, domain-specific matching logic, and an external LaTeX typesetting workflow inside a native desktop window.

That combination matters. A migration tool cannot safely assume that the application is a standard web app waiting to be wrapped, or that its domain logic belongs in the desktop framework. It has to understand the actual responsibilities and preserve the parts that make the application useful.

The migration brief therefore set a clear architectural boundary:

- **Bedrock owns the recurring desktop infrastructure:** application identity, FastAPI integration, frontend resource handling, local server lifecycle, per-user paths, and packaging.
- **Resume Builder owns the application:** resume data and schemas, matching and gap analysis, selection workflows, API behaviour, interface, and application-specific dependencies.

The target repository was deliberately kept separate from the Bedrock source repository. Potential template shortcomings were recorded for later evaluation rather than patched opportunistically during the migration.

## What Bedrock provided

The migrated application uses Bedrock's existing mechanisms for:

- Application initialization and identity.
- FastAPI application construction and route integration.
- Frontend resource packaging and serving.
- Native desktop startup and local Uvicorn server lifecycle.
- Loopback binding, readiness checks, and bounded shutdown.
- Operating-system-specific per-user configuration, data, cache, and log paths.
- Python distribution and native packaging workflows.

The migration did not require changes to Bedrock's generic packaging scripts or platform-specific packaging hooks. That is an important result of the experiment: the application could adopt the template's infrastructure while keeping its own domain model and behaviour in its own codebase.

The migration did expose a small number of integration and test-harness issues, which are recorded in the case-study reports rather than hidden or silently worked around.

## Architecture and technologies

- **Python** — application logic and backend.
- **FastAPI + Uvicorn** — local HTTP API and development server.
- **PyWebView** — native desktop window.
- **HTML, CSS, and JavaScript** — user interface.
- **PyYAML** — structured resume and profile content.
- **LuaLaTeX** — PDF typesetting.
- **pypdf** — PDF inspection and page counts.
- **Bedrock** — reusable desktop application infrastructure.

The application can also be run in a browser during development, while the native desktop application is the intended deployment experience.

## Repository guide

| Document | What it contains |
| --- | --- |
| [Architecture](ARCHITECTURE.md) | Application structure, responsibilities, and runtime design. |
| [Migration brief](MIGRATION_BRIEF.md) | Original assignment, constraints, boundaries, and completion criteria given to the coding agent. |
| [Migration plan](docs/MIGRATION_PLAN.md) | Reconnaissance findings and planned migration approach. |
| [Migration log](docs/MIGRATION_LOG.md) | Chronological record of the implementation and decisions. |
| [Bedrock gap analysis](docs/BEDROCK_GAP_ANALYSIS.md) | Evidence-based assessment of template strengths and friction encountered. |
| [Validation report](docs/VALIDATION_REPORT.md) | Tests, smoke tests, PDF and packaging checks, and known limitations. |
| [Desktop smoke test](docs/desktop-smoke-test.md) | Native application smoke-test procedure. |

For the experiment's broader conclusions and execution methodology, see the [Bedrock case-study folder](https://github.com/JonKirkpatrick/bedrock/tree/main/docs/migration-case-study), including its post-mortem, experiment protocol, and agent execution record.

## Run it

### Requirements

- Python 3.11 or later.
- LuaLaTeX and the TeX packages used by the document template.
- The profile fonts configured for the application. The bundled fictional starter profile uses Latin Modern fonts.
- On Linux, the GTK/WebKitGTK prerequisites required by PyWebView.

### Install for development

Create and activate a virtual environment, then install the project and development dependencies:

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install -e ".[dev]"
```

On Linux, install the required GTK/WebKitGTK system packages and the PyWebView GTK extra:

```bash
python -m pip install "pywebview[gtk]"
```

### Run the desktop application

```bash
resume-builder
```

### Run the browser development server

```bash
uvicorn resume_builder.backend.app:app --host 127.0.0.1 --port 8765 --reload
```

Then open [http://127.0.0.1:8765/](http://127.0.0.1:8765/).

### Configure your own resume content

The repository contains fictional starter data under:

```text
src/resume_builder/resources/examples/starter/
├── profile.yaml
└── resume-bucket.yaml
```

To use your own content, create a directory containing both files and configure the application to use it. One option is to copy `content.toml.example` to the application's configuration directory and set:

```toml
[resume]
content_dir = "/absolute/path/to/private-resume-content"
```

You can find the platform-specific configuration directory with:

```bash
resume-builder --show-paths
```

Alternatively, set `RESUME_CONTENT_DIR` in the process environment. Keep personal resume data, contact details, job-search records, and generated documents out of version control.

## Validation and limitations

The migration was exercised as an application, not just checked for successful imports. The recorded validation includes automated tests and linting, browser interaction, PDF generation, and native-package validation on both Linux and macOS. The Linux artifact was launched outside the source checkout, exercised through PDF generation, and closed normally. The macOS application was packaged and its PDF-generation workflow was verified after correcting LuaLaTeX discovery for the packaged GUI launch environment.

The reports distinguish automated or mocked checks from real end-to-end checks. Linux packaging evidence remains specific to the recorded Ubuntu 26.04 x86-64/glibc 2.43 environment; it is not a claim of universal Linux compatibility. Controlled backend-thread failure supervision remains unverified. LuaLaTeX remains an external system dependency and is not bundled with the application.

Consult the [validation report](docs/VALIDATION_REPORT.md) for the exact environment, commands, results, and outstanding limitations.

## What this repository is — and is not

This is an experimental migration target and a public engineering case study. It is not presented as a polished, independently maintained resume product, nor as a general-purpose framework. The reusable desktop foundation is [Bedrock](https://github.com/JonKirkpatrick/bedrock); this repository demonstrates one substantial application built on it.

The central question behind the work was simple:

> Can an AI coding agent take an application with an unusual architecture, understand the boundary between its domain and the template's infrastructure, and migrate it without either reinventing the infrastructure or forcing the application into the wrong shape?

This repository preserves the application, the migration artifacts, the friction encountered, and the validation evidence so that others can inspect the result and judge for themselves.
