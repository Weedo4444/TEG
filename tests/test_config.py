from hdloop.config import load_settings


def test_settings_follow_environment_variables(monkeypatch):
    monkeypatch.setenv("HDLOOP_MODEL", "some-model")
    monkeypatch.setenv("HDLOOP_MAX_ROUNDS", "7")

    settings = load_settings()

    assert settings.model == "some-model"
    assert settings.max_rounds == 7
