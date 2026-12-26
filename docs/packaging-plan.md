# Packaging Plan and Requirements

> **Status:** Stages 0–7 complete; Stage 8 Linux validation complete in Resume Builder, macOS unexercised
> **Last updated:** 2026-12-25
> **Scope:** Native application distribution for applications created from the Bedrock template

## 1. Purpose

Bedrock's packaging work is intended to establish a reusable, low-friction path for turning an application created from the template into an installable desktop application on macOS and Linux.

The objective is not merely to package the Bedrock example. The objective is to make packaging a standard capability inherited by **every application created from Bedrock**.

A developer should be able to create an application from the template, implement its functionality, configure its identity and application-specific resources, and invoke a documented packaging command. In the ordinary case, they should not need to understand or modify the underlying packaging machinery.

Packaging is therefore part of the template's developer experience and architecture, not a one-off release script for this repository.

## 2. Design principle

**Packaging should be inherited, not reinvented.**

Bedrock should own the recurring platform-specific work: preparing the Python application, collecting and locating resources, invoking the packaging backend, and producing predictable distributables.

Each derived application should supply its own identity, presentation assets, application code, and additional dependencies. Application-specific requirements should be expressed through documented configuration and extension points rather than edits to Bedrock's packaging implementation.

The packaging interface should be consistent across supported platforms even where the underlying build tools and output formats differ.

The implementation should remain deliberately small. We should not build a packaging framework, plugin system, or elaborate abstraction before a concrete application requirement demonstrates the need.

## 3. Target platforms and deliverables

The initial platform targets are:

| Platform | Initial distribution target | Status |
|---|---|---|
| macOS | Native `.app` bundle, with a distributable container such as `.dmg` considered | To investigate |
| Linux | AppImage or another suitable portable application format | To investigate |

These are candidate formats, not final commitments. The packaging investigation should compare practical build, runtime, dependency, installation, and distribution characteristics before selecting them.

Builds should initially be performed and validated on their target operating systems unless investigation demonstrates a reliable alternative. Cross-compilation should not be assumed.

Linux distributions differ in their native library and desktop integration conventions. A portable format may not eliminate every host dependency, particularly for GTK and WebKitGTK. The project must document any runtime prerequisites and avoid claiming broader compatibility than has been tested.

Windows is outside the initial support commitment. It should only be advertised as supported after implementation and platform validation.

## 4. Developer-facing packaging contract

The desired ordinary workflow is intentionally small:

1. Create a repository from the Bedrock template.
2. Configure the application's identity and metadata.
3. Implement the application's frontend, backend, and domain functionality.
4. Add application-specific dependencies and resources using the documented conventions.
5. Run one documented Bedrock packaging command for the current platform.
6. Retrieve the resulting distributable from a predictable output directory.

The exact command and configuration format remain open until the packaging technology has been evaluated. A command such as `python -m build_tools.package` is illustrative only, not a prescribed interface.

The packaging command should provide useful diagnostics, fail clearly when prerequisites are missing, and avoid requiring developers to manually assemble platform bundles.

### 4.1 Configuration

Packaging metadata should be declared in one clear, documented location and reused wherever possible. The desired configuration includes:

- Application name and stable identifier.
- Application version.
- Publisher or developer identity where relevant.
- Application description.
- Application icon and other platform-specific presentation assets.
- Optional packaging settings needed for platform integration.

The existing runtime identity already establishes application name and identifier conventions. The packaging design should build on those conventions rather than create competing sources of truth.

The exact relationship between runtime identity and build-time metadata must be decided during implementation. Build-time metadata should not depend on mutable environment settings in ways that make release output ambiguous. The derived application's `[project].version` remains its application version; the Bedrock template baseline version is provenance metadata, not the packaged application's release version.

### 4.2 Application resources

The packaged application must include all resources needed at runtime, including:

- Bedrock runtime code.
- Application backend code and modules.
- Frontend HTML, CSS, JavaScript, and other static assets.
- Application-specific assets such as images, fonts, models, or data files that are intended to ship with the application.
- Required metadata and platform resources.

Resource lookup must work in both development and packaged environments. Runtime code must not assume that the current working directory is the repository root or that resources are writable.

The packaging conventions should distinguish:

- **Bundled resources:** read-only resources shipped with the application.
- **User data:** persistent, writable application data.
- **Configuration:** user- or machine-specific configuration.
- **Cache and logs:** writable runtime locations.

The existing `AppPaths` and platformdirs conventions are the starting point for writable locations. Packaged resources must not be written into the installation bundle.

### 4.3 Dependencies

The packaging process should automatically collect ordinary Python application dependencies from the project's declared dependency configuration.

It must also account for dependencies that are not ordinary Python modules:

- Native shared libraries and frameworks.
- PyWebView's platform-specific GUI backend.
- GTK and WebKitGTK on Linux.
- Operating-system-provided frameworks and services on macOS.
- Dynamically loaded modules or resources that a packaging tool may not discover automatically.

The design should classify dependencies as:

