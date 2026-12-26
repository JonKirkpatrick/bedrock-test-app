# Resume-Builder Migration Log

## 2026-12-25 — Reconnaissance and baseline

**Objective.** Verify the target and reference states before changing the
application.

**Completed.** Recorded the target baseline at
`714b53f7dc59ca07ed641f9de1aba58a87e768d2f3bf02702244f259be6bfc2d` and cloned
the public reference at
`df71bdf119a9d4d8fa8daecf7fb6620a13b4b895`. Confirmed the target was still an
uninitialized Bedrock scaffold. The public reference contains 43 passing tests,
while the untouched target contains 77 passing tests once its declared
development dependencies are installed.

**Decisions.** Treat Resume-Builder's domain, APIs, frontend, and YAML as
application-owned. Preserve Bedrock's local server, identity, packaged-resource,
per-user path, and PyInstaller infrastructure. Keep the supplied private
migration data ignored and use fictional starter content in source.

**Friction.** No Python virtual environment or installed dependencies were
present initially; direct `python -m pytest` failed at collection because
`fastapi` and the editable package were unavailable. This was an environment
setup condition, not a Bedrock defect. Local `.venv` installation resolved it.

**Checks.**

- Target baseline: `77 passed` in 14.74 seconds, one Starlette/httpx deprecation
  warning.
- Reference baseline: `43 passed` in 0.57 seconds.
- Baseline working tree: clean.

## 2026-12-25 — Scaffold initialization

**Objective.** Establish the target's authoritative Resume Builder identity with
the one-time Bedrock initializer.

**Completed.** Configured `Resume Builder`, ID `resume-builder`, package
`resume_builder`, distribution `resume-builder`, and executable `resume-builder`.
Reviewed `--dry-run`, ran the initializer once, and verified that it renamed the
package, updated imports/metadata/tests, removed `bedrock-init.toml`, and created
`.bedrock-initialized`.

**Decision.** Record an initializer defect rather than changing the Bedrock
repository. The application test import is corrected locally.

**Friction.** The initializer updated `from bedrock.config import ...` style
imports but missed `from bedrock import runtime_resources`. The post-init suite
therefore collected 76 tests and failed one test module with
`ModuleNotFoundError`. The smallest application workaround is a one-line import
change. See `BG-001`.

**Bedrock strength.** The identity resource, package rename, distribution,
console entry point, related test imports, frontend resource tree, and validation
all changed coherently in one reviewed dry-run/apply workflow. The initializer
also refused repeat-style ambiguity by establishing its marker.

## 2026-12-25 — Backend, data, and frontend port

**Objective.** Preserve the reference's API and browser behaviour while moving
all runtime infrastructure onto Bedrock.

**Completed.** Added application-owned `resume` modules for validated YAML
content, path resolution, matching, gaps, ordering, LaTeX, PDF compilation, and
page counting. Registered the reference API under Bedrock's FastAPI factory.
Moved the frontend and fictional starter data into package resources. Generated
build output now uses `AppPaths.cache/resume-build`; saved artifacts use
`AppPaths.data/saved-resumes`. Added 29 focused migration tests and adapted the
inherited infrastructure tests to the established Resume Builder identity.

**Decisions.** Preserve the reference's IDs, endpoints, matching tie rules,
fingerprints, JSON shapes, empty-list semantics, and UI workflow. Add application
schema checks for IDs, section references, presets, and profile shape.

**Friction.** BG-002 surfaced because 12 inherited assertions still described
the Bedrock starter or attempted a second initialization. The production
runtime was unaffected; tests were updated to assert the initialized identity
without weakening lifecycle, distribution, or packaging coverage.

**Bedrock strengths.** No alternate server launcher, static resource server, or
writable-path stack was copied from Resume-Builder. Bedrock's app factory and
resource lifespan accommodated a substantially larger frontend and starter
content with one materialization boundary.

