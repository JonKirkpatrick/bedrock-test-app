# Stage 1 Implementation Review

**Review date:** 2026-12-24  
**Reviewed implementation:** Stage 1 runtime-resource boundary on main  
**Purpose:** Record focused follow-up work before beginning Stage 2.

## 1. Overall assessment

Stage 1 is a sound architectural step. Runtime identity and frontend assets now live under the Python package, and the implementation uses importlib.resources rather than relying on the repository checkout layout. The approach correctly recognizes that FastAPI's StaticFiles expects a filesystem path and provides a materialization mechanism for resources that may not exist as ordinary files.

The automated CI run reviewed for this change passed on Python 3.11 and Python 3.14. That is useful evidence, but it does not establish that resource lifetime is correct for non-filesystem package resources or that native desktop launch still works after the move.

These recommendations are limited to closing the Stage 1 review. They do not ask for wheel configuration, a packaging backend, a native bundle, or other Stage 2+ work.

## 2. Required technical follow-up

### 2.1 Make frontend resource lifetime ownership explicit

**Priority: High — resolve before treating Stage 1 as complete.**

The current application factory creates an ExitStack, enters the frontend_directory() context, and closes the stack from the FastAPI lifespan. This is a reasonable ownership model for an application instance whose lifespan is entered and exited normally.

There is an edge case to resolve:

- The backend module also creates a module-level app = create_app() for the conventional Uvicorn import target.
- The desktop launcher imports create_app from that module and constructs a separate application instance for its LocalServer.
- If package resources are ordinary filesystem resources, frontend_directory() may simply yield their existing path, so no temporary extraction is needed.
- If resources are backed by a non-filesystem loader (for example, a ZIP import), constructing the module-level app may materialize a temporary frontend directory.
- The desktop launcher may never run the lifespan of that module-level app, because it serves the separately constructed app. Its resource stack therefore has no explicit application-shutdown point.

This creates a mismatch between resource acquisition and lifecycle ownership. It may also contradict the create_app() docstring's claim that construction is side-effect free, because resource materialization can occur during factory execution.

**Requested work:**

1. Trace both supported execution paths: Uvicorn importing the module-level app, and the desktop launcher importing the factory and creating the app instance it serves.
2. Establish exactly which application instance owns each materialized resource directory and when it is released.
3. Ensure an app instance that is never started does not leave temporary resources dependent on garbage collection or object finalization for cleanup.
4. Make the factory's documented side-effect contract accurate. Either keep construction side-effect free by deferring materialization to the lifespan, or explicitly document and safely manage any construction-time resource acquisition.
5. Preserve the ability to serve frontend files for the full lifetime of the running FastAPI application. Do not close a materialized directory before Starlette/FastAPI has finished serving requests.

Do not assume the current implementation is necessarily broken in ordinary filesystem-based development. The concern is specifically that the implementation advertises support for non-filesystem resources, so the lifecycle must be correct in that case too.

### 2.2 Add an end-to-end test using non-filesystem package resources

**Priority: High — pair this with 2.1.**

There is already a helper-level test for materializing ZIP-backed resources. That is valuable, but it does not exercise the full application and lifespan boundary.

Add a focused integration test that runs the actual FastAPI application against a package whose resources are genuinely ZIP-backed (or an equivalent non-filesystem Traversable implementation). Verify:

1. The app can be constructed and started using the supported application-factory path.
2. The frontend index route returns the expected content.
3. At least one static asset route returns the expected content.
4. The materialized resource directory remains available while the app is serving requests.
5. Lifespan shutdown releases the materialized resource directory.
6. Importing the backend module or creating an app that is never started does not leak an unmanaged temporary directory.

The test may need a subprocess or a carefully isolated import environment to prove the module-level-app case without contaminating the normal test process. Prefer a deterministic assertion about resource ownership and cleanup over relying on timing or garbage collection.

Keep the test focused. Do not build a general-purpose packaging test harness at this stage.