1. Bundled with the application where redistribution and technical constraints permit.
2. Supplied by the packaging/build environment and incorporated into the distributable.
3. Supplied by the target operating system and documented as a runtime prerequisite.
4. Application-specific dependencies requiring an explicit configuration or build hook.

The goal is automatic handling of the common case, not an unrealistic promise that every third-party native dependency can be discovered and bundled without intervention.

### 4.4 Customization and extension

A derived application should be able to customize its own metadata, icons, resources, and dependency handling without modifying Bedrock's packaging implementation.

Where automatic discovery is insufficient, the packaging system should provide documented extension points. These should be narrow and explicit rather than requiring developers to maintain a fork of generic packaging scripts.

Any customization mechanism should be tested against the template workflow so that it remains available to applications created from the repository template. Do not introduce extension machinery speculatively; establish the ordinary path first and add only the hooks that real requirements demand.

## 5. Architectural responsibilities

Packaging and runtime execution have related but distinct responsibilities.

- **Runtime infrastructure** knows how to start and operate an application.
- **Packaging infrastructure** knows how to transform that application into a platform-specific distributable.

Packaging code should not become a runtime dependency of the installed application unless a concrete requirement justifies it.

The packaging machinery must be included in the Bedrock template repository so that a derived application can package itself independently. It must not rely on the original Bedrock repository being present on the developer's machine or on an unpublished local tool installation.

A platform-neutral developer-facing command may dispatch to platform-specific build implementations. The internal directory structure and choice of packaging backend are intentionally undecided.

Bedrock is a GitHub template repository, not a separately distributed framework package. The packaging workflow must therefore be present in each repository created from the template; it cannot depend on a centrally installed Bedrock packaging service.

## 6. Runtime behaviour that packaging must preserve

Packaging must not weaken or bypass the existing runtime design.

A packaged application must continue to:

- Start the local FastAPI/Uvicorn backend and PyWebView desktop window correctly.
- Bind the backend to loopback rather than expose it to the LAN by default.
- Serve the correct frontend resources from the packaged application.
- Use per-user writable configuration, data, cache, and log directories.
- Keep persistent user data separate from installed application files.
- Preserve startup readiness checks, runtime supervision, and bounded shutdown behaviour.
- Report startup and shutdown failures clearly.
- Launch independently of the developer's virtual environment, repository checkout, and current working directory.

The packaged application should not require a separately installed Python interpreter or project virtual environment if the selected distribution format is intended to be self-contained. Any unavoidable host prerequisites must be explicit.

## 7. Build and distribution considerations

The packaging process should be repeatable and should produce identifiable outputs in a predictable location, such as a dedicated `dist/` directory.

The investigation should consider:

- Whether builds must run natively on each target operating system.
- Reproducibility and control of Python and native dependency versions.
- Clean build environments and isolation from developer-machine state.
- Build logs and actionable error reporting.
- Application icons, metadata, and desktop integration.
- macOS code signing and notarization requirements for distribution beyond local testing.
- Linux runtime-library compatibility and desktop integration.
- Whether a single portable Linux format is sufficient initially or whether a package-manager format should follow.
- Versioning and release artifact naming.
- Uninstall behaviour and the separation of installed files from persistent user data.

Signing, notarization, automatic updates, and polished installer experiences are not prerequisites for the first proof of concept. They should be considered in the longer-term distribution plan.

## 8. Selected tooling and evaluation criteria

**PyInstaller one-directory mode is selected** as the native freeze backend for the macOS and Linux proof-of-concept stages. The Stage 4 evaluation and decision below records the comparison with Briefcase, the supporting Linux spike evidence, and the remaining platform-specific risks.

The selection is a decision about the native proof stages. Stage 5 validated the macOS application bundle, and Stage 6 independently validated the Linux artifact and its GTK/WebKitGTK prerequisite boundary on the explicitly recorded host environment.

The evaluation considered the developer experience and runtime requirements above, rather than the ease of packaging the current example alone. The criteria were:

- Compatibility with PyWebView and the chosen GUI backend on each platform.
- Reliable inclusion and resolution of frontend and application resources.
- Handling of Python dependencies and dynamically loaded modules.
- Handling and disclosure of native dependencies.
- Ability to produce the desired platform artifacts.
- Suitability for automation and repeatable builds.
- Ease of customization by derived applications.
- Maintenance burden and quality of documentation.

A proof of concept should be built before committing to a packaging architecture. Avoid selecting a tool solely because it produces a successful build on the development machine; installed-artifact behaviour and the repeatability of the derived-app workflow are the deciding criteria.

## 9. Validation strategy

### 9.1 First proof of concept

Use the current minimal Bedrock application as the first packaging target. Do not add unrelated application functionality merely to make the packaging experiment interesting.

For each platform, verify that the packaged artifact:

