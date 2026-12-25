# Bedrock

**A solid foundation for building desktop applications.**

Bedrock is a GitHub project template for cross-platform desktop applications built with:

- **PyWebView** for the native desktop window.
- **FastAPI + Uvicorn** for the required local backend.
- **HTML, CSS, and JavaScript** for the frontend.

The template owns the recurring application infrastructure. Each application owns its domain logic, API routes, interface, and data model.

> This repository is an early scaffold. Browser and native desktop launch have been verified on Linux and macOS. Python source and wheel distributions are implemented and validated, including manual clean-install smoke tests of the installed wheel on both platforms. The installed `bedrock` executable has launched its native window on both platforms; Linux native launch requires the host GTK/WebKitGTK prerequisites and the `pywebview[gtk]` extra. Native application packaging remains outstanding.

## Project layout

~~~text
.
├── .bedrock/
│   └── metadata.toml   # Bedrock template provenance and metadata schema
├── src/bedrock/
│   ├── backend/        # FastAPI application factory
│   ├── desktop/        # PyWebView launcher and local server lifecycle
│   ├── resources/
│   │   ├── frontend/   # Read-only frontend assets
│   │   └── identity.toml
│   ├── config.py       # Operational runtime settings
│   ├── identity.py     # Authoritative application identity
│   └── paths.py        # Per-user OS-aware writable directories
├── scripts/
│   └── initialize.py
├── tests/
├── ARCHITECTURE.md
└── pyproject.toml
~~~

## Development setup

Python 3.11 or later is required.

Create a virtual environment:

~~~bash
python -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
~~~

### Ubuntu: GTK system dependencies

For the GTK-based PyWebView backend, install the following system packages before installing the Python GTK extra:

~~~bash
sudo apt update
sudo apt install \
  gobject-introspection \
  libgirepository-2.0-dev \
  gir1.2-girepository-3.0 \
  libcairo2-dev \
  libgirepository1.0-dev
~~~

Then install Bedrock's development dependencies and the PyWebView GTK extra into the active virtual environment:

~~~bash
python -m pip install -e ".[dev]" "pywebview[gtk]"
~~~

**Note:** This package list records the dependencies needed to get a working GTK launch in the Ubuntu environment used to validate this scaffold. In particular, the GTK extra currently selects PyGObject 3.50.0; the libgirepository1.0-dev package supplies the legacy GObject Introspection headers needed to build that version in this environment. Other Ubuntu releases and Linux distributions may require different package names or dependencies.

For other Linux distributions, PyWebView's GTK/WebKitGTK system dependencies vary; consult the [PyWebView installation guide](https://pywebview.flowrl.com/guide/installation.html).

## GitHub Codespaces

The repository includes a Dev Container configuration for a reproducible Linux development environment in GitHub Codespaces.

To use it, open the repository on GitHub, choose **Code → Codespaces → Create codespace on main**, and wait for the environment setup to finish. The configuration installs Python 3.14, the GTK/WebKitGTK development dependencies, creates a repository-local `.venv`, and installs Bedrock with its development dependencies and PyWebView's GTK extra.

The Codespace is intended for editing, automated tests, initializer testing in disposable projects, and Linux packaging investigation. Run the automated suite from the repository root:

~~~bash
.venv/bin/python -m pytest -v
~~~

A Codespace is a Linux cloud environment. It does not provide a macOS build environment, and a configured GTK backend does not by itself validate native window behaviour in a visible desktop session. Continue to use local Linux and macOS machines for the native desktop smoke tests described in [docs/desktop-smoke-test.md](docs/desktop-smoke-test.md).

Codespaces consumes GitHub compute and storage allowances. Stop the Codespace when finished, and delete it when it is no longer needed.

## Run the backend in a browser

From the repository root:

~~~bash
uvicorn bedrock.backend.app:app --host 127.0.0.1 --port 8765 --reload
~~~

Then open http://127.0.0.1:8765/. The server binds to loopback, not the LAN.

## Run the desktop application

After installing the project in the virtual environment:

~~~bash
bedrock
~~~

The launcher binds a socket to an available loopback port, starts Uvicorn in a background thread, verifies application readiness through the health endpoint, and then starts the PyWebView GUI loop on the main thread.

To inspect the per-user directories resolved for the current environment without launching the GUI or creating those directories, run:

~~~bash
bedrock --show-paths
~~~

The command prints the configuration, data, cache, and log directories, along with the expected `application.log` file path. Application name and identifier come from the packaged identity resource at `src/<package>/resources/identity.toml`.

While the window is open, a monitor watches for unexpected backend-thread termination and requests that the window close if the backend exits. Closing the window signals the monitor to stop, after which the launcher shuts down the backend. Shutdown is bounded and failures are reported rather than silently treated as successful cleanup.

Each LocalServer instance is single-use. If startup or GUI execution fails, the launcher attempts backend cleanup while preserving the original exception if cleanup also fails.

## Desktop integration checks

