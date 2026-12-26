# Resume Builder Desktop Integration Smoke Test

This checklist validates Bedrock's native desktop runtime on Linux and macOS after changes to the launcher, PyWebView integration, or packaging.

These checks complement the automated suite. The automated tests do not create a native window and cannot establish that the selected GUI backend handles window destruction from the monitor callback thread correctly.

## 1. Prepare

From the repository root, activate the project's virtual environment and install the development dependencies. On Linux, ensure the PyWebView GTK/WebKitGTK system dependencies are installed.

Run the automated suite:

~~~bash
python -m pytest -v
~~~

A passing suite is a prerequisite, not a substitute for the checks below.

## 2. Native launch and frontend

Launch the desktop application:

~~~bash
resume-builder
~~~

Verify:

- A native desktop window opens without a traceback or unexpected startup delay.
- The Resume Builder frontend renders completely and loads the fictional starter
  bucket.
- The presets, content, and match panes can reach the local API.
- A LuaLaTeX preview request completes and displays a PDF.
- On macOS, repeat the launch from Finder or the Dock (not only from a shell) and verify PDF generation still works. This checks that LuaLaTeX discovery does not depend on the interactive shell's PATH.
- The window is usable and can be resized normally.
- No browser window is opened as a substitute for the native desktop window.

### macOS external-tool resolution

LuaLaTeX is an external host dependency, not part of the packaged application. The renderer checks `RESUME_LUALATEX`, the process `PATH`, and `/Library/TeX/texbin/lualatex` on macOS. If PDF generation fails, inspect the configured executable path and confirm that the TeX distribution is installed.

## 3. Normal shutdown and relaunch

Close the native window using the operating system's normal window-close control.

Verify:

- The window closes promptly.
- The application process exits.
- The application can be launched again immediately.
- A second launch does not report an address-in-use error or leave an orphaned process.

Inspect the application log under the per-user log directory reported by the
application's `--show-paths` command. Confirm there are no unexpected
exceptions during ordinary shutdown.

## 4. Repeatability

Repeat the launch, basic API interaction, and normal close sequence at least twice. This helps catch cleanup and port-reuse problems that may not appear on the first run.

## 5. Backend-failure supervision

The automated test test_backend_monitor_destroys_window_after_unexpected_exit verifies the monitor's decision logic using a simulated dead server thread. It does not exercise the real GUI toolkit.

There is currently no production debug endpoint or environment switch for deliberately terminating the backend while the window remains open. Do not add an ad hoc endpoint or kill the Python process to simulate this: killing the process also kills the GUI and does not test the monitor.

If a controlled backend-thread failure can be induced during development with a debugger, verify that the monitor requests window closure and records the failure. Otherwise, record this scenario as not manually exercised. It remains a platform integration limitation rather than something to mark as passed.

## 6. Record results

For each operating system, record:

- OS version and Python version.
- PyWebView version and GUI backend (GTK/WebKitGTK on Linux, Cocoa/WebKit on macOS).
- Native launch and frontend/API result.
- Normal close and process-exit result.
- Immediate relaunch result.
- Any relevant log errors or warnings.
- Whether backend-failure supervision was manually exercised or remains unverified.

Do not treat the test as passed if the window closes but the Python process remains running, or if the application can only be relaunched after manually terminating a leftover process.