1. Can be installed or extracted using the intended user workflow.
2. Launches without a development environment or repository checkout.
3. Opens the native application window.
4. Loads the packaged frontend correctly.
5. Communicates with the local backend.
6. Resolves and creates the expected per-user writable directories.
7. Writes logs to the expected location.
8. Shuts down cleanly when the window closes.
9. Can be launched again after a normal shutdown.
10. Does not depend on the build machine's current working directory or incidental files.

Test from a clean environment where practical, rather than relying only on the machine used to build the artifact.

### 9.2 Template reusability test

A successful build of the minimal example is necessary but not sufficient.

Before treating the packaging system as a reusable Bedrock capability, validate it against a second, meaningfully different application created from the template. That application should introduce some additional Python dependencies, extra static assets, and application-specific configuration.

The second application should be packageable through the same documented workflow without modifying Bedrock's generic packaging implementation. Any exceptional requirements should be handled through the documented extension mechanism.

### 9.3 Ongoing regression checks

Packaging validation should eventually become part of a repeatable release or CI workflow where practical. Native GUI and operating-system integration checks may still require platform-specific runners or manual smoke tests.

Build success alone is not proof of a functioning distributable. Installed-artifact runtime testing is required.

## 10. Non-goals for the initial packaging stage

The first packaging milestone is not intended to solve every distribution concern. The following are deferred unless the proof of concept demonstrates that they are immediately necessary:

- Automatic application updates.
- A universal installer or package manager.
- Windows support.
- Code signing and notarization as a prerequisite for local proof-of-concept builds.
- A plugin system for arbitrary packaging transformations.
- Guaranteed automatic bundling of every possible native dependency.
- A separately distributed Bedrock packaging framework.

These can be revisited when actual application and distribution requirements justify them.

## 11. Source-level packaging readiness audit

A source-level audit of the repository's pre-Stage-1 main branch was completed on 2026-12-24. This was a review of repository structure, source, configuration, and documentation. It did **not** build a wheel, install an artifact, build a native bundle, or test an installed application. The findings below record the original audit evidence and the implementation response; they are not claims of successful packaging validation.

### 11.1 Overall assessment

The runtime foundation is a reasonable starting point, and the existing separation between the launcher, backend, frontend, identity, and writable application paths should be preserved. The repository was **not ready for native packaging** because runtime resource discovery assumed the source-checkout layout. Stage 1 addresses that boundary before native tooling is selected.

The first implementation objective is to make the application independent of the repository's directory structure. Selecting a native packaging backend before that boundary is corrected would risk hiding source-layout assumptions inside tool-specific configuration.

### 11.2 Findings and implications

| Area | Audit observation | Consequence / required response |
|---|---|---|
| Resource discovery | identity.py derives the repository root from the source file location and reads .bedrock/identity.toml. | This is a source-checkout assumption. Runtime identity must be available through a resource strategy that also works from an installed package or frozen bundle. |
| Frontend assets | backend/app.py derives the repository root and serves the top-level frontend/ directory. | The frontend is not currently defined as package data. It must be included and resolved independently of the checkout and current working directory. |
| Bedrock metadata | .bedrock/metadata.toml lives outside the Python package. | Decide whether it is build-time provenance only or a runtime resource. Do not bundle it merely because it exists; include it only if the installed application needs it. |
| Python distribution | The project uses setuptools with a src/ layout, but has no explicit package-data configuration for the frontend or identity resource. | A successful wheel build alone would not prove the wheel contains the complete application. Define package data and inspect the resulting artifact. |
| Dependencies | Runtime dependencies include FastAPI, platformdirs, PyWebView, and Uvicorn. Linux GTK support is installed separately in the documented development workflow. | Separate cross-platform Python dependencies from platform-specific GUI backends and native system prerequisites. Do not impose GTK dependencies on macOS. |
| Writable paths | AppPaths already uses platformdirs for configuration, data, cache, and logs. | Preserve this model. Installed resources are read-only; runtime writes must remain in per-user writable locations. |
| Native integration | macOS and Linux GUI dependencies differ; Linux GTK/WebKitGTK availability is a particular portability concern. | A Python wheel or successful frozen build is not proof of a working desktop application. Validate native launch and runtime behaviour on each target OS. |
| Testing | Existing tests cover backend, frontend serving, lifecycle, and initialization, but do not inspect built artifacts or launch a packaged native application. | Add artifact-content and clean-install checks before native GUI packaging tests. Add platform smoke tests as a separate validation layer. |

### 11.3 Architectural direction

The audit points to a small number of constraints for the implementation:

- Runtime code must not calculate the repository root in order to locate resources.
- Resources required at runtime must have one authoritative, package-accessible location.
- Prefer Python resource APIs, such as importlib.resources, where they fit the selected distribution and bundling approach.
- The source-development path and installed-application path should use the same resource lookup interface.
- Keep build-time/template provenance separate from runtime identity unless a demonstrated runtime requirement says otherwise.
- Keep bundled resources read-only and keep configuration, persistent data, cache, and logs under AppPaths.
- Do not select a native bundler until the resource boundary and ordinary Python distribution have been demonstrated independently.