The automated test suite does not launch a native window. After changing the desktop lifecycle, run the manual checks on each supported operating system using the checklist in [docs/desktop-smoke-test.md](docs/desktop-smoke-test.md).

Verify native launch, frontend/API communication, normal window-close cleanup, and immediate relaunch. The backend monitor's unit test does not prove that cross-thread window destruction works with every platform GUI backend.

The installed-wheel smoke test has also been completed manually on Linux and macOS from clean virtual environments outside the checkout. The installed console executable, backend, frontend resources, per-user writable paths, shutdown, and native PyWebView window were verified on both platforms. Linux required the `pywebview[gtk]` extra in the clean environment in addition to the documented host prerequisites.

## Identity and configuration

The established application identity is stored in the package resource at `src/<package>/resources/identity.toml`. It records the display name, stable application ID, description, Python import package, Python distribution name, and console executable. The runtime reads identity through Python resource APIs; identity is not overridden through environment variables.

The one-time `bedrock-init.toml` file is used immediately after creating a repository from the template. Edit it, inspect the proposed changes, then initialize:

~~~bash
python scripts/initialize.py --dry-run
python scripts/initialize.py
~~~

Successful initialization renames the Python package, updates imports and Python distribution metadata, writes the established identity, validates the resulting project, and removes `bedrock-init.toml`. Before making changes, the initializer also verifies that the package declared by the template identity matches the package directory that contains that identity resource. The `.bedrock-initialized` marker prevents accidental repeat initialization. The initializer does not rewrite application prose or the `BEDROCK_` operational environment-variable namespace.

Operational runtime configuration is supplied through environment variables:

| Variable | Default | Purpose |
|---|---:|---|
| BEDROCK_DEBUG | false | Enable debug logging and webview debugging |
| BEDROCK_WINDOW_WIDTH | 1280 | Initial window width |
| BEDROCK_WINDOW_HEIGHT | 800 | Initial window height |
| BEDROCK_STARTUP_TIMEOUT | 10 | Backend readiness timeout in seconds |
| BEDROCK_SHUTDOWN_TIMEOUT | 5 | Backend shutdown timeout in seconds |

Writable user directories are resolved with platformdirs; the application does not write user data into its installation directory. AppPaths exposes configuration, data, cache, and log locations.

## Versioning

Two versions have different responsibilities:

- `[project].version` in `pyproject.toml` is the version of the application being developed. It starts at `0.1.0` and is maintained by that application.
- `[bedrock].version` in `.bedrock/metadata.toml` records the Bedrock template baseline from which the repository was created. The initial baseline is `0.1.0`.

The separate `metadata_schema_version` identifies the format of `.bedrock/metadata.toml`; it is not the application or template version. These values provide provenance and a foundation for a future update mechanism. They do not currently automate updates.

Use semantic versioning for the Bedrock template baseline. Increment the metadata schema version only when the structure or interpretation of the metadata file changes incompatibly.

## Tests

~~~bash
python -m pytest -v
~~~

Tests exercise configuration validation, package-resource lookup, FastAPI construction, the health and identity endpoints, frontend asset serving outside the repository layout, local server startup/readiness/shutdown, malformed health responses, backend-monitor decision logic, cleanup error handling, and initializer behaviour. They do not launch a native window.

## Build and inspect the Python distribution

Build the source distribution and wheel in an isolated build environment:

~~~bash
python -m build
~~~

The artifacts are written to `dist/`. At this stage, this validates the ordinary Python
distribution only; it does not produce or validate a native desktop application bundle.

The source distribution intentionally includes the runtime package and resources, project
metadata, README, license, and automated tests. Repository-only tooling, CI configuration,
documentation, development environments, caches, and prior build output are excluded.

The automated suite also installs the built wheel into a fresh virtual environment outside
the checkout, runs the installed console entry point and backend from an unrelated working
directory, and verifies that writable locations remain user-scoped.

On Linux, a separately installed native desktop still requires the GTK/WebKitGTK system
prerequisites and the PyWebView GTK extra documented above. These are host-platform
requirements; they are not supplied by the ordinary Python wheel. On macOS, PyWebView uses
the operating system's Cocoa/WebKit support.

To manually validate an installed wheel, create a virtual environment outside the checkout,
install the built wheel, and launch from another working directory:

