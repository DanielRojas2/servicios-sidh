"""Pruebas unitarias del comando reset_db (con mocks, sin tocar PostgreSQL)."""

from unittest.mock import MagicMock

import pytest

from app.core.config import get_settings
from app.seeds import reset_db


def test_reset_database_blocked_in_production(monkeypatch: pytest.MonkeyPatch):
    settings = get_settings()
    monkeypatch.setattr(settings, "ENVIRONMENT", "production")

    with pytest.raises(RuntimeError, match="producción"):
        reset_db.reset_database()

    assert reset_db.main(["--yes"]) == 1


def test_reset_database_executes_truncate_and_reseed_in_dev(monkeypatch: pytest.MonkeyPatch):
    settings = get_settings()
    monkeypatch.setattr(settings, "ENVIRONMENT", "development")

    mock_session = MagicMock()
    mock_ctx = MagicMock()
    mock_ctx.__enter__.return_value = mock_session
    mock_ctx.__exit__.return_value = False
    mock_factory = MagicMock(return_value=mock_ctx)
    mock_seed = MagicMock()
    mock_clear_uploads = MagicMock()

    monkeypatch.setattr(reset_db, "get_session_factory", lambda: mock_factory)
    monkeypatch.setattr(reset_db, "run_all_seeds", mock_seed)
    monkeypatch.setattr(reset_db, "_clear_uploads_dir", mock_clear_uploads)

    res = reset_db.reset_database(only_operacionales=False, reseed=True, keep_uploads=False)
    assert res["modo"] == "completo"
    assert res["seeders_recargados"] is True
    assert mock_session.execute.call_count == 1
    assert mock_session.commit.call_count == 1
    assert mock_seed.call_count == 1
    assert mock_clear_uploads.call_count == 1