The exact resource directory layout is intentionally left for the first implementation design. The important requirement is that the runtime sees a stable resource interface, not whether a particular directory name is chosen.

### 11.4 Scope protection

This work does not call for a redesign of Bedrock's runtime. Preserve the FastAPI/Uvicorn architecture, loopback-only binding, LocalServer lifecycle, startup/readiness/shutdown behaviour, identity model, initializer, and platformdirs abstraction unless a packaging test demonstrates a specific incompatibility.

The immediate problem is deployability and resource location, not the runtime architecture.

## 12. Development roadmap and risk gates

Execute these stages in order. Each stage should be a small, reviewable change with its own tests. Do not begin the next stage until its exit criteria are met. If a stage exposes an architectural issue, stop and resolve it there rather than compensating for it in a later packaging script.

### Stage 0 — Establish the baseline and acceptance criteria

**Purpose:** Make the current behaviour measurable before changing resource handling.

**Work:**
- Run the existing test suite and lint/format checks on the current baseline.
- Run the existing native desktop smoke checklist on macOS and Linux where available; record any pre-existing failures separately from packaging work.
- Record the current runtime identity values, frontend behaviour, and AppPaths locations in test expectations.
- Keep a known-good commit or branch reference for comparison.

**Exit gate:**
- Existing automated checks are green, or known failures are documented and explicitly excluded from this work.
- The current development launch path is understood on each platform we intend to validate.

**Risk control:** No production code changes in this stage. This prevents pre-existing lifecycle or GUI issues from being misattributed to packaging.

**Baseline recorded 2026-12-24:** Commit `8ea157f2352df471fe090d939019535b3682c7c33c7189290d7e2fae9f7f9447` passed 46 automated tests, Ruff lint, and formatting checks on Python 3.14.4. The maintainer reported passing native smoke tests on the Linux development environment and an Apple M5 macOS 27.2.1 system.

### Stage 1 — Define and implement the runtime resource boundary

**First implementation priority**

**Purpose:** Remove source-checkout and current-working-directory assumptions before introducing a packaging tool.

**Work:**
1. Decide which files are runtime resources and which are repository/build metadata.
2. Establish a package-accessible resource layout for runtime identity and frontend assets. Include application-specific static assets through the same convention.
3. Replace repository-root path arithmetic in runtime resource lookup with a small, explicit resource-access interface. Evaluate importlib.resources and verify compatibility with the eventual bundling candidates.
4. Ensure both development and installed execution resolve resources through that same interface.
5. Keep resources read-only. Continue to resolve writable configuration, data, cache, and log paths through AppPaths.
6. Update the initializer so a newly generated application receives the correct package resource structure and identity. Preserve its validation, rollback, and repeat-initialization protections.
7. Update architecture and developer documentation to describe the new boundary.

**Tests:**
- Runtime identity loads from the authoritative packaged resource.
- Frontend HTML, CSS, and JavaScript are found and served.
- Resource lookup is unaffected by changing the process working directory.
- Resource lookup does not depend on a source repository root.
- Initializer creates the expected resource structure in a disposable derived project.
- Existing lifecycle, API, and initializer tests remain green.

**Exit gate:**
- The existing source-development workflow still works.
- Resource lookup is covered by tests and no longer relies on the repository root.
- A disposable initialized application has the same resource conventions as the template.

**Risk control:** Keep this change limited to resource location and initializer integration. Do not add a bundler, native dependencies, or packaging command yet. If the resource API proves incompatible with a candidate bundler, record the evidence and adjust the abstraction before proceeding.

Stage 1 establishes `src/<package>/resources/` as the package-owned resource root. Runtime identity and frontend assets use the same `importlib.resources`-based interface, `.bedrock/metadata.toml` remains template provenance rather than a runtime resource, and writable locations remain under `AppPaths`. The resource boundary is implemented and validated.

Stage 1 native smoke tests were independently verified by the project owner on Linux and macOS after the resource-boundary review follow-up. Stage 2 follows that validated boundary.

### Stage 2 — Make the Python distribution complete

**Purpose:** Establish a correct, inspectable Python build artifact independently of native desktop packaging.

**Work:**
1. Add explicit setuptools package-data configuration for the resources established in Stage 1.
2. Confirm package discovery includes the initialized application package and required subpackages.
3. Review build-system and project metadata for clean, isolated builds.
4. Build source and wheel distributions using standard Python build tooling.
5. Inspect the wheel contents directly; verify that runtime code, identity, frontend assets, and other required resources are present, and that repository-only files are not accidentally treated as runtime resources.
6. Add automated tests that fail if required resources are omitted from the built artifact.

**Tests:**
- Build succeeds in an isolated environment.
- Wheel contents match an explicit expected-resource manifest or equivalent assertions.
- The wheel contains the console entry point and all required Python modules.
- Build output does not depend on an already-populated local virtual environment.

**Exit gate:**
- The wheel is complete and its contents are verified automatically.
- No native bundler is needed to demonstrate the result.

