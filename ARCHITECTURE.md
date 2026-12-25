# Bedrock Architecture

> **Status:** macOS and Linux PyInstaller proofs complete; reusable packaging workflow implemented
> **Last updated:** 2026-12-25

Bedrock is a reusable GitHub project template for cross-platform desktop applications built with Python, FastAPI, PyWebView, and standard web technologies. It provides recurring infrastructure while each application owns its domain logic, interface, API behaviour, and data model.

## 1. Goals and non-goals

Bedrock initially targets macOS and Linux. It provides a native desktop window, a required local FastAPI backend served by Uvicorn, an HTML/CSS/JavaScript frontend, configuration and filesystem conventions, and a foundation for repeatable testing and packaging.

Bedrock is not a hosted web framework, frontend framework, game engine, prescribed persistence layer, or separately distributed Python package at this stage. Applications may add those capabilities when needed.

## 2. Architectural principles

Infrastructure belongs to Bedrock; application behaviour belongs to the project created from the template.

| Bedrock provides | Each application provides |
|---|---|
| Desktop window and launch lifecycle | Application identity and presentation |
| FastAPI server startup and shutdown | API routes and business logic |
| Frontend asset-serving conventions | HTML, CSS, and JavaScript functionality |
| Runtime configuration conventions | Application-specific settings |
| Per-user filesystem locations | Data formats and persistence |
| Logging and lifecycle coordination | Meaningful application log events |
| Testing structure and workflow | Tests for application behaviour |

The desktop, backend, and frontend remain distinct responsibilities. The frontend can perform substantial work locally and uses HTTP when it needs backend services. No frontend framework is required.

## 3. Runtime architecture

The launcher coordinates two concurrent components in one application process:

- PyWebView's GUI loop runs on the main thread.
- Uvicorn runs in a dedicated background thread.

The frontend is served by the local FastAPI application.

### 3.1 Startup

The launcher:

1. Loads runtime settings and resolves per-user filesystem locations.
2. Creates writable directories and configures logging.
3. Creates a TCP socket bound to 127.0.0.1 on an OS-selected ephemeral port.
4. Passes that already-bound socket to Uvicorn, avoiding a bind-then-rebind port-allocation race.
5. Starts Uvicorn in a background thread.
6. Waits for Uvicorn startup and verifies the application through its health endpoint, including the configured application identity.
7. Creates the PyWebView window and starts the GUI loop.

Startup has a configurable timeout. If the backend exits or fails to become healthy, startup fails and the launcher attempts bounded cleanup. A LocalServer instance is single-use.

### 3.2 Local networking

The backend binds to loopback only and is not exposed to the LAN by default. The launcher owns the pre-bound socket. The health endpoint establishes readiness and application identity; it is not authentication.

The local HTTP service is an application boundary, not a security boundary against other processes running under the same user account. An unpredictable port alone is not authentication.

### 3.3 Runtime supervision and shutdown

While the GUI is running, a PyWebView startup callback monitors the Uvicorn thread.

- If the backend thread exits unexpectedly, the monitor logs the failure and asks the desktop window to close.
- When the window's closed event fires, it signals the monitor to stop.
- After the GUI loop returns normally, the launcher requests backend shutdown and waits for a bounded interval.
- Shutdown is safe to call repeatedly.
- A shutdown timeout is reported rather than treated as successful cleanup.

If startup or GUI execution raises an exception, the launcher attempts backend cleanup but preserves the original exception if cleanup also fails. On normal GUI exit, a cleanup failure remains visible.

The monitor detects thread termination. It does not currently detect a backend that remains alive but becomes unresponsive after startup. Health polling or a heartbeat may be considered if an application requires that guarantee.

The monitor calls window.destroy from its callback thread. Its behaviour must be verified against the actual PyWebView GUI backend on each supported operating system; automated unit tests cannot establish platform GUI-thread safety.

### 3.4 Development mode and frontend communication

The frontend communicates with FastAPI through HTTP. A small frontend API module centralizes request handling. PyWebView's JavaScript bridge may be used for native integration where justified, but HTTP remains the ordinary application interface.

The backend can also be run directly with Uvicorn for browser-based development and inspection. This is a development convenience; the desktop application remains the primary deployment target.

## 4. Application structure and integration points

The current template separates the desktop launcher, backend application factory, frontend assets, tests, and documentation.

Runtime resources are owned by the application package under `src/<package>/resources/`. This currently contains the authoritative identity record and frontend. The runtime resolves them through Python resource APIs rather than from the repository root or process working directory. The initializer renames the entire package, writes the established identity into that resource tree, validates the expected frontend, and removes its one-time input file after successful validation. A derived application also adapts its FastAPI routes and services, frontend, application-specific settings, and tests.

## 5. Identity, configuration, versioning, and filesystem

Established application identity is stored in `src/<package>/resources/identity.toml` and loaded as an immutable `ApplicationIdentity` through a shared runtime-resource interface. It is the source for the display name, stable application ID, description, Python import package, Python distribution name, and console executable. Identity is not overridden through environment variables.

