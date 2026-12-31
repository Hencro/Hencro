import pytest

TEST_ACCESS_KEY = "test-only-owner-access-key-not-for-production"


@pytest.fixture(autouse=True)
def configured_test_access(monkeypatch):
    monkeypatch.setenv("HENCRO_ACCESS_KEY", TEST_ACCESS_KEY)