**Checks.** `106 passed` in 15.97 seconds and Ruff reported `All checks passed`.

## 2026-12-25 — Browser, PDF, and native validation

**Objective.** Exercise behavior rather than only API/unit contracts.

**Completed.** Started Uvicorn on `127.0.0.1:8765` and used the integrated browser
to load the full UI, observe initial preset PDF compilation, run auto-select with
debug scores, display gaps, manually toggle a section, reorder a bullet by
keyboard, and inspect export controls. Compiled a real one-page PDF through the
API (`HTTP 200`, 29,526-byte `%PDF-` response). Confirmed the supplied ignored
private content validates and remains private.

**Native result.** On Ubuntu 26.04 with PyWebView 6.2.1, GTK 3.24, and WebKit2
2.52, launched the real `resume-builder` command twice. Each run loaded frontend,
bucket, assets, and a real PDF, and closed through the window's normal Close
action. Both processes exited 0 with complete Uvicorn shutdown and used a
different ephemeral port.

**Friction.** The first environment lacked PyGObject in the venv; installing the
documented `pywebview[gtk]` extra resolved it. The native session emitted
Glycin sandbox warnings under the host's snap confinement; they did not prevent
PDF/UI behavior. Backend-failure cross-thread supervision remains unexercised.

## 2026-12-25 — Distribution and native packaging

**Objective.** Validate Bedrock's reusable packaging on this meaningfully
different second application.

**Completed.** Built
`resume_builder-0.1.0-py3-none-any.whl` and
`resume_builder-0.1.0.tar.gz`; automated clean-install tests installed the wheel
outside the checkout and ran its executable/backend from an unrelated directory.
`python scripts/package.py --archive` produced the Linux one-directory
artifact and a 53 MB ZIP. Copied the 134 MB artifact to `/tmp`, launched it from
there, observed health, resource, bucket, PDF compile, and PDF requests, then
closed it normally with exit 0.

**Bedrock strength.** No packaging script, resource declaration, hidden import,
or PyInstaller hook required a Bedrock-specific edit. The artifact contains the
identity, frontend, and starter YAML alongside PyYAML/pypdf and the existing GUI
stack.

**Friction.** The packaged process reported the host's missing optional
`canberra-gtk-module`; it did not affect the GUI or shutdown. LuaLaTeX remains an
external host tool and is not bundled. Linux compatibility is recorded only for
Ubuntu 26.04 x86-64/glibc 2.43. macOS was not available.

**Privacy review.** Wheel and source distribution contained zero
`private_migration_artifacts` paths, and no private/local/generated paths are
tracked by git.


## 2026-12-26 — macOS native packaging and PDF workflow

**Objective.** Complete the macOS half of Stage 8 by exercising the derived
Resume Builder application through its packaged native application workflow.

**Completed.** The owner reports that the macOS packaging process is now green,
including PDF generation from the packaged application. The issue was
environment-specific LuaLaTeX discovery: the GUI-launched process did not
inherit the interactive shell's PATH. The renderer now checks
`RESUME_LUALATEX`, then the process PATH, then the standard MacTeX location
`/Library/TeX/texbin/lualatex` on macOS, and provides an actionable error if
none is available. LuaLaTeX remains an external host dependency.

**Change record.** The resolver and its tests were merged through
[PR #1](https://github.com/JonKirkpatrick/bedrock-test-app/pull/1)
(merge commit `a6e4eeed13fb112f0efbf806d346701fd11b39427f86b9f8d90f909423b960dc`).
The merge commit's GitHub Actions CI run completed successfully.

**Stage 8 outcome.** The second application has now been packaged and exercised
on both Linux and macOS. The Linux result remains scoped to Ubuntu 26.04
x86-64/glibc 2.43. The macOS OS version, hardware details, and artifact size
were not recorded here. Controlled backend-thread failure supervision remains
unverified; this is separate from the packaging exit criteria.