The Python import package, distribution name, and console executable are deliberately distinct:
- **Package** determines the import namespace and `src/<package>` directory.
- **Distribution** is the name used by Python packaging tools in `pyproject.toml`.
- **Executable** is the command installed by the `[project.scripts]` entry point.

The one-time `bedrock-init.toml` file supplies initial values. After initialization, the authoritative identity record is retained as a package resource and the input file is removed. The initializer validates that the identity agrees with `pyproject.toml`, the source package directory, console entry point, and packaged frontend structure. A marker prevents accidental repeat initialization.

Versioning separates three concepts:
- `[project].version` in `pyproject.toml` is the derived application's own version.
- `[bedrock].version` in `.bedrock/metadata.toml` records the Bedrock template baseline from which the application was created.
- `metadata_schema_version` identifies the format of the Bedrock metadata file.

The initial application and template baseline versions are both `0.1.0`; they evolve independently. The initial metadata schema version is `1`. This records provenance but does not implement template updates.

Operational runtime settings are supplied through environment variables and validated by the Bedrock settings model. They include debug mode, window dimensions, and startup and shutdown timeouts. The `BEDROCK_` namespace remains a framework-level convention rather than being rewritten for each derived application.

Bundled runtime resources are treated as read-only. Bedrock uses platformdirs to resolve per-user configuration, persistent data, cache, and log locations. Applications must not assume the current working directory is the repository root or that writable data belongs beside installed resources. Cleanup must not delete persistent user data.

## 6. Errors and background work

Startup and shutdown operations have explicit timeouts and report failures. Long-running application work should not block the UI event loop. Future application-level background tasks should have explicit owners and shutdown policies; common lifecycle hooks should be added only when a concrete requirement establishes their shape.

## 7. Security considerations

- Bind the server to loopback only.
- Do not expose the backend to the LAN by default.
- Validate API inputs and avoid leaking sensitive implementation details in errors.
- Do not embed secrets in frontend assets or source control.
- Consider cross-origin requests, browser access, and local-origin behaviour explicitly.
- Do not treat an unpredictable port alone as authentication.
- Keep production configuration separate from development configuration.

Applications that handle sensitive data or expose privileged operating-system operations may need additional protections based on their threat model.

## 8. Packaging and platform support

The initial targets are macOS and Linux. Native desktop launch has been exercised from development, installed-wheel, and frozen-artifact environments on both platforms. The source and wheel distributions include the runtime code and package-owned resources. PyInstaller one-directory mode is selected for native application packaging, and `python scripts/package.py` dispatches the proven platform backends. The macOS `.app` and optimized Linux one-directory artifact have both been manually validated outside the repository. Linux compatibility is currently established only for the explicitly tested Ubuntu 26.04 x86-64/glibc 2.43 environment.

Packaging work should establish repeatable conventions for a native entry point, icons and platform resources, a controlled Python runtime and dependency strategy, installed resource resolution, writable user directories, and an uninstall story that distinguishes application files from user data.

Windows is not part of the initial commitment. Support should only be claimed after implementation and testing.

## 9. Testing strategy

The automated suite covers configuration validation, FastAPI construction and routes, frontend asset serving, local server startup/readiness/shutdown, malformed health responses, backend-thread supervision logic, preservation of primary exceptions during cleanup, and initialization transformations and validation.

The automated tests do not launch a native PyWebView window. They cannot prove that the GUI backend supports the monitor's cross-thread window-destruction call on a given operating system.

Platform smoke testing should cover native window creation and frontend loading, frontend-to-backend API communication, clean shutdown after window close, and immediate relaunch. Backend failure supervision should be exercised only where it can be done safely in a controlled development setup.

## 10. Future applications and extensibility

Bedrock should remain useful for applications with different workloads. One anticipated use is a graphics-intensive application with a JavaScript frontend and a C++ engine compiled to WebAssembly. This informs the architecture: the frontend can work independently of Python, FastAPI is not part of a real-time rendering loop, and the backend/frontend boundary remains technology-neutral.

This is a compatibility consideration, not a commitment to include game-engine code, WebGL, WebAssembly, Emscripten, or C++ in Bedrock.

## 11. Template philosophy

Bedrock is maintained as a GitHub template repository, not a separately installed framework package. Developers create a repository from the template and adapt its application identity, frontend, backend routes, and domain logic.

This favours transparency, adaptability, and low ceremony. If multiple applications eventually need coordinated shared fixes, the project can reconsider extracting a versioned package. That decision should be driven by actual reuse.

## 12. Remaining work

1. Repeat native desktop integration checks after later lifecycle or packaged-artifact changes.
2. Address platform-specific issues revealed by those checks.
3. Establish repeatable packaging for each supported platform.
4. Document how to instantiate, customize, and distribute derived applications.
5. Validate the abstractions by building a second, meaningfully different application.

**Guiding idea:** Bedrock should be the dependable substrate beneath an application, not a framework that dictates what the application must become.
