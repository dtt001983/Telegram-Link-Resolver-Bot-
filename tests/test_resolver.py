import pytest

from app.resolver import ResolveError, _validate_url


def test_accepts_http_url():
    assert _validate_url("https://example.com/a?b=1") == "https://example.com/a?b=1"


@pytest.mark.parametrize("url", [
    "file:///etc/passwd",
    "ftp://example.com/file",
    "http://localhost/admin",
    "http://127.0.0.1/",
    "http://user:pass@example.com/",
    "http://example.com:8080/",
])
def test_rejects_unsafe_url(url):
    with pytest.raises(ResolveError):
        _validate_url(url)