~~~bash
python -m venv /path/to/bedrock-stage3-venv
/path/to/bedrock-stage3-venv/bin/python -m pip install dist/*.whl
cd /path/outside/the/checkout
/path/to/bedrock-stage3-venv/bin/bedrock
~~~

On Linux, install `pywebview[gtk]` and the documented GTK/WebKitGTK system prerequisites in
that environment before native launch.

## Package the native application

PyInstaller is the selected native freeze backend. Install its build-time optional dependency
along with the platform-specific native prerequisites:

~~~bash
python -m pip install -e ".[packaging]"
~~~

The common workflow selects macOS or Linux from the current operating system:

~~~bash
python scripts/package.py
~~~

Inspect and validate the current platform's build plan without creating an artifact:

~~~bash
python scripts/package.py --dry-run
~~~

Select the other platform explicitly for cross-platform plan inspection:

~~~bash
python scripts/package.py --platform macos --dry-run
python scripts/package.py --platform linux --dry-run
~~~

An actual build must run on its target operating system. Outputs are predictable:

- macOS: `dist/macos/<application name>.app`
- Linux: `dist/linux/<executable>/`

On macOS, optionally provide an application-specific `.icns`:

~~~bash
python scripts/package.py --icon path/to/application.icns
~~~

On Linux, optionally create a versioned ZIP as well as the one-directory artifact:

~~~bash
python scripts/package.py --archive
~~~

The common command reads the established application name, stable identifier, version,
description, package, and console entry point. Application dependencies continue to come
from `pyproject.toml`; static assets continue to come from
`src/<package>/resources/`, so initialized applications do not need to edit generic
packaging scripts.

### macOS details

The macOS build is local and ad-hoc signed by PyInstaller; signing and notarization for
external distribution are intentionally deferred. The macOS proof artifact has been
manually validated on Apple hardware from outside the checkout, including native launch,
frontend/backend behaviour, per-user paths, logs, and normal shutdown.

### Linux details

Install the PyWebView GTK backend in the build environment:

~~~bash
python -m pip install -e ".[packaging]" "pywebview[gtk]"
~~~

The build host must also provide GTK 3 and WebKit2 4.1 through the system package manager,
along with the development prerequisites documented above. Inspect the plan on any platform:

~~~bash
python scripts/package.py --platform linux --dry-run
~~~

With `--archive`, Linux produces:

- `dist/linux/<executable>/`
- `dist/linux/<executable>-<version>-linux-<architecture>.zip`

The common build checks PyGObject, GTK 3, and WebKit2 4.1, verifies packaged identity and
frontend resources, and runs the frozen `--show-paths` command from an unrelated temporary
directory. The artifact is not a universal Linux binary: native-library compatibility still
depends on the target distribution and libc version. WebKit2 and its runtime resources remain
a host prerequisite and are not treated as bundled merely because the Python freeze succeeds.

The proof has been built and smoke-tested on Ubuntu 26.04, x86-64, glibc 2.43 with
PyGObject 3.50.0, GTK 3.24, and WebKit2 2.52. The native smoke checklist was completed
against the copied artifact on that environment.

The end user does not need a separate Python interpreter or a separate `pywebview[gtk]`
installation for the frozen application. PyInstaller collects the Python interpreter,
PyWebView, PyGObject, GTK bindings, and package-owned resources into the one-directory
bundle. However, Linux WebKitGTK is not bundled: the target host must provide GTK 3,
WebKit2 4.1, their introspection typelibs, and their transitive runtime libraries.

On Ubuntu 26.04, the relevant runtime packages are:

~~~bash
sudo apt install \
  libgtk-3-0t64 \
  gir1.2-gtk-3.0 \
  libwebkit2gtk-4.1-0 \
  gir1.2-webkit2-4.1
~~~

Package names differ across Ubuntu releases and other distributions. The package manager
normally installs WebKitGTK's GStreamer, rendering, sandbox, font, and networking
dependencies. A build machine must additionally have `pywebview[gtk]` and the development
prerequisites listed above, but these requirements are split from the target-machine
runtime prerequisites.

PyInstaller's GTK hook normally collects every icon theme and GTK theme installed on the
build host. That made the first proof unexpectedly large. Bedrock limits the Linux proof to
the standard Adwaita icon/theme resources, reducing the current build from approximately
396 MB uncompressed / 196 MB zipped to approximately 133 MB / 52 MB. Further size
optimization must be validated against a clean target because GUI resource omissions can
cause runtime failures.

The build is tied to the Linux/glibc generation on which it was produced. Test it on the
same or a newer compatible Linux baseline, not as a universal binary for older
distributions. A clean environment with no Bedrock checkout or Python virtual environment
still needs the native GTK/WebKitGTK runtime packages above.

The optimized artifact's native window, frontend/backend communication, normal shutdown,
immediate relaunch, and per-user log/path behavior passed the manual smoke test. The macOS
`.app` bundle was approximately 39 MB when measured by the project owner.

For either platform, run the complete checklist in
[docs/desktop-smoke-test.md](docs/desktop-smoke-test.md) after copying the artifact outside
the checkout. Confirm that no development virtual environment or checkout is available
during the test.

## Customizing the template

1. Edit `bedrock-init.toml` and run the initializer as described above. The input file is removed after successful initialization.
2. Replace the starter frontend in `src/<package>/resources/frontend/`.
3. Add application routes and services to the backend.
4. Add application-specific settings without coupling them to Bedrock infrastructure.
5. Add tests for the application's behaviour.
6. Update the application version in `pyproject.toml` as releases are made.
7. Update packaging metadata and platform resources when the packaging approach is established.

See [ARCHITECTURE.md](ARCHITECTURE.md) for the runtime model and design boundaries.