## 3. Initializer extensibility

### 3.1 Do not require the project to have exactly one console script

**Priority: Medium — small, clean improvement.**

The initializer currently validates the project's console-script configuration by requiring exactly one entry point. Bedrock's own template currently has one desktop launcher, but an application derived from the template may reasonably add its own command-line utilities.

The initializer should protect the Bedrock-owned executable without unnecessarily forbidding additional application-owned entry points.

**Requested work:**

- Locate the configured executable named by the template identity.
- Verify that this specific entry point maps to the expected Bedrock desktop launcher target before rewriting it.
- Permit unrelated additional project.scripts entries.
- Preserve those unrelated entries byte-for-byte where practical.
- Continue to reject a missing, altered, or unexpected Bedrock-owned entry point rather than silently rewriting an unfamiliar project.
- Add tests covering an additional unrelated console script and a modified or missing Bedrock launcher entry.

Do not weaken the initializer's existing identity and project-integrity checks.

## 4. Documentation corrections

**Priority: Medium — straightforward cleanup.**

### 4.1 Update the packaging plan's status

The opening status in docs/packaging-plan.md still describes the work as planning/tool evaluation. Stage 1 has now been implemented, although it still needs the review and verification work above.

Update the status and, if useful, add a short progress note indicating that the Stage 1 runtime-resource boundary has been implemented and is undergoing validation. Do not imply that Python distribution or native packaging has been completed.

### 4.2 Make the README resource path template-generic

The --show-paths explanation in README.md currently names:

    src/bedrock/resources/identity.toml

That is the template repository's package name, not the path that will exist after a derived application is initialized. Change it to the generic form:

    src/<package>/resources/identity.toml

Check the surrounding README text for other references that incorrectly imply the initialized package will still be named bedrock. Do not mechanically replace references where bedrock correctly names the template, command, metadata namespace, or project itself.

## 5. Platform verification after the resource move

**Priority: High for Stage 1 sign-off; manual task for the project owner.**

The automated test suite does not launch a native desktop window. The Stage 0 baseline smoke tests were performed before the Stage 1 resource relocation, so they do not verify the current tree.

After the code changes and automated tests are complete, rerun the existing checklist in docs/desktop-smoke-test.md on both Linux and macOS.

At minimum, verify:

- The native window launches.
- The relocated frontend loads correctly.
- Frontend-to-backend communication works.
- Normal window close triggers backend shutdown.
- The application can be launched again immediately after shutdown.

Record the outcome in the review/packaging documentation if that is consistent with the repository's existing practice. Do not claim a platform passed unless the test was actually run on that platform.

## 6. Suggested completion criteria

Stage 1 can be considered complete when:

- [ ] Resource acquisition and cleanup have a clear owner for both module-level Uvicorn app and desktop-launcher app paths.
- [ ] Non-filesystem resources remain available while serving and are deterministically released at the correct lifecycle boundary.
- [ ] Tests cover full FastAPI frontend serving and cleanup with ZIP-backed or equivalent resources.
- [ ] The initializer accepts unrelated application console scripts while still protecting the Bedrock launcher entry point.
- [ ] The packaging-plan status accurately reflects Stage 1 implementation and remaining validation.
- [ ] README resource-path examples are generic for initialized applications.
- [ ] Linux native desktop smoke test passes on the updated tree.
- [ ] macOS native desktop smoke test passes on the updated tree.

The first six items are code/documentation work suitable for the current Copilot task. The last two require actual platform execution and should not be marked complete based only on CI.

## 7. Explicitly out of scope

Do not begin Stage 2 as part of this revision. In particular, do not:

- Add or alter setuptools package-data configuration.
- Build or inspect a wheel as a substitute for the Stage 1 lifecycle tests.
- Select or integrate PyInstaller, Briefcase, or another native packaging tool.
- Add native bundle configuration or platform-specific installers.
- Introduce a generalized resource framework beyond what the current Stage 1 design needs.
- Make unrelated refactors or feature additions.

