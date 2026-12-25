"""Start the local FastAPI service and host it in a PyWebView window.

PyWebView's GUI loop runs on the main thread. Uvicorn runs in a background
thread using a pre-bound loopback socket so the OS selects an available port
without a bind-then-rebind race.
"""

from __future__ import annotations

import argparse
import json
import logging
import socket
import sys
import threading
import time
from collections.abc import Sequence
from enum import Enum, auto
from urllib.error import URLError
from urllib.request import urlopen

import uvicorn
import webview

from resume_builder.backend.app import create_app
from resume_builder.config import Settings
from resume_builder.paths import AppPaths

logger = logging.getLogger(__name__)


class ServerState(Enum):
    """Lifecycle states for a single-use LocalServer instance."""

    NEW = auto()
    STARTING = auto()
    RUNNING = auto()
    STOPPING = auto()
    STOPPED = auto()
    FAILED = auto()


class LocalServer:
    """Own one Uvicorn server instance and its loopback socket.

    Instances are single-use. After startup has been attempted, a new instance
    must be created to run another server.
    """

    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self.app = create_app(settings)
        self.state = ServerState.NEW
        self.socket: socket.socket | None = None
        self.port: int | None = None
        self.server: uvicorn.Server | None = None
        self.thread: threading.Thread | None = None
        self._thread_error: Exception | None = None

    def _run(self) -> None:
        """Run Uvicorn and retain an exception for the controlling thread."""
        assert self.server is not None
        try:
            assert self.socket is not None
            self.server.run(sockets=[self.socket])
        except Exception as exc:
            self._thread_error = exc
            logger.exception("Local API server terminated with an exception")

    def _close_socket(self) -> None:
        if self.socket is not None:
            try:
                self.socket.close()
            finally:
                self.socket = None

    def _request_shutdown(self) -> None:
        if self.server is not None:
            self.server.should_exit = True

    def _join_thread(self) -> bool:
        if self.thread is None:
            return True
        if self.thread.ident is not None:
            self.thread.join(timeout=self.settings.shutdown_timeout_seconds)
        return not self.thread.is_alive()

    def _health_check(self, url: str) -> bool:
        try:
            with urlopen(f"{url}api/health", timeout=0.25) as response:
                payload = json.loads(response.read())
            return (
                isinstance(payload, dict)
                and payload.get("status") == "ok"
                and payload.get("application") == self.settings.app_id
            )
        except (OSError, URLError, ValueError):
            return False

    def start(self) -> str:
        """Start the server and return its URL once the application is healthy."""
        if self.state is not ServerState.NEW:
            raise RuntimeError(
                f"LocalServer instances are single-use; current state is {self.state.name}"
            )

        self.state = ServerState.STARTING
        try:
            self.socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            self.socket.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            self.socket.bind(("127.0.0.1", 0))
            self.socket.listen(128)
            self.socket.setblocking(False)
            self.port = int(self.socket.getsockname()[1])

            self.server = uvicorn.Server(
                uvicorn.Config(
                    self.app,
                    host="127.0.0.1",
                    port=self.port,
                    log_level="info",
                )
            )
            self.thread = threading.Thread(
                target=self._run,
                name="bedrock-api",
                daemon=True,
            )
            self.thread.start()

            url = f"http://127.0.0.1:{self.port}/"
            deadline = time.monotonic() + self.settings.startup_timeout_seconds
            while time.monotonic() < deadline:
                if self.thread is not None and not self.thread.is_alive():
                    message = "The local API server exited during startup"
                    if self._thread_error is not None:
                        raise RuntimeError(message) from self._thread_error
                    raise RuntimeError(message)

                if self.server.started and self._health_check(url):
                    self.state = ServerState.RUNNING
                    return url

                time.sleep(0.05)

            raise TimeoutError("The local API server did not become ready in time")
        except BaseException as exc:
            self.state = ServerState.FAILED
            self._request_shutdown()
            stopped = self._join_thread()
            self._close_socket()
            if not stopped:
                exc.add_note(
                    "The Uvicorn thread remained alive after the shutdown timeout; "
                    "the server may still be running."
                )
                logger.error("Uvicorn server did not stop after startup failure")
            raise

    def stop(self) -> None:
        """Stop the server and release its socket; safe to call repeatedly."""
        if self.state is ServerState.STOPPED:
            return
        if self.state is ServerState.NEW:
            self.state = ServerState.STOPPED
            self._close_socket()
            return

        self.state = ServerState.STOPPING
        self._request_shutdown()
        stopped = self._join_thread()
        self._close_socket()

        if not stopped:
            self.state = ServerState.FAILED
            raise TimeoutError(
                "The local API server did not stop within "
                f"{self.settings.shutdown_timeout_seconds:g} seconds"
            )

        self.state = ServerState.STOPPED


def _monitor_server(
    window: webview.Window,
    server: LocalServer,
    stop_event: threading.Event,
) -> None:
    """Close the desktop window if its backend exits unexpectedly.

    PyWebView invokes this callback on a worker thread when its GUI loop starts.
    The window's closed event signals normal application shutdown.
    """
    while not stop_event.wait(0.1):
        if server.thread is not None and server.thread.is_alive():
            continue

        if server._thread_error is not None:
            logger.critical(
                "The local API server stopped unexpectedly",
                exc_info=(
                    type(server._thread_error),
                    server._thread_error,
                    server._thread_error.__traceback__,
                ),
            )
        else:
            logger.critical("The local API server stopped unexpectedly")

        try:
            window.destroy()
        except Exception:
            logger.exception("Could not close the desktop window after backend failure")
        return


def main(argv: Sequence[str] | None = None) -> int:
    """Run Resume Builder, or print resolved application paths for development."""
    parser = argparse.ArgumentParser(description="Run the Resume Builder desktop application.")
    parser.add_argument(
        "--show-paths",
        action="store_true",
        help="print the resolved per-user application directories and exit",
    )
    args = parser.parse_args(argv)

    settings = Settings.from_environment()
    paths = AppPaths.for_app(settings.app_name, settings.app_id)
    if args.show_paths:
        print(f"Application paths for {settings.app_name}:")
        print(f"  Configuration: {paths.config}")
        print(f"  Data:          {paths.data}")
        print(f"  Cache:         {paths.cache}")
        print(f"  Logs:          {paths.logs}")
        print(f"  Log file:      {paths.logs / 'application.log'}")
        return 0

    paths.ensure_writable_directories()
    logging.basicConfig(
        filename=paths.logs / "application.log",
        level=logging.DEBUG if settings.debug else logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )

    server: LocalServer | None = None
    try:
        server = LocalServer(settings)
        url = server.start()
        window = webview.create_window(
            settings.app_name,
            url,
            width=settings.window_width,
            height=settings.window_height,
        )
        if window is None:
            raise RuntimeError("Could not create the desktop window")

        monitor_stop = threading.Event()

        def on_window_closed(*_args: object) -> None:
            monitor_stop.set()

        window.events.closed += on_window_closed
        webview.start(
            _monitor_server,
            (window, server, monitor_stop),
            gui="gtk" if sys.platform.startswith("linux") else None,
            debug=settings.debug,
        )
    except BaseException:
        logger.exception("Desktop application failed")
        if server is not None:
            try:
                server.stop()
            except Exception:
                # Preserve the original startup/GUI exception.
                logger.exception("Backend cleanup also failed")
        raise
    else:
        if server is not None:
            # On a normal GUI exit, cleanup failures should remain visible.
            server.stop()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
