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


@pytest.mark.parametrize(("url", "expected"), [
    ("https://link4m.com/abc", "Link4M"),
    ("https://srnky.com/11Xq", "Srnky"),
    ("https://shrinkme.click/0akmffOh", "ShrinkMe"),
    ("https://tech8s.net/mental-health-and-wellbeing/", "Tech8s (trang trung gian/nội dung)"),
    ("https://cuttty.com/ka8YdWq", "Cuttty"),
    ("https://clksz.com/FM5d6rNM0D", "Clksz"),
])
def test_classifies_supported_domains(url, expected):
    assert classify_url(url) == expected



def test_extract_urls_splits_adjacent_urls_without_whitespace():
    text = (
        "https://srnky.com/11Xq"
        "https://shrinkme.click/0akmffOh"
        "https://tech8s.net/mental-health-and-wellbeing/"
        "https://cuttty.com/ka8YdWq"
        "https://clksz.com/FM5d6rNM0D"
    )
    assert extract_urls(text) == [
        "https://srnky.com/11Xq",
        "https://shrinkme.click/0akmffOh",
        "https://tech8s.net/mental-health-and-wellbeing/",
        "https://cuttty.com/ka8YdWq",
        "https://clksz.com/FM5d6rNM0D",
    ]


from app.resolver import extract_client_redirect


@pytest.mark.parametrize(("document", "expected"), [
    ('<meta http-equiv="refresh" content="0; url=/final">', "https://short.example/final"),
    ('<script>window.location.href = "https://target.example/path";</script>',
     "https://target.example/path"),
    ('<script>location.replace("../destination");</script>',
     "https://short.example/destination"),
])
def test_extracts_static_client_redirects(document, expected):
    assert extract_client_redirect(document, "https://short.example/a/b") == expected


def test_ignores_non_http_client_redirect():
    document = '<meta http-equiv="refresh" content="0; url=javascript:alert(1)">'
    assert extract_client_redirect(document, "https://short.example/") is None


def test_ignores_dynamic_javascript_redirect():
    document = "<script>window.location = nextUrl;</script>"
    assert extract_client_redirect(document, "https://short.example/") is None


import asyncio
import httpx
import app.resolver as resolver


def _mock_client(monkeypatch, handler):
    original_client = httpx.AsyncClient

    def factory(**kwargs):
        return original_client(transport=httpx.MockTransport(handler), **kwargs)

    monkeypatch.setattr(resolver.httpx, "AsyncClient", factory)

    async def allow_public_test_host(_host):
        return None

    monkeypatch.setattr(resolver, "_check_dns", allow_public_test_host)


def test_resolve_url_follows_meta_refresh_with_mock_http(monkeypatch):
    def handler(request):
        if request.url.path == "/short":
            return httpx.Response(
                200,
                headers={"content-type": "text/html"},
                text='<meta http-equiv="refresh" content="0; url=/destination">',
                request=request,
            )
        return httpx.Response(200, text="destination", request=request)

    _mock_client(monkeypatch, handler)
    final_url, status, hops = asyncio.run(resolver.resolve_url("https://example.com/short"))
    assert final_url == "https://example.com/destination"
    assert status == 200
    assert hops == 1


def test_resolve_url_follows_static_javascript_with_mock_http(monkeypatch):
    def handler(request):
        if request.url.path == "/short":
            return httpx.Response(
                200,
                headers={"content-type": "text/html"},
                text='<script>window.location.href="/destination";</script>',
                request=request,
            )
        return httpx.Response(200, text="destination", request=request)

    _mock_client(monkeypatch, handler)
    final_url, status, hops = asyncio.run(resolver.resolve_url("https://example.com/short"))
    assert final_url == "https://example.com/destination"
    assert status == 200
    assert hops == 1


def test_resolve_url_rejects_redirect_loops(monkeypatch):
    def handler(request):
        next_path = "/b" if request.url.path == "/a" else "/a"
        return httpx.Response(302, headers={"location": next_path}, request=request)

    _mock_client(monkeypatch, handler)
    with pytest.raises(resolver.ResolveError, match="vòng lặp"):
        asyncio.run(resolver.resolve_url("https://example.com/a"))



def test_known_shortener_landing_page_is_not_reported_as_resolved(monkeypatch):
    import app.bot as bot

    async def fake_resolve(_url):
        return "https://cuttty.com/RSdDXg", 200, 0

    monkeypatch.setattr(bot, "resolve_url", fake_resolve)
    result = asyncio.run(bot.resolve_one("https://cuttty.com/RSdDXg"))
    assert "Chưa giải được" in result
    assert "HTTP: 200 | Redirect: 0" in result
    assert "Đích:" not in result
