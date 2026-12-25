from __future__ import annotations

from urllib.parse import urlsplit

# Classification is informational. All domains use the same safe HTTP redirect resolver.
KNOWN_SERVICES = {
    "link4m.com": "Link4M",
    "link4m.net": "Link4M",
    "ouo.io": " ouo.io",
    "ouo.press": "ouo.press",
    "shrinkme.io": "ShrinkMe",
    "shorte.st": "Shorte.st",
    "linkvertise.com": "Linkvertise",
    "work.ink": "Work.ink",
    "fc.lc": "FC.LC",
    "clk.sh": "Clk.sh",
    "exe.io": "Exe.io",
    "adf.ly": "AdFly",
    "bit.ly": "Bitly",
    "tinyurl.com": "TinyURL",
    "t.co": "X/Twitter short link",
}


def classify_url(url: str) -> str:
    try:
        host = (urlsplit(url).hostname or "").lower().rstrip(".")
    except ValueError:
        return "Không xác định"
    for domain, label in KNOWN_SERVICES.items():
        if host == domain or host.endswith("." + domain):
            return label.strip()
    return "Link rút gọn / URL thông thường"