Once the review items are resolved and the native smoke tests have been run, Stage 2 can proceed as a separate, deliberate change.

---

# Copilot Chat Prompt

Paste the prompt below into the Copilot chat panel with the Bedrock repository open. It is written to guide a bounded revision of the current Stage 1 implementation, not to authorize a packaging implementation.

~~~~text
Please review and revise the current Stage 1 implementation in this repository using docs/stage_1_review.md as the authoritative review checklist.

The goal is to close the identified Stage 1 issues with the smallest sound changes. Do not begin Stage 2 or implement native packaging.

Work methodically:

1. First inspect the current implementation and tests. Pay particular attention to:
   - src/bedrock/runtime_resources.py
   - src/bedrock/backend/app.py
   - src/bedrock/identity.py
   - scripts/initialize.py
   - tests covering resource lookup, FastAPI frontend serving, and initialization
   - docs/packaging-plan.md and README.md

2. Investigate the resource-lifetime concern before editing:
   - Trace the module-level app = create_app() Uvicorn path.
   - Trace the desktop launcher path, which imports create_app and creates the app instance served by LocalServer.
   - Determine what happens when frontend resources are materialized from a non-filesystem package resource.
   - Establish deterministic ownership and cleanup for every materialized directory.
   - Ensure an app instance that is constructed but never started cannot leave an unmanaged temporary directory.
   - Ensure resources remain available for the entire serving lifetime.
   - Make the create_app docstring accurately describe whether construction has side effects.

Do not simply suppress the concern or rely on garbage collection. Choose the smallest lifecycle design that is correct for both supported execution paths. Explain the trade-offs briefly in your final summary.

3. Add an integration test using ZIP-backed (or equivalently non-filesystem) package resources. It must exercise the real FastAPI app/lifespan path and verify:
   - frontend index response;
   - at least one static asset response;
   - resource availability during serving;
   - deterministic cleanup at shutdown;
   - no unmanaged temporary resource directory from an app/module instance that is never started.

Use isolated imports or a subprocess if needed to test the module-level app case reliably. Avoid flaky tests based on garbage-collection timing.

4. Adjust the initializer's console-script validation:
   - Protect and validate the specific Bedrock-owned executable and expected launcher target.
   - Allow unrelated additional [project.scripts] entries in derived applications.
   - Preserve unrelated script entries.
   - Continue rejecting a missing or modified Bedrock launcher entry.
   - Add tests for both an additional application-owned script and an invalid Bedrock launcher entry.

5. Make the documentation corrections from docs/stage_1_review.md:
   - Update the status/progress wording in docs/packaging-plan.md to reflect Stage 1 implementation under validation, without implying Stage 2 or packaging is complete.
   - Make the README identity resource path generic (src/<package>/resources/identity.toml) and correct any other genuinely misleading hard-coded initialized-package references.

6. Run the full automated test suite and relevant lint/type/static checks already configured by this repository. Do not add new tooling or broaden project scope just for this task.

Constraints:
- Keep the change focused on Stage 1.
- Do not change package-data configuration or pyproject packaging settings for Stage 2.
- Do not build a wheel or native application bundle.
- Do not select or integrate a bundler.
- Do not rewrite unrelated code or documentation.
- Do not mark Linux/macOS native smoke tests as passed; those require the project owner to run the checklist on the actual platforms.
- Do not weaken existing initializer rollback, identity, or validation guarantees.

Before making changes, give me a concise implementation plan and identify any ambiguity you need resolved. Then implement the changes, run the tests, and report:
- files changed;
- the lifecycle design chosen and why;
- tests added/changed and their results;
- any remaining limitations or manual checks;
- confirmation that Stage 2 work was not started.

If you discover that a proposed review item is already resolved in the current code, show the evidence and leave it unchanged rather than making a redundant edit.
~~~~
