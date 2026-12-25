import json
import threading
import time
from urllib.request import urlopen

import pytest

from resume_builder.config import Settings
from resume_builder.desktop import launcher
from resume_builder.desktop.launcher import LocalServer, ServerState
from resume_builder.identity import ApplicationIdentity


def test_local_server_starts_serves_health_and_stops():
    server = LocalServer(
        Settings(
            identity=ApplicationIdentity(
                name="Lifecycle Test",
                app_id="lifecycle-test",
                description="Test",
                package="lifecycle_test",
                distribution="lifecycle-test-dist",
                executable="lifecycle-test",
            ),
            startup_timeout_seconds=3,
            shutdown_timeout_seconds=3,
        )
    )

    url = server.start()
    assert server.state is ServerState.RUNNING
    assert server.port is not None

    with urlopen(f"{url}api/health", timeout=1) as response:
        assert response.status == 200
        assert json.loads(response.read()) == {
            "status": "ok",
            "application": "lifecycle-test",
        }

    server.stop()

    assert server.state is ServerState.STOPPED
    assert server.thread is not None and not server.thread.is_alive()
    assert server.socket is None


def test_stop_before_start_is_safe_and_consumes_instance():
    server = LocalServer(Settings())

    server.stop()

    assert server.state is ServerState.STOPPED
    with pytest.raises(RuntimeError, match="single-use"):
        server.start()


def test_repeated_stop_is_safe():
    server = LocalServer(Settings(shutdown_timeout_seconds=3))
    server.start()

    server.stop()
    server.stop()

    assert server.state is ServerState.STOPPED


def test_server_instance_cannot_be_restarted():
    server = LocalServer(Settings(shutdown_timeout_seconds=3))
    server.start()
    server.stop()

    with pytest.raises(RuntimeError, match="single-use"):
        server.start()


def test_startup_failure_releases_socket(monkeypatch):
    class FailingServer:
        def __init__(self, config):
            self.should_exit = False
            self.started = False

        def run(self, sockets):
            raise RuntimeError("simulated startup failure")

    monkeypatch.setattr(launcher.uvicorn, "Server", FailingServer)
    server = LocalServer(Settings(startup_timeout_seconds=1))

    with pytest.raises(RuntimeError, match="exited during startup"):
        server.start()

    assert server.state is ServerState.FAILED
    assert server.socket is None
    assert server.thread is not None and not server.thread.is_alive()


def test_startup_timeout_requests_shutdown_and_releases_socket(monkeypatch):
    class WaitingServer:
        def __init__(self, config):
            self.should_exit = False
            self.started = False

        def run(self, sockets):
            while not self.should_exit:
                time.sleep(0.005)

    monkeypatch.setattr(launcher.uvicorn, "Server", WaitingServer)
    server = LocalServer(Settings(startup_timeout_seconds=0.1, shutdown_timeout_seconds=1))

    with pytest.raises(TimeoutError, match="did not become ready"):
        server.start()

    assert server.state is ServerState.FAILED
    assert server.socket is None
    assert server.thread is not None and not server.thread.is_alive()


def test_shutdown_timeout_is_reported(monkeypatch):
    release_thread = threading.Event()

    class UnresponsiveServer:
        def __init__(self, config):
            self.should_exit = False
            self.started = True

        def run(self, sockets):
            release_thread.wait()

    monkeypatch.setattr(launcher.uvicorn, "Server", UnresponsiveServer)
    monkeypatch.setattr(LocalServer, "_health_check", lambda self, url: True)
    server = LocalServer(Settings(startup_timeout_seconds=1, shutdown_timeout_seconds=0.05))

    server.start()
    with pytest.raises(TimeoutError, match="did not stop"):
        server.stop()

    assert server.state is ServerState.FAILED
    assert server.thread is not None and server.thread.is_alive()
    assert server.socket is None

    release_thread.set()
    server.thread.join(timeout=1)
    server.stop()
    assert server.state is ServerState.STOPPED


def test_health_check_rejects_valid_json_with_wrong_shape(monkeypatch):
    class Response:
        def __enter__(self):
            return self

        def __exit__(self, *args):
            return None

        def read(self):
            return b"[]"

    monkeypatch.setattr(launcher, "urlopen", lambda *args, **kwargs: Response())
    server = LocalServer(Settings())

    assert server._health_check("http://127.0.0.1:12345/") is False


def test_backend_monitor_destroys_window_after_unexpected_exit(caplog):
    class DeadThread:
        @staticmethod
        def is_alive():
            return False

    class Server:
        thread = DeadThread()
        _thread_error = RuntimeError("simulated backend crash")

    class Window:
        destroyed = False

        def destroy(self):
            self.destroyed = True

    window = Window()
    launcher._monitor_server(window, Server(), threading.Event())

    assert window.destroyed is True
    assert "stopped unexpectedly" in caplog.text