**Risk control:** Keep this as a standard Python packaging task. Do not try to solve native app bundles, AppImage, GTK, code signing, or installer concerns here.

Stage 2 adds rename-safe package-data configuration, an isolated sdist-and-wheel build, and automated artifact inspection. Validation confirms the template wheel and sdist contain the runtime package, identity, frontend assets, and console entry point; repository-only files are excluded from the wheel. A disposable initialized application also builds with its renamed package and an added nested resource.

### Stage 3 — Validate a clean installed Python application

**Purpose:** Prove that the built distribution works after installation and outside the repository.

**Work:**
1. Create a fresh virtual environment in a location outside the checkout.
2. Install the built wheel into that environment.
3. Run resource and backend tests against the installed package, not the source tree.
4. Launch the console entry point from a working directory outside the repository where the platform permits a GUI session.
5. Verify that writable paths are user-scoped and are not created under site-packages or the checkout.
6. Document native prerequisites that are still supplied by the host OS at this stage.

**Tests:**
- Installed package imports and resolves resources with the checkout unavailable or renamed.
- Backend serves the packaged frontend and reports the correct application identity.
- The application does not rely on the developer's editable install or virtual-environment activation.
- Writes go to the expected per-user directories.

**Exit gate:**
- Clean installation and non-GUI runtime/resource tests pass.
- A native launch attempt is successful where the test host supports it, or any remaining GUI limitation is clearly isolated to native integration.

**Risk control:** This is the decisive checkpoint for the Python distribution. Do not proceed to native bundling while the wheel still relies on files from the repository.

Stage 3 automation builds and installs the wheel into a fresh external virtual environment, verifies the installed console entry point, exercises the installed backend and frontend from an unrelated working directory, and confirms all writable paths remain under isolated user locations.

**Manual installed-wheel validation completed 2026-12-24:** The project owner repeated the clean-install smoke test on Linux and macOS. On both platforms, the wheel was installed into an external virtual environment and exercised from outside the checkout; the installed executable, backend health endpoint, frontend and static assets, per-user writable directories, clean shutdown, immediate relaunch, and native PyWebView window all behaved as expected. The Linux host already had the documented GTK/WebKitGTK system prerequisites; the clean virtual environment additionally required `pywebview[gtk]` before the native launch succeeded. macOS used its host Cocoa/WebKit support. Stage 3's installed Python distribution and resource/runtime exit criteria are met; native bundle creation remains the work of later stages.

### Stage 4 — Evaluate and select the native packaging backend

**Purpose:** Choose tooling based on demonstrated requirements, not familiarity or a single successful build.

**Work:**
- Compare at least PyInstaller and Briefcase against the completed resource and wheel model.
- Evaluate PyWebView compatibility, dynamic imports, resource lookup, native dependency handling, macOS integration, Linux GTK/WebKitGTK handling, output formats, build automation, diagnostics, and customization by derived applications.
- Build a very small technical spike only where documentation or dependency inspection cannot answer a material question.
- Record the chosen tool, rejected alternatives, platform-specific limitations, and reasons in this plan.

**Exit gate:**
- A written decision explains why the selected approach is the lowest-risk fit for Bedrock's macOS and Linux targets.
- The decision does not assume that a successful Python build proves native GUI compatibility.
- Any platform-specific backend differences are explicit.

**Risk control:** Keep tool evaluation time-boxed. Avoid introducing a generic plugin/extension framework or maintaining multiple production backends without a demonstrated need.

#### Stage 4 evaluation and decision

| Criterion | PyInstaller | Briefcase |
|---|---|---|
| Controlled Python runtime and Python dependencies | Bundles the active Python interpreter and discovered dependencies. Builds must run natively on each target OS. | Creates platform applications and install environments, with substantial native-platform workflow support. |
| Package-owned resources | Supports explicit data collection and `collect_data_files`; the current Bedrock package resource layout can be collected without source-root assumptions. | Copies configured sources/resources into generated app templates. Configuration is more extensive and must identify the application and platform layouts. |
| PyWebView support evidence | PyWebView's freezing guide recommends PyInstaller for Windows/Linux. PyWebView supplies a PyInstaller hook, and the observed Linux build executed PyInstaller's PyWebView, GTK/GI, Uvicorn, and Pydantic hooks. | Generic Python packaging is supported, but no equivalent Bedrock/PyWebView-specific freeze path or direct WebKit2 AppImage support is established. |
| macOS output | Supports windowed `.app` bundles, bundle identifiers, architectures, icons, code signing, and entitlements. It does not create a DMG by itself. PyWebView's own guide recommends py2app for macOS, so the `.app` path requires Stage 5 proof. | Produces `.app` bundles and can package DMG/ZIP/PKG artifacts with signing and notarization workflow. This is its strongest fit for Bedrock. |
| Linux output | Produces a one-directory or one-file native bundle. It does not create an AppImage, `.deb`, or desktop integration by itself. System GTK/WebKitGTK libraries remain host prerequisites unless explicitly collected and proven portable. | AppImage support is best-effort and explicitly unsupported for WebKit2, a direct blocker for Bedrock's PyWebView GTK backend. Flatpak and native system packages are viable candidates but introduce sandbox/runtime or per-distribution target matrices. |
| Derived-application fit | A small generated entry script/spec can read the established identity and Python package coordinates. Package-name-independent resource collection is possible. | Requires additional `tool.briefcase` configuration, including bundle metadata, app keys, sources, and platform sections. A normal Briefcase app also expects a module entry convention not currently established by Bedrock. |
| Distribution finishing | Focused on freezing; signing/notarization and installer/container formats require additional commands or tooling. | Stronger integrated package/signing workflow, especially for macOS and Linux system packages. |

