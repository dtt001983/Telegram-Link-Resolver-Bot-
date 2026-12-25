from app.bot import extract_urls
from app.detectors import classify_url
from app.resolver import ResolveError, _validate_url
import pytest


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


def test_extract_urls_deduplicates_without_fixed_count_limit():
    text = " ".join(f"https://example{i}.com/path" for i in range(12))
    urls = extract_urls(text)
    assert len(urls) == 12
    assert urls[0] == "https://example0.com/path"


def test_extract_urls_ignores_trailing_punctuation():
    assert extract_urls("Check https://example.com/a, please") == ["https://example.com/a"]


def test_classifies_link4m():
    assert classify_url("https://link4m.com/abc") == "Link4M"