def test_backend_monitor_exits_when_window_is_already_closed():
    class Server:
        thread = None
        _thread_error = None

    class Window:
        destroyed = False

        def destroy(self):
            self.destroyed = True

    stop_event = threading.Event()
    stop_event.set()
    window = Window()

    launcher._monitor_server(window, Server(), stop_event)

    assert window.destroyed is False


def test_main_preserves_original_exception_if_cleanup_fails(monkeypatch, tmp_path):
    class Paths:
        logs = tmp_path

        @staticmethod
        def ensure_writable_directories():
            pass

    class FailingServer:
        def __init__(self, settings):
            pass

        @staticmethod
        def start():
            raise RuntimeError("primary startup failure")

        @staticmethod
        def stop():
            raise TimeoutError("secondary cleanup failure")

    monkeypatch.setattr(launcher.Settings, "from_environment", lambda: Settings())
    monkeypatch.setattr(launcher.AppPaths, "for_app", lambda *args: Paths())
    monkeypatch.setattr(launcher.logging, "basicConfig", lambda **kwargs: None)
    monkeypatch.setattr(launcher, "LocalServer", FailingServer)

    with pytest.raises(RuntimeError, match="primary startup failure"):
        launcher.main([])


def test_backend_monitor_logs_window_destruction_failure(caplog):
    class DeadThread:
        @staticmethod
        def is_alive():
            return False

    class Server:
        thread = DeadThread()
        _thread_error = None

    class Window:
        def destroy(self):
            raise RuntimeError("simulated GUI failure")

    launcher._monitor_server(Window(), Server(), threading.Event())

    assert "Could not close the desktop window" in caplog.text


def test_main_stops_backend_after_normal_gui_exit(monkeypatch, tmp_path):
    class Paths:
        logs = tmp_path

        @staticmethod
        def ensure_writable_directories():
            pass

    class ClosedEvent:
        callback = None

        def __iadd__(self, callback):
            self.callback = callback
            return self

    class Window:
        def __init__(self):
            self.events = type("Events", (), {"closed": ClosedEvent()})()

    class Server:
        instance = None

        def __init__(self, settings):
            self.stopped = False
            self.thread = None
            self._thread_error = None
            Server.instance = self

        def start(self):
            return "http://127.0.0.1:12345/"

        def stop(self):
            self.stopped = True

    window = Window()
    observed = {}

    def fake_start(func, args, **kwargs):
        observed["callback"] = func
        observed["args"] = args
        observed["kwargs"] = kwargs
        # Simulate the normal window-closed event before the monitor runs.
        window.events.closed.callback()

    monkeypatch.setattr(launcher.Settings, "from_environment", lambda: Settings())
    monkeypatch.setattr(launcher.AppPaths, "for_app", lambda *args: Paths())
    monkeypatch.setattr(launcher.logging, "basicConfig", lambda **kwargs: None)
    monkeypatch.setattr(launcher, "LocalServer", Server)
    monkeypatch.setattr(launcher.webview, "create_window", lambda *args, **kwargs: window)
    monkeypatch.setattr(launcher.webview, "start", fake_start)

    assert launcher.main([]) == 0
    assert Server.instance is not None and Server.instance.stopped is True
    assert observed["callback"] is launcher._monitor_server
    assert observed["args"][0] is window
    assert observed["args"][1] is Server.instance


def test_main_show_paths_prints_resolved_directories(monkeypatch, tmp_path, capsys):
    class Paths:
        config = tmp_path / "config"
        data = tmp_path / "data"
        cache = tmp_path / "cache"
        logs = tmp_path / "logs"

        def ensure_writable_directories(self):
            raise AssertionError("path inspection should not create directories")

    monkeypatch.setattr(
        launcher.Settings,
        "from_environment",
        lambda: Settings(
            identity=ApplicationIdentity(
                name="Path Test",
                app_id="path-test",
                description="Test",
                package="path_test",
                distribution="path-test-dist",
                executable="path-test",
            )
        ),
    )
    monkeypatch.setattr(launcher.AppPaths, "for_app", lambda *args: Paths())

    assert launcher.main(["--show-paths"]) == 0

    output = capsys.readouterr().out
    assert "Application paths for Path Test:" in output
    assert f"Configuration: {Paths.config}" in output
    assert f"Data:          {Paths.data}" in output
    assert f"Cache:         {Paths.cache}" in output
    assert f"Logs:          {Paths.logs}" in output
    assert f"Log file:      {Paths.logs / 'application.log'}" in output