**Decision:** **PyInstaller one-directory mode** was selected as Bedrock's native freeze backend for Stages 5 and 6. One-directory mode is preferred over one-file mode because it avoids boot-time extraction, is easier to inspect and diagnose, and avoids leaving temporary extraction directories after crashes or forced termination. Stage 5 proved the macOS `.app` path, and Stage 6 independently proved a Linux one-directory artifact while documenting the exact GTK/WebKitGTK host prerequisite boundary. A zipped one-directory Linux artifact is the tested first distribution candidate; a portable format such as AppImage is not assumed.

PyInstaller is not selected because documentation alone proves the full application. It is selected because it is the smallest fit for Bedrock's proven wheel/resource model and received direct Linux spike evidence: PyInstaller 6.22.3 froze the Bedrock launcher, ran the frozen `--show-paths` command outside the checkout, resolved isolated `AppPaths`, and included the packaged identity plus all frontend assets. The spike did not launch a native PyWebView window and therefore does not establish GTK/WebKitGTK runtime portability or macOS compatibility. It also revealed that recursive resource collection could include generated `__pycache__` bytecode when present; setuptools package-data exclusions now prevent `.pyc` and `.pyo` files from entering future distributions.

Briefcase is not selected as the primary application builder. Its direct AppImage backend is incompatible with WebKit2 and is strongly discouraged for GUI apps. Its macOS workflow is attractive, and Flatpak/system packages may be viable later, but adopting them now would add a parallel application model and configuration surface before Bedrock has proven the simpler frozen runtime. Briefcase's external-application packaging mode remains an optional follow-on candidate if PyInstaller artifacts later need DMG/signing or Linux system-package wrapping; that is not part of the Stage 5/6 core backend.

Stage 4 sources:

