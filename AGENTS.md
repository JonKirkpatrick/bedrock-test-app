# Agent Guidance

This file provides repository-specific instructions for coding agents and other automated contributors. Read it before making changes, then consult the relevant design and workflow documents.

## Project intent

Bedrock is a GitHub template repository for native desktop applications built with Python, FastAPI, Uvicorn, PyWebView, and a web frontend.

- Bedrock owns recurring desktop, backend lifecycle, configuration, filesystem, and packaging infrastructure.
- A project created from the template owns its application identity, domain logic, API routes, frontend behaviour, data model, and application-specific dependencies.
- The initial platform targets are macOS and Linux. Do not claim Windows support.
- This is a template repository, not currently a separately distributed Python framework package.

Preserve the project's low-ceremony approach. Prefer the smallest coherent solution to a demonstrated need over speculative abstractions or plugin systems.

## Read before changing

- `README.md` — setup, development commands, initialization, and user-facing workflow.
- `ARCHITECTURE.md` — runtime design, boundaries, lifecycle guarantees, and known limitations.
- `docs/desktop-smoke-test.md` — manual native integration checks.
- `docs/packaging-plan.md` — packaging requirements, open decisions, and validation strategy.

Keep these documents mutually consistent when behaviour or workflow changes.

## Development environment and tests

- Python 3.11 or later is required.
- Install the project and development dependencies with `python -m pip install -e ".[dev]"`.
- On Linux, install the PyWebView GTK extra and its operating-system GTK/WebKitGTK prerequisites as documented in `README.md`; the Python extra can be installed with `python -m pip install "pywebview[gtk]"`.
- Run the automated suite with `python -m pytest -v`.
- The test suite does not launch a real PyWebView window. After changing desktop lifecycle or GUI integration, follow `docs/desktop-smoke-test.md` on the affected operating systems.
- Do not claim a platform smoke test or packaged-artifact test passed unless it was actually run and observed.

Use the repository's existing pytest and Ruff configuration. Avoid adding dependencies unless the change requires them and the project metadata is updated accordingly.

## Runtime invariants

Preserve these design constraints unless a deliberate architectural change is proposed and documented:

1. PyWebView's GUI loop runs on the main thread; Uvicorn runs in a dedicated background thread.
2. The backend binds to `127.0.0.1` on an OS-selected ephemeral port using a pre-bound socket.
3. The backend is not exposed to the LAN by default.
4. Readiness is established through the health endpoint and expected application identity, not merely by observing that a port is open.
5. Each `LocalServer` instance is single-use. A new instance is required for another run.
6. Startup and shutdown are bounded and failures remain visible. Cleanup must not silently turn a failed shutdown into success.
7. If cleanup fails while another exception is already propagating, preserve the original exception and report the cleanup failure.
8. The monitor currently detects backend-thread termination, not a live but unresponsive backend. Do not document it as a heartbeat or health monitor.
9. Cross-thread window destruction is a platform integration concern; unit tests alone do not prove GUI backend safety.
10. The health endpoint and unpredictable local port are not authentication mechanisms.

Do not weaken these invariants merely to simplify tests or packaging.

## Identity, initialization, and versioning

- `src/<package>/resources/identity.toml` is the authoritative established application identity.
- `.bedrock/metadata.toml` records the Bedrock template baseline and metadata schema version. It is not the derived application's release version.
- `[project].version` in `pyproject.toml` belongs to the application in this repository.
- `bedrock-init.toml` is the one-time input used by someone creating a project from this template.
- The initializer renames the Python package and updates related metadata and imports in a derived repository.

**Do not run `python scripts/initialize.py` against this template repository.** It is destructive to the template's own package identity and is intended for a repository created from the template. Use a disposable copy or test fixture when exercising real initialization. `--dry-run` is safe for inspection, but does not replace tests.

When changing initializer behaviour, preserve rollback guarantees and test both successful initialization and failure recovery. Do not assume a file absent from a test fixture should be deleted during rollback; verify that pre-existing files are restored byte-for-byte.

## Filesystem and resources

- Use Python package resources for read-only identity and frontend assets.
- Use `AppPaths` / platformdirs for per-user configuration, data, cache, and log locations.
- Do not write persistent user data into the repository, current working directory, or installed application bundle.
- Do not assume the process current working directory is the repository root.
- Keep shipped, read-only application resources conceptually separate from writable user data.
- When changing resource loading, consider both development and future packaged execution.

## Packaging direction

Python source and wheel distribution packaging is implemented and validated. `python scripts/package.py` dispatches the proven PyInstaller workflows for macOS and Linux. Its macOS `.app` and optimized Linux one-directory artifacts have both been manually validated. Linux compatibility is established only for the explicitly tested Ubuntu 26.04 x86-64/glibc 2.43 environment. No final cross-platform artifact format has been selected.

The intended outcome is a reusable packaging workflow inherited by every repository created from Bedrock:

- One documented, platform-appropriate command should produce a distributable in a predictable output directory.
- Common Python dependencies and application resources should be handled automatically where practical.
- A derived application should be able to add its own dependencies, icons, and resources without editing Bedrock's generic packaging implementation.
- Native dependencies and host prerequisites must be identified honestly; do not promise that every library can be bundled automatically.
- The first proof of concept should package the current minimal application on macOS and Linux.
- A second, meaningfully different derived application must validate reusability before the workflow is considered complete.
- Keep packaging build-time tooling out of the installed runtime unless a concrete requirement justifies it.
- Defer Windows, automatic updates, signing/notarization as a prerequisite for the first proof of concept, and speculative packaging plugin systems.

Read `docs/packaging-plan.md` before making packaging decisions. Treat candidate tools and output formats in that document as candidates, not settled choices.

## Change discipline

- Inspect the relevant implementation and tests before editing.
- Make focused changes; avoid unrelated refactoring.
- Add or update tests for changed behaviour, especially lifecycle, initialization, identity, and rollback behaviour.
- Update README or architecture documentation when observable behaviour, supported platforms, commands, or guarantees change.
- Keep documentation precise about what is implemented, what has been tested, what remains unverified, and what is only planned.
- Do not convert a design intention into a claimed implementation.
- Do not silently change public commands, environment-variable names, identity semantics, or template initialization behaviour.
- Never remove user data as part of application cleanup or packaging.
