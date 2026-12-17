"""pytest 公共夹具：把 backend 目录加入 sys.path，并提供隔离配置目录。"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from fastapi.testclient import TestClient  # noqa: E402

from hypothesis import settings as hypothesis_settings  # noqa: E402

from app import settings  # noqa: E402
from app.main import create_app  # noqa: E402

# Property-based 测试的 profile，必须在 pytest_configure 前注册（conftest 是标准位置）。
hypothesis_settings.register_profile("secretgator", deadline=None, max_examples=100)
hypothesis_settings.register_profile("burnin", deadline=None, max_examples=500)

TEST_TOKEN = "test-token"


@pytest.fixture()
def client() -> TestClient:
    app = create_app(token=TEST_TOKEN, dev=True)
    with TestClient(app) as test_client:
        test_client.headers.update({"X-DR-Token": TEST_TOKEN})
        yield test_client


@pytest.fixture()
def isolated_config(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """把配置目录指到临时目录，避免污染真实 %APPDATA%。"""
    monkeypatch.setattr(settings, "_config_dir_override", tmp_path, raising=False)
    monkeypatch.delenv(settings.ENV_API_KEY, raising=False)
    monkeypatch.delenv(settings.ENV_BASE_URL, raising=False)
    monkeypatch.delenv(settings.ENV_MODEL, raising=False)
    return tmp_path
