# Bedrock Gap Analysis

## Evaluation approach

Items in this register describe observable integration friction and distinguish
Bedrock behaviour from application work, external dependencies, and local
environment limitations. A workaround does not by itself make an issue a
Bedrock defect.

## Potential gaps

### BG-001 — Initializer misses bare package imports

- **Status:** workaround available; resolved in application.
- **Use case:** A template-derived application should pass the inherited test
  suite immediately after the one-time package rename.
- **Observed behaviour:** `python scripts/initialize.py` rewrote dotted imports
  such as `from bedrock.config import Settings`, but left
  `from bedrock import runtime_resources` unchanged in
  `tests/test_runtime_resources.py`. After initialization, pytest failed during
  collection with `ModuleNotFoundError: No module named 'bedrock'`.
- **Attribution:** The unchanged import is part of the inherited test suite.
  The failure is reproducibly caused by the initializer's import-rewrite rule,
  not by Resume-Builder code or the environment.
- **Workaround and cost:** Change the one bare import to `resume_builder`.
  Cost is one line, but the inherited suite is not green solely as produced by
  initialization.
- **Smallest plausible Bedrock improvement:** Replace the bare package import
  form as well as dotted imports, with tests for both `import bedrock` and
  `from bedrock import name`. Continue protecting unrelated words and file
  contents.
- **Impact / priority:** Medium. Initialization otherwise works, but a derived
  application can receive an avoidable collection failure from unchanged
  template code.

### BG-002 — Inherited tests retain template identity and rerun the initializer

- **Status:** investigated; workaround available; resolved in application.
- **Use case:** A newly initialized repository should have an inherited test
  suite that describes the derived application or clearly separates
  template-only initializer tests from application regression tests.
- **Observed behaviour:** After the one-line BG-001 correction, 12 inherited
  distribution, installed-wheel, app-resource, and packaging tests still
  failed. They hard-coded the `bedrock` package/distribution/executable or
  copied the now-initialized repository and attempted to initialize it again
  despite `.bedrock-initialized`.
- **Evidence:** Post-initialization pytest collected 77 tests with 12 failures
  and 65 passes. Failures included attempts to run a `bedrock` installed
  executable, expected `bedrock-example` health identity, expected a
  `src/bedrock` wheel tree, expected the old macOS bundle coordinates, and
  repeated-initialization `ValueError`s.
- **Attribution:** Partly template workflow friction, not a runtime defect. The
  initializer deliberately does not rewrite arbitrary prose or test
  expectations, while several distribution tests are template-reusability
  fixtures rather than derived-application checks. The application therefore
  must consciously adapt which assertions stay.
- **Workaround and cost:** Update ordinary resource/distribution/packaging tests
  to assert the initialized identity. Replace derived-copy reinitialization in
  packaging tests with the current established app, leaving the separate
  synthetic initializer suite intact. This required focused test edits rather
  than production changes.
- **Smallest plausible Bedrock improvement:** Make inherited runtime/distribution
  tests identity-driven from `identity.toml`; keep synthetic initializer
  fixtures isolated from the current application or mark them as template-only.
  A post-initialization validation command should cover both code and the
  expected inherited suite.
- **Impact / priority:** Medium. No production lifecycle failure occurred, but
  the green baseline becomes red for reasons that are easy to misdiagnose.

## Bedrock strengths

### BS-001 — Coherent one-time application identity

**Evidence.** The dry run listed every planned metadata/import/resource/package
change. Applying the initializer renamed `src/bedrock` to
`src/resume_builder`, updated the distribution and console executable, created
the package-owned identity, removed the one-time input, and created a marker in
one operation.

**Work avoided.** The migration did not need to hand-edit the package across
tests, launcher wiring, identity loading, and Python metadata.

### BS-002 — Application/runtime resource boundary

**Evidence.** The inherited frontend and identity are package resources, and the
FastAPI factory already acquires frontend resources for the active lifespan.
The reference can therefore move its assets into that existing tree without a
checkout-relative server path.

**Work avoided.** No second static-file serving mechanism or packaged resource
discovery implementation is needed.

### BS-003 — Existing desktop lifecycle

**Evidence.** The inherited launcher already provides the pre-bound loopback
socket, identity-aware readiness check, dedicated Uvicorn thread, PyWebView
window, monitor, and bounded shutdown/relaunch model.

**Work avoided.** The reference's fixed-port process management in
`jk_window.py` is unnecessary and is not copied.

### BS-004 — Second-application packaging inherited without generic edits

**Evidence.** Resume Builder added PyYAML, pypdf, packaged starter YAML, and a
substantially larger frontend/backend. `python scripts/package.py --archive`
produced a 134 MB uncompressed Linux one-directory bundle and 53 MB archive on
Ubuntu 26.04 x86-64. The copied artifact launched outside the checkout, loaded
all application resources, compiled a real PDF, and shut down normally.

**Work avoided.** No generic Bedrock packaging script, hidden import, or
app-specific PyInstaller hook was changed. Existing identity/resource discovery
and dependency collection handled the second application's ordinary Python
dependencies and package data.

### BS-005 — Per-user writable paths fit generated resume data

**Evidence.** The migration replaced checkout-local `build/` and
`saved_resumes/` with Bedrock `AppPaths.cache` and `AppPaths.data`. Browser,
native, and copied-artifact runs resolved the expected user directories;
shutdown removed only generated cache content and retained saved data.

**Work avoided.** No alternate storage stack or path abstraction was needed.

## Classified non-gaps

- LuaLaTeX and GTK/WebKitGTK availability are host/toolchain prerequisites, not
  Bedrock defects.
- Initializer prose intentionally remains application-owned; user-facing README,
  launcher help, and app descriptions require ordinary derived-app editing.
- Resume-specific matching, storage, YAML validation, PDF generation, and UI
  details belong in the application, not Bedrock.
- Updating user-facing product prose and README content after initialization is
  ordinary derived-application work, not a template defect.