- [PyInstaller operating model](https://pyinstaller.org/en/stable/operating-mode.html)
- [PyInstaller data and binary collection](https://pyinstaller.org/en/stable/spec-files.html)
- [PyInstaller runtime resource paths](https://pyinstaller.org/en/stable/runtime-information.html)
- [PyInstaller build and platform options](https://pyinstaller.org/en/stable/usage.html)
- [PyWebView freezing guidance](https://pywebview.flowrl.com/guide/freezing.html)
- [PyWebView platform installation requirements](https://pywebview.flowrl.com/guide/installation.html)
- [Briefcase project configuration](https://briefcase.beeware.org/en/stable/reference/configuration/)
- [Briefcase macOS formats](https://briefcase.beeware.org/en/stable/reference/platforms/macOS/)
- [Briefcase AppImage limitations](https://briefcase.beeware.org/en/stable/reference/platforms/linux/appimage/)
- [Briefcase Flatpak](https://briefcase.beeware.org/en/stable/reference/platforms/linux/flatpak/)
- [Briefcase Linux system packages](https://briefcase.beeware.org/en/stable/reference/platforms/linux/system/)
- [Briefcase external application packaging](https://briefcase.beeware.org/en/stable/how-to/building/external-apps/)

### Stage 5 — Prove native packaging on macOS

**Purpose:** Produce and validate the first native desktop artifact on one target platform.

**Work:**
- Build the minimal Bedrock application on macOS using the selected backend.
- Produce a native .app bundle; assess a .dmg only after the application bundle itself works.
- Configure application identity, bundle identifier, icon, and required native metadata from the established application identity.
- Verify resource lookup and the Python runtime are contained or otherwise available as intended.
- Test launch from Finder and from a path unrelated to the source checkout.
- Record signing/notarization implications, but do not make them a prerequisite for the first local proof of concept.

**Exit gate:**
- The app launches on a clean macOS test account or equivalent clean environment.
- The native window loads the frontend, communicates with FastAPI, uses the expected writable paths, logs correctly, and shuts down cleanly.
- Relaunch works and no checkout or development virtual environment is required.

**Risk control:** Keep the first artifact local and unsigned if necessary. Defer installer polish and distribution signing until basic runtime behaviour is proven.

Stage 5 implementation adds a small macOS-only PyInstaller build script driven by the established package identity and project version. It generates a one-directory windowed `.app` specification with identity, bundle identifier, description, version, optional `.icns`, and package-owned resources, then writes to `dist/macos/`. Build preparation can be dry-run and tested on any platform; the actual `.app` can only be built and validated on macOS. PyInstaller performs local ad-hoc signing as applicable, while explicit signing, notarization, and DMG creation remain deferred.

**Manual macOS validation completed 2026-12-25:** The project owner built the PyInstaller `.app` on Apple hardware, copied it outside the repository, and launched it without depending on the checkout or development virtual environment. The native window loaded the frontend, communicated with FastAPI, created the expected per-user application-support, cache, and log locations, wrote `application.log` under the expected `~/Library/Logs/Bedrock Example/` path, and shut down successfully. The observed `.app` bundle was approximately 39 MB. Explicit signing, notarization, and DMG creation remain deferred.

### Stage 6 — Prove native packaging on Linux

**Purpose:** Validate Linux independently rather than assuming the macOS result generalizes.

**Work:**
- Build on a defined Linux environment, initially the Ubuntu environment used by the project where practical.
- Validate the selected GTK/WebKitGTK backend and identify which native libraries are bundled versus host prerequisites.
- Produce the candidate portable artifact, such as an AppImage, only if the selected tool supports the required runtime reliably.
- Test on a clean target environment distinct from the build environment.
- Record distribution/version coverage and any host library requirements.

**Exit gate:**
- The artifact launches and behaves correctly on the explicitly named test environment(s).
- Native dependencies and compatibility limits are documented.
- No claim of universal Linux compatibility is made without broader evidence.

**Risk control:** Treat Linux portability as a separate engineering problem. Do not hide missing GTK/WebKitGTK prerequisites behind build-machine state.

Stage 6 adds a Linux-only PyInstaller one-directory build script driven by the established identity and project version. It validates PyGObject, GTK 3, and WebKit2 4.1 before building; verifies identity/frontend resources and the frozen `--show-paths` command; and optionally creates a versioned ZIP. The build plan is testable on other platforms, but the artifact can only be built on Linux.

**Build evidence recorded 2026-12-25:** The proof built successfully on Ubuntu 26.04, x86-64, glibc 2.43, Python 3.14.4, PyGObject 3.50.0, GTK 3.24, and WebKit2 2.52 using PyInstaller 6.22.3. The frozen command ran outside the checkout and resolved isolated `AppPaths`; the bundle and ZIP contained identity and all frontend resources. Bundle inspection found Python, PyWebView, PyGObject, GTK, GObject/GIO, and GI-related libraries, but no WebKit2 library. The target host therefore still needs WebKit2 4.1, compatible GTK 3/WebKit typelibs, and their transitive runtime libraries; `pywebview[gtk]` is a build-environment requirement rather than a separate end-user Python installation. This evidence covers one Linux/glibc generation and does not establish universal distribution compatibility.

The first unrestricted GTK hook collection produced a 396 MB bundle and 196 MB ZIP, with approximately 236 MB of system icon themes and 44 MB of GTK themes. The Linux spec now limits GI hook collection to the standard Adwaita icon and GTK theme. The rebuilt proof is approximately 133 MB uncompressed and 52 MB zipped while retaining the verified frozen command and package resources.

**Manual Linux validation completed 2026-12-25:** The project owner launched the optimized frozen artifact on the recorded Ubuntu 26.04 environment. The native window, frontend/backend communication, normal close, immediate relaunch, and expected per-user log/path behavior all passed. Stage 6 is complete for the explicitly tested x86-64 Ubuntu 26.04/glibc 2.43 environment; this is not a claim of universal Linux compatibility.

### Stage 7 — Turn the proven process into a reusable template workflow

**Purpose:** Make packaging a normal capability of applications created from Bedrock.

**Work:**
1. Add a small developer-facing packaging command with clear platform dispatch.
2. Read application name, stable identifier, version, description, and presentation assets from the established identity/configuration sources wherever possible.
3. Define predictable output and temporary build directories.
4. Provide actionable prerequisite checks and build diagnostics.
5. Keep platform-specific implementation behind a small internal boundary.
6. Support application-specific assets and dependencies using documented conventions.
7. Add extension hooks only where the macOS/Linux proofs of concept show that configuration alone is insufficient.
8. Ensure the packaging implementation is copied with the GitHub template and has no dependency on the original Bedrock repository.

**Tests:**
- Command help and prerequisite failures are understandable.
- Configuration validation catches missing or inconsistent identity and assets before expensive builds.
- A disposable initialized project can invoke the same command.
- Outputs are named and placed predictably.

**Exit gate:**
- The common packaging path requires one documented command and ordinary project configuration.
- No manual editing of generic Bedrock packaging internals is required for the standard case.

**Risk control:** Implement only the workflow proven in Stages 5 and 6. Avoid speculative configuration options.

Stage 7 adds `python scripts/package.py` as the ordinary developer-facing command. It selects the current operating system, supports dry-run plan inspection, forwards macOS icon configuration and Linux archive creation only to the relevant backend, and reads the same established identity and project metadata as the platform implementations. The common command was executed end-to-end on Linux and produced the verified one-directory artifact and versioned ZIP. A disposable initialized project can invoke the command without editing generic packaging code and produces a plan for its renamed package and executable.

**Stage 7 validation completed 2026-12-25:** The full automated suite, lint, and formatting checks pass in CI-compatible conditions. Linux prerequisite checks are validated deterministically without requiring PyGObject, GTK, or WebKitGTK in the ordinary GitHub Actions test environment; real packaging still fails clearly and immediately when those native build prerequisites are absent.

### Stage 8 — Validate the template against a second derived application

**Purpose:** Demonstrate that packaging is genuinely inherited rather than hard-coded for the Bedrock starter app.

**Work:**
- Create a disposable second application from the template.
- Give it a distinct identity, at least one additional Python dependency, and extra application-specific static assets.
- Build it on each platform that is being claimed as supported.
- Do not modify generic packaging code to accommodate the test application unless the requirement is converted into a documented, reusable configuration or extension point.

**Exit gate:**
- The second application packages through the same workflow.
- Its identity, resources, and dependencies are correctly represented in the artifact.
- Any necessary customization is documented and does not require a Bedrock-specific fork.

**Risk control:** Keep the second application small and purpose-built as a validation fixture. Do not let its domain functionality expand the packaging scope.

**Stage 8 validation completed 2026-12-26:** Resume Builder is the second, meaningfully different application. Its Linux native artifact was built and exercised on Ubuntu 26.04 x86-64/glibc 2.43, including launch outside the checkout, frontend and starter-data loading, real PDF generation, and normal shutdown. The macOS half is now also validated: the derived application was packaged as a native macOS application, and the LuaLaTeX discovery issue encountered when launching the packaged app through the macOS GUI environment was corrected. The resolver now checks the explicit `RESUME_LUALATEX` override, the process PATH, and the standard MacTeX executable location (`/Library/TeX/texbin/lualatex`). The owner reports the macOS packaging and PDF-generation workflow is now green. The fix and resolver tests were merged in [bedrock-test-app PR #1](https://github.com/JonKirkpatrick/bedrock-test-app/pull/1); the merge commit's GitHub Actions CI run completed successfully. No generic Bedrock packaging machinery needed an application-specific modification. These results validate the second application on both target operating systems, but do not establish universal Linux compatibility or complete external-distribution signing/notarization.

**Stage 8 Linux validation completed 2026-12-25 in this repository:** Resume
Builder is the second, meaningfully different application. It added PyYAML,
pypdf, two packaged YAML resources, a larger domain/backend, and a full browser
UI. The common `python scripts/package.py --archive` workflow produced a
134 MB one-directory artifact and 53 MB archive without changing generic
packaging code. The copied artifact launched outside the checkout, loaded its
packaged frontend and starter data, compiled a real PDF, and shut down normally.
This Linux result is specific to Ubuntu 26.04 x86-64/glibc 2.43. The macOS
half was subsequently completed on Apple hardware; the LuaLaTeX discovery fix
and current status are recorded in the Stage 8 completion note above and in
`VALIDATION_REPORT.md`.

### Stage 9 — Harden builds and prepare distribution

**Purpose:** Move from a working proof of concept to a repeatable release process.

**Work:**
- Add platform-specific CI build jobs where runners and native dependencies make them reliable.
- Keep artifact inspection and clean-install tests in CI.
- Add checksums, versioned artifact names, and release notes as appropriate.
- Establish code signing and notarization for macOS distribution when external distribution is intended.
- Improve Linux compatibility testing based on the actual supported distribution matrix.
- Document installation, upgrades, uninstall behaviour, and preservation of per-user data.
- Revisit reproducibility, dependency pinning, and software supply-chain concerns.

**Exit gate:**
- A release can be built from a clean, documented environment.
- Artifacts can be identified and validated.
- Platform support statements match the environments actually tested.

**Risk control:** Treat signing, notarization, release automation, and broader Linux matrices as follow-on hardening, not prerequisites for proving the core packaging architecture.

### Roadmap rules

- Work on one stage at a time; do not combine unrelated packaging layers in one change.
- Keep each stage reviewable and preserve a known-good state before proceeding.
- Prefer tests that fail at the boundary being changed.
- When a test fails, identify whether the cause is resource discovery, Python distribution, native dependency resolution, GUI integration, or the packaging tool before changing code.
- Do not add abstraction for hypothetical future needs. Let the proof of concept and second-application test reveal the extension points.
- Update this document when evidence changes a decision; distinguish verified behaviour from assumptions and planned work.



## 13. Definition of success

The packaging work is successful when a developer can create an application from the Bedrock template, implement its functionality, configure its application-specific metadata and resources, and produce a functioning distributable for a supported platform using the documented packaging workflow.

For an ordinary application, this should not require the developer to modify Bedrock's packaging machinery or learn its underlying platform-specific implementation.

Exceptions should be supported through documented configuration or extension points.

**The central requirement is that packaging remains a capability of the template, not a special project that every derived application must repeat.**
