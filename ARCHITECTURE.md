# Resume Builder Architecture

## 1. Scope

Resume Builder is a derived Bedrock application. Bedrock owns recurring desktop
and backend lifecycle infrastructure. The `resume_builder` package owns resume
data, matching, API routes, the frontend, LaTeX rendering, PDF generation, and
application-specific writable data.

The initial native targets remain macOS and Linux. Windows is not implemented.

## 2. Runtime architecture

One application process coordinates:

- A PyWebView GUI loop on the main thread.
- Uvicorn in a dedicated background thread.
- A FastAPI application serving the packaged frontend and resume APIs.

`LocalServer` pre-binds a TCP socket to `127.0.0.1` on an OS-selected ephemeral
port. It starts Uvicorn on that socket and verifies `/api/health`, including the
`resume-builder` identity, before showing the native window. The local HTTP
service is a loopback application boundary, not an authentication boundary
against same-user processes.

Normal window closure stops the backend monitor, requests Uvicorn shutdown, and
waits for the configured bounded timeout. Each `LocalServer` is single-use.
Cleanup failures remain visible. The monitor detects backend-thread termination,
not a live but unresponsive backend.

## 3. Application ownership

| Layer | Responsibility |
| --- | --- |
| `desktop/launcher.py` | Bedrock-owned server thread, readiness, GUI, monitor, shutdown. |
| `backend/app.py` | Resume Builder routes and FastAPI lifespan integration. |
| `resume/content.py` | Content path/configuration, YAML loading, schema validation, fingerprints, writable output paths. |
| `resume/matching.py` | Token matching, selection limits, debug scores, gap classification. |
| `resume/rendering.py` | Selection ordering, LaTeX rendering, LuaLaTeX, page counting. |
| `resources/frontend/` | Packaged browser workflow and PDF preview interface. |
| `resources/examples/starter/` | Fictional bucket/profile used when no private content is configured. |

## 4. FastAPI lifespan and resources

`create_app()` is side-effect free. During lifespan startup it:

1. Acquires the complete packaged resource root, materializing it temporarily
   for non-filesystem package loaders.
2. Starts static frontend asset serving for the lifespan.
3. Resolves private content from `RESUME_CONTENT_DIR`, then per-user
   `content.toml`, then packaged starter YAML.
4. Validates the profile and bucket, including IDs and preset relationships.
5. Clears stale generated build-cache contents.

During shutdown it stops static serving and clears generated build cache.
Materialized resources are released before the lifespan exits. Saved user data
is never cleared.

## 5. Data model

`resume-bucket.yaml` contains:

- named presets;
- summaries with stable IDs and tags;
- sections with stable IDs and tags;
- entries attached to a section and carrying tags, technology labels, and
  bullets;
- bullets with stable IDs, tags, technology references, and resume prose.

`profile.yaml` contains display/contact data and optional font names. It remains
separate from reusable resume content so private contact information can be
kept outside packaged public data.

The loader validates required files, mappings, unique IDs, section references,
preset selection IDs, technology-key shape, and contact links. Invalid content
fails application startup visibly rather than producing a partially valid UI.

## 6. Selection, matching, and fingerprints

The browser and API preserve the reference's ordering behavior:

- A non-empty ID list selects and orders only requested IDs.
- Empty `entry_ids` and `bullet_ids` mean include all.
- Unknown imported IDs are ignored by the renderer.
- Unknown summaries fall back to the first summary.

Matching canonicalizes configured aliases, supports dotted/slash terms and
multi-word phrase boundaries, preserves YAML order for score ties, and applies
per-section/per-entry limits. Debug responses expose token and score maps.

Gap analysis distinguishes posting terms found in rendered prose, found only in
tags/technology keys, or missing. It is review assistance, not claim validation.

Saved sidecars include a SHA-256 fingerprint of the complete bucket. A changed
fingerprint warns on import but does not authenticate or validate sidecar
contents.

## 7. PDF and saved artifacts

`/api/build` renders LaTeX, invokes LuaLaTeX with a 30-second timeout, reads the
PDF page count with pypdf, and serves the PDF under `/build/{filename}`.
Generated sources and PDFs use the cache directory and are removed at lifespan
shutdown.

`/api/save` writes a sanitized `.tex` and JSON sidecar under the data directory,
grouped by a sanitized company slug. This persistent data is retained until the
user removes it. No resume data is written into the checkout or installed
bundle.

LuaLaTeX and TeX package/font availability are host prerequisites. A successful
mocked unit build is distinct from real PDF compilation.

## 8. Packaging and installed execution

Python distributions include the runtime package, frontend, starter YAML, and
identity resource through setuptools package data. The existing PyInstaller
workflow uses the same identity and collects the package without generic
script changes. Application dependencies are declared in `pyproject.toml`.

Native artifacts inherit the Bedrock requirement to launch outside the
repository and virtual environment, resolve package resources, and write only
to per-user locations. Linux compatibility is limited to the host environment
actually validated.

## 9. Security and operational boundaries

- The backend binds to loopback only.
- The health endpoint and random local port are not authentication.
- Resume YAML and imported selections are local data, but they should still be
  treated as untrusted inputs for shape and output-path purposes.
- Company/file values are sanitized and constrained beneath the saved root.
- Links and email values inserted into LaTeX should be valid application data;
  profile content is never embedded into bundled resources.
- Logs and exceptions must remain useful without exposing private resume content.

## 10. Validation boundaries

Automated tests prove request/response behaviour, matching, rendering, resource
ownership, lifecycle decisions, distributions, and clean installed execution.
They do not establish:

- real native window integration on a given operating system;
- graphical PDF-preview behavior in PyWebView or a browser;
- availability of the correct LuaLaTeX packages/fonts;
- cross-platform portability beyond the environment actually exercised.

Those checks are recorded separately in
[docs/VALIDATION_REPORT.md](docs/VALIDATION_REPORT.md).
