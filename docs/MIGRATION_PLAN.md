# Resume-Builder Migration Plan

## Purpose

Migrate the public Resume-Builder application into this Bedrock-derived
repository while preserving its useful behaviour, keeping personal data out of
the repository, and using Bedrock for desktop, backend lifecycle, packaged
resources, writable paths, and distribution.

The reference application is commit
[`df71bdf`](https://github.com/JonKirkpatrick/Resume-Builder/commit/df71bdf119a9d4d8fa8daecf7fb6620a13b4b895).
The target started at commit
`714b53f7dc59ca07ed641f9de1aba58a87e768d2f3bf02702244f259be6bfc2d`.

## Verified reference feature inventory

| Area | Verified behaviour |
| --- | --- |
| Content model | YAML `profile.yaml` paired with `resume-bucket.yaml`; presets, summaries, sections, entries, bullets, tags, and technology labels. |
| Content selection | Manual selection, ID-aware ordering, presets, and JSON import. An empty entry or bullet ID list means all content, matching the reference behavior. |
| Matching | Token and phrase matching, configured aliases, stable tie ordering, section/entry/bullet limits, debug tokens, and score maps. |
| Gap reporting | Posting terms classified as supported in prose, tag-only, or missing; optional extra terms. |
| Import/export safety | JSON sidecars with SHA-256 bucket fingerprints; UI warning when an imported fingerprint no longer matches. |
| PDF workflow | LaTeX rendering, LuaLaTeX compilation, PDF page counting, preview, one-page warning, and generated `.tex` cleanup. |
| Saved output | Per-user-oriented intended state: company-organized `.tex` and JSON sidecars with sanitized names. |
| Frontend | Panel-based browser UI, drag/drop and keyboard reordering, presets/import, match inspector, gap report, preview, and export controls. |
| Tests | 43 reference tests covering rendering, matching, gaps, paths, fingerprints, save/build behaviour, assets, and mocked PDF compilation. |

## Bedrock integration points

| Bedrock capability | Migration use |
| --- | --- |
| Established identity | Initialized this repository as `Resume Builder`, Python package `resume_builder`, distribution/executable `resume-builder`. |
| FastAPI factory | Resume routes are registered by `resume_builder.backend.app.create_app`; health and identity endpoints remain owned by Bedrock infrastructure. |
| Resource ownership | Frontend assets and public starter YAML are package resources; runtime extraction remains managed for the FastAPI lifespan. |
| Desktop lifecycle | Existing `LocalServer`, ephemeral loopback socket, readiness check, Uvicorn worker thread, PyWebView window, and bounded shutdown remain unchanged. |
| Writable paths | Generated `.tex`/PDF build files use the platform cache path; saved resumes use the platform data path; local configuration uses the platform config path; logs remain platform log data. |
| Packaging | Runtime dependencies, resources, and the initialized launcher are collected by the existing Python and PyInstaller workflows without changing Bedrock's generic packaging scripts. |

## Target structure

```text
src/resume_builder/
├── backend/app.py              # FastAPI integration and routes
├── resume/
│   ├── content.py              # YAML paths, loading, validation, fingerprints
│   ├── matching.py             # posting matching and gap reporting
│   ├── models.py               # API request models
│   └── rendering.py            # LaTeX rendering and artifact builds
└── resources/
    ├── examples/starter/       # fictional public content pair
    └── frontend/               # migrated browser UI
```

Resume-Builder's runtime-specific `jk_window.py`, fixed-port server startup, and
install launchers are intentionally not copied because Bedrock already owns
those concerns.

## Data, configuration, and privacy

- The committed starter pair will be fictional and safe to package.
- The application will prefer `RESUME_CONTENT_DIR` when set.
- Otherwise, it will read an optional per-user `content.toml` from the Bedrock
  configuration directory, accepting a relative or absolute `content_dir`.
- If no custom location is configured, it will use packaged starter content.
- Build output will live under `AppPaths.cache`; saved artifacts will live
  under `AppPaths.data`. Neither will be placed in the checkout or installed
  application bundle.
- Existing `RESUME_MAIN_FONT` and `RESUME_DISPLAY_FONT` overrides remain.
- The supplied private migration artifacts remain ignored and are never copied
  into committed source, package resources, tests, logs, or documentation.

## Staged implementation

1. Initialize the scaffold and validate the resulting identity/package.
2. Port data loading, schema checks, matching, gaps, ordering, and LaTeX logic
   into application-owned modules.
3. Register the reference API under the Bedrock FastAPI lifespan.
4. Port the frontend and starter resources, preserving browser workflows.
5. Add reference-derived and Bedrock-integration tests, including resource and
   writable-path behaviour.
6. Exercise browser, native desktop lifecycle, and real LuaLaTeX compilation.
7. Build source/wheel and Linux native packaging artifacts, then run clean
   installed-artifact checks where the host permits.
8. Review the diff and data boundaries, complete the four migration reports,
   and record unverified areas without overstatement.

## Validation plan

- Run Ruff and the complete pytest suite after major stages.
- Validate every migrated HTTP endpoint with `TestClient` and direct browser
  probes.
- Run the reference's mocked PDF tests plus a real LuaLaTeX build.
- Exercise the browser development server from an unrelated working directory.
- Exercise two native launch/close cycles when a usable GUI session is available.
- Run `python -m build`, inspect wheel resources, and package with
  `python scripts/package.py`.
- Smoke-test the built/installable application outside the checkout where
  feasible.

## Risks and assumptions

- LuaLaTeX is an external host dependency and cannot be guaranteed by Python
  packaging. Real PDF verification depends on the local TeX toolchain and
  configured fonts.
- Linux desktop validation depends on GTK/WebKitGTK and a usable display.
- Browser preview quality and platform PDF embedding are runtime integrations
  that automated API tests cannot prove.
- PyInstaller must discover the additional YAML/PDF dependencies and packaged
  resources; packaging tests will establish whether this is automatic.
- Reference behaviour that is ambiguous or unsafe, such as empty-list meaning
  "all," will remain for parity unless tests or practical correctness justify
  a documented change.

## Initial decisions

- Preserve the reference API and frontend as the compatibility surface.
- Split the monolithic reference backend into small application modules;
  Bedrock infrastructure modules remain focused and reusable.
- Use Bedrock paths instead of the reference's checkout-local `build/` and
  `saved_resumes/` directories.
- Do not modify the Bedrock source repository or generic packaging scripts for
  this exercise.

## Outcome

The domain/backend, frontend/resource, safe configuration, tests, browser,
native desktop, real PDF, Python distribution, and Linux native packaging
stages were completed. Material changes to the plan were:

- strict bucket/profile validation was added because references and presets
  otherwise failed late in the UI/renderer;
- inherited infrastructure tests were adapted to the initialized identity,
  revealing BG-002;
- staged output moved from checkout-local directories to Bedrock cache/data
  paths;
- macOS validation remained unexercised because the available host is Linux.
