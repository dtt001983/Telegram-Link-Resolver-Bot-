import pytest

from app.bot import extract_urls, rate_limited
from app.detectors import classify_url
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


def test_extract_urls_deduplicates_and_limits():
    urls = extract_urls("https://a.example/x https://a.example/x https://b.example/y")
    assert urls == ["https://a.example/x", "https://b.example/y"]


def test_classifies_link4m():
    assert classify_url("https://link4m.com/abc") == "Link4M"


def test_classifies_unknown_domain():
    assert classify_url("https://example.org/x") == "Link rút gọn / URL thông thường"
