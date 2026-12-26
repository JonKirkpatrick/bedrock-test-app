# Resume-Builder Migration Validation Report

Status: migration and native packaging validated on Linux and macOS within the
recorded test scope. Controlled backend-failure supervision remains unverified.

## Environment

| Item | Value |
| --- | --- |
| Date | 2026-12-25 |
| Platform | Ubuntu 26.04.1 LTS x86-64 |
| Kernel | Linux 7.0.0-48-generic |
| glibc | 2.43 |
| Python | CPython 3.14.4 |
| FastAPI / Uvicorn | 0.168.4 / 0.58.0 |
| PyWebView | 6.2.1 |
| GTK / WebKit2 | GTK 3.24 / WebKit2 2.52 |
| LuaLaTeX | LuaHBTeX 1.22.0, TeX Live 2025 |
| PyInstaller | 6.22.3 |
| PyYAML / pypdf | 6.0.5 / 7.4.2 |
| Target baseline | `714b53f7dc59ca07ed641f9de1aba58a87e768d2f3bf02702244f259be6bfc2d` |
| Reference baseline | `df71bdf119a9d4d8fa8daecf7fb6620a13b4b895` |

## Baseline validation

| Command | Result |
| --- | --- |
| `python3 -m pytest -v` without installing the target | Collection failed: `fastapi` and `bedrock` unavailable; this is an unset-up environment. |
| `.venv/bin/python -m pytest -v` in the untouched target after editable install | `77 passed` in 14.74 seconds; one Starlette/httpx deprecation warning. |
| Reference `.venv/bin/python -m pytest -v` | `43 passed` in 0.57 seconds. |
| Post-initialization `.venv/bin/python -m pytest -v` before BG-001 workaround | Collection failed in `test_runtime_resources.py`; bare `bedrock` import remained. |
| Full post-migration `.venv/bin/python -m pytest -v` | `106 passed` in 15.97 seconds. |
| `.venv/bin/python -m ruff check .` | `All checks passed`. |

## Automated and API validation

| Area | Evidence |
| --- | --- |
| Reference parity | Tests cover aliases, slash/dotted tokens, stable matching, limits, gaps, ordering, LaTeX escaping, presets/sidecar fields, fingerprints, and user-scoped save paths. |
| Bedrock integration | Tests cover FastAPI health/identity, packaged and ZIP-backed resources, lifecycle cleanup, LocalServer, wheel contents, and clean installed execution outside the checkout. |
| Private content selection | `RESUME_CONTENT_DIR=private_migration_artifacts` returned `/api/bucket` HTTP 200 and validation passed; no private values were recorded. |
| Real PDF endpoint | `/api/build` returned HTTP 200, one page, and a valid 29,526-byte `%PDF-` response with the starter content. |

## Browser workflow

Command:

```bash
.venv/bin/uvicorn resume_builder.backend.app:app --host 127.0.0.1 --port 8765
```

Observed through the integrated browser:

- The full Resume Builder page, presets, and content loaded.
- The initial preset compiled a real one-page PDF preview.
- Auto-select produced debug tokens/scores from a pasted job description.
- Gap report classified posting terms.
- Manual section selection triggered a rebuild.
- Keyboard reordering moved a bullet and triggered a rebuild.
- Export fields and save controls rendered with the profile-derived filename.

## Native Linux desktop

Command:

```bash
.venv/bin/resume-builder
```

Two immediate launches completed on the same desktop session:

1. Each used an OS-selected loopback port.
2. Health, frontend, CSS, JavaScript, bucket, build, fingerprint, and PDF
   requests all returned 200.
3. A real PyWebView GTK window displayed the application.
4. The window was closed through its normal accessibility-exposed Close
   action, not forced termination.
5. Each process exited 0 after `Application shutdown complete`.

The host displayed Glycin sandbox warnings inside snap confinement, but the UI,
PDF, and shutdown completed. A controlled backend-thread termination test
remains unexercised because adding a production failure endpoint would violate
the existing smoke-test design.

## Python distribution

Command:

```bash
.venv/bin/python -m build
```

Produced:

- `resume_builder-0.1.0-py3-none-any.whl` (36 KB)
- `resume_builder-0.1.0.tar.gz` (50 KB)

The wheel clean-install test creates an isolated virtual environment, installs
the wheel, runs `resume-builder --show-paths`, starts/stops `LocalServer`, and
loads the frontend from an unrelated working directory. Both distribution
archives contained zero private migration paths.

## Linux native packaging

Commands:

```bash
.venv/bin/python scripts/package.py --dry-run
.venv/bin/python scripts/package.py --archive
```

Result:

- One-directory artifact:
  `dist/linux/resume-builder/` (134 MB uncompressed)
- Archive:
  `dist/linux/resume-builder-0.1.0-linux-x86_64.zip` (53 MB)
- Prerequisites detected: PyGObject 3.50.0, GTK 3.24, WebKit2 2.52.

The artifact contains the identity, frontend, public starter YAML, PyYAML, pypdf,
and required runtime dependencies. It was copied to
`/tmp/resume-builder-native-smoke`, launched there from outside the checkout,
loaded all UI/API resources, compiled a real PDF, and closed normally with exit
0. The artifact run emitted a missing optional `canberra-gtk-module` host
message; it did not affect functionality.

No generic Bedrock packaging script or app-specific PyInstaller hook was
modified to achieve this result.

## Privacy review

- No private migration directory is tracked.
- Wheel and source distribution inspection found zero
  `private_migration_artifacts` entries.
- The public packaged content is fictional.
- Generated `.tex`, PDF, and JSON paths use user cache/data directories.
- `content.ini`, `content.toml`, `local/`, `saved_resumes/`, and generated
  build paths are ignored.

## Native macOS packaging

The owner subsequently completed the macOS half of the derived-application
packaging check on Apple hardware. The Resume Builder application was packaged
as a native macOS application and exercised through its PDF-generation
workflow.

The first packaged GUI launch exposed an environment difference: the
interactive shell's `PATH` was not available to the app, so the renderer could
not locate the externally installed LuaLaTeX executable. The application now
resolves LuaLaTeX in this order:

1. The explicit `RESUME_LUALATEX` environment override.
2. `lualatex` on the process `PATH`.
3. The standard MacTeX path, `/Library/TeX/texbin/lualatex`, on macOS.

If none is available, the application reports an actionable error. LuaLaTeX
remains a host dependency; TeX Live is not bundled. The owner reports that the
packaged macOS PDF workflow is now green.

The resolver change and tests were merged in
[PR #1](https://github.com/JonKirkpatrick/bedrock-test-app/pull/1). The merge
commit's GitHub Actions CI run completed successfully. Exact macOS OS, hardware,
and artifact-size details were not recorded in this report and are therefore
not asserted here.

## Pending validation

- Controlled backend-thread termination and monitor-driven window destruction
  on real GUI toolkits.
- Portability to Linux distributions/glibc versions outside the explicitly
  recorded Ubuntu 26.04 x86-64/glibc 2.43 environment.
