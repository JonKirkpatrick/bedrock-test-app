import json
import os
import subprocess
import sys
import venv
from pathlib import Path
from textwrap import dedent

REPOSITORY = Path(__file__).resolve().parents[1]
SUBPROCESS_TIMEOUT_SECONDS = 180


def _run(
    command: list[str], *, cwd: Path, environment: dict[str, str]
) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        command,
        cwd=cwd,
        env=environment,
        capture_output=True,
        check=False,
        text=True,
        timeout=SUBPROCESS_TIMEOUT_SECONDS,
    )


def _venv_executable(environment: Path, name: str) -> Path:
    directory = "Scripts" if os.name == "nt" else "bin"
    return environment / directory / name


def test_wheel_runs_from_clean_install_outside_checkout(tmp_path):
    build_output = tmp_path / "build-output"
    build_output.mkdir()
    build_environment = os.environ.copy()
    build_environment.pop("PYTHONPATH", None)
    build_result = _run(
        [sys.executable, "-m", "build", "--wheel", "--outdir", str(build_output)],
        cwd=REPOSITORY,
        environment=build_environment,
    )
    assert build_result.returncode == 0, build_result.stdout + build_result.stderr
    wheel = next(build_output.glob("*.whl"))

    installed_environment = tmp_path / "installed-environment"
    venv.EnvBuilder(with_pip=True, clear=True).create(installed_environment)
    python = _venv_executable(installed_environment, "python")
    install_result = _run(
        [str(python), "-m", "pip", "install", str(wheel)],
        cwd=tmp_path,
        environment=build_environment,
    )
    assert install_result.returncode == 0, install_result.stdout + install_result.stderr

    run_directory = tmp_path / "unrelated-working-directory"
    run_directory.mkdir()
    user_root = tmp_path / "user-root"
    runtime_environment = os.environ.copy()
    runtime_environment.pop("PYTHONPATH", None)
    runtime_environment.update(
        {
            "HOME": str(user_root / "home"),
            "XDG_CONFIG_HOME": str(user_root / "config"),
            "XDG_DATA_HOME": str(user_root / "data"),
            "XDG_CACHE_HOME": str(user_root / "cache"),
            "XDG_STATE_HOME": str(user_root / "state"),
            "PYTHONNOUSERSITE": "1",
        }
    )

    script_result = _run(
        [_venv_executable(installed_environment, "resume-builder").as_posix(), "--show-paths"],
        cwd=run_directory,
        environment=runtime_environment,
    )
    assert script_result.returncode == 0, script_result.stdout + script_result.stderr
    assert str(user_root) in script_result.stdout

    runtime_result = _run(
        [
            str(python),
            "-c",
            dedent(
                """\
                import json
                from pathlib import Path
                from urllib.request import urlopen

                import resume_builder
                from resume_builder.config import Settings
                from resume_builder.desktop.launcher import LocalServer
                from resume_builder.paths import AppPaths

                installed_package = Path(resume_builder.__file__).resolve()
                settings = Settings.from_environment()
                paths = AppPaths.for_app(settings.app_name, settings.app_id)
                paths.ensure_writable_directories()

                server = LocalServer(settings)
                try:
                    url = server.start()
                    with urlopen(f"{url}api/health", timeout=1) as response:
                        health = json.loads(response.read())
                    with urlopen(f"{url}", timeout=1) as response:
                        frontend = response.read().decode("utf-8")
                    with urlopen(f"{url}assets/app.js", timeout=1) as response:
                        asset = response.read().decode("utf-8")
                finally:
                    server.stop()

                print(json.dumps({
                    "installed_package": str(installed_package),
                    "health": health,
                    "frontend": frontend,
                    "asset": asset,
                    "paths": {
                        "config": str(paths.config),
                        "data": str(paths.data),
                        "cache": str(paths.cache),
                        "logs": str(paths.logs),
                    },
                    "directories_exist": all(
                        path.is_dir()
                        for path in (paths.config, paths.data, paths.cache, paths.logs)
                    ),
                    "server_stopped": server.state.name,
                }))
                """
            ),
        ],
        cwd=run_directory,
        environment=runtime_environment,
    )
    assert runtime_result.returncode == 0, runtime_result.stdout + runtime_result.stderr
    result = json.loads(runtime_result.stdout.splitlines()[-1])
    assert Path(result["installed_package"]).is_relative_to(installed_environment)
    assert not Path(result["installed_package"]).is_relative_to(REPOSITORY)
    assert result["health"] == {"status": "ok", "application": "resume-builder"}
    assert "<title>Resume Builder</title>" in result["frontend"]
    assert "function bindEvents()" in result["asset"]
    assert result["directories_exist"] is True
    assert all(Path(path).is_relative_to(user_root) for path in result["paths"].values())
    assert result["server_stopped"] == "STOPPED"
