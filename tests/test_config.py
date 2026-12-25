import pytest

from resume_builder.config import Settings
from resume_builder.identity import ApplicationIdentity, load_identity
from resume_builder.runtime_resources import resource


def test_loads_authoritative_identity():
    identity = load_identity()

    assert isinstance(identity, ApplicationIdentity)
    assert identity.name.strip()
    assert identity.app_id.strip()
    assert identity.description.strip()
    assert identity.package.isidentifier()
    assert identity.distribution.strip()
    assert identity.executable.strip()


def test_authoritative_identity_is_a_package_resource():
    identity_resource = resource("identity.toml")

    assert identity_resource.is_file()
    assert load_identity().package == "resume_builder"


def test_settings_use_authoritative_identity(monkeypatch):
    for name in (
        "BEDROCK_DEBUG",
        "BEDROCK_WINDOW_WIDTH",
        "BEDROCK_WINDOW_HEIGHT",
        "BEDROCK_STARTUP_TIMEOUT",
        "BEDROCK_SHUTDOWN_TIMEOUT",
    ):
        monkeypatch.delenv(name, raising=False)

    identity = load_identity()
    settings = Settings.from_environment()

    assert settings.identity == identity
    assert settings.app_name == identity.name
    assert settings.app_id == identity.app_id
    assert settings.debug is False
    assert settings.window_width == 1280
    assert settings.window_height == 800
    assert settings.startup_timeout_seconds == 10.0
    assert settings.shutdown_timeout_seconds == 5.0


def test_identity_is_not_overridden_by_environment(monkeypatch):
    identity = load_identity()
    monkeypatch.setenv("BEDROCK_APP_NAME", "Unexpected Name")
    monkeypatch.setenv("BEDROCK_APP_ID", "unexpected-id")

    settings = Settings.from_environment()

    assert settings.app_name == identity.name
    assert settings.app_id == identity.app_id


def test_settings_read_operational_environment(monkeypatch):
    monkeypatch.setenv("BEDROCK_DEBUG", "true")
    monkeypatch.setenv("BEDROCK_WINDOW_WIDTH", "1440")
    monkeypatch.setenv("BEDROCK_SHUTDOWN_TIMEOUT", "8.5")

    settings = Settings.from_environment()

    assert settings.debug is True
    assert settings.window_width == 1440
    assert settings.shutdown_timeout_seconds == 8.5


@pytest.mark.parametrize(
    ("field", "value", "message"),
    [
        ("window_width", 0, "window_width"),
        ("window_height", -1, "window_height"),
        ("startup_timeout_seconds", 0, "startup_timeout_seconds"),
        ("startup_timeout_seconds", float("nan"), "startup_timeout_seconds"),
        ("shutdown_timeout_seconds", -1, "shutdown_timeout_seconds"),
        ("shutdown_timeout_seconds", float("inf"), "shutdown_timeout_seconds"),
    ],
)
def test_settings_reject_invalid_direct_values(field, value, message):
    with pytest.raises(ValueError, match=message):
        Settings(**{field: value})


@pytest.mark.parametrize(
    ("environment_name", "value", "message"),
    [
        ("BEDROCK_WINDOW_WIDTH", "0", "positive integer"),
        ("BEDROCK_STARTUP_TIMEOUT", "-1", "positive finite number"),
        ("BEDROCK_SHUTDOWN_TIMEOUT", "nan", "positive finite number"),
    ],
)
def test_settings_reject_invalid_environment_values(monkeypatch, environment_name, value, message):
    monkeypatch.setenv(environment_name, value)

    with pytest.raises(ValueError, match=message):
        Settings.from_environment()


def test_identity_rejects_invalid_identifiers():
    with pytest.raises(ValueError, match="app_id"):
        ApplicationIdentity(
            name="Example",
            app_id="Bad_ID",
            description="Example",
            package="example",
            distribution="example-dist",
            executable="example",
        )
