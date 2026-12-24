"""Read a recipe from a web page."""

import ipaddress
import os
import re
import socket
from html import unescape
from urllib.parse import urljoin, urlsplit

import httpx

MAX_BYTES = 12_000_000
MAX_REDIRECTS = 5
HEADERS = {
    # A plain name: some sites let this in but refuse apps that half-pose as a browser.
    "User-Agent": "MealTimeline/1.0",
    "Accept-Language": "en-US,en;q=0.9",
}
PAGE = "text/html,application/xhtml+xml"
PASTE = "Copy its ingredients and instructions into the boxes below instead."


class LinkError(Exception):
    """A problem worth telling the person about, in words they can act on."""


def _check_address(url: str) -> None:
    """Only visit public web sites, never devices on the home network."""
    try:
        parts = urlsplit(url)
        host, port = parts.hostname, parts.port
    except ValueError:
        parts, host, port = None, None, None
    if not host or parts.scheme not in ("http", "https"):
        raise LinkError("That doesn’t look like a web link. It should start with https://")
    try:
        found = [str(ipaddress.ip_address(host))]
    except ValueError:
        if os.environ.get("HTTPS_PROXY") or os.environ.get("https_proxy"):
            if host == "localhost" or "." not in host:
                raise LinkError("That link points to a device on your own network, not a recipe site.") from None
            return  # the proxy looks the name up, so there is nothing to check here
        try:
            found = [a[4][0] for a in socket.getaddrinfo(host, port or 443, type=socket.SOCK_STREAM)]
        except (OSError, UnicodeError):
            raise LinkError(f"There is no site at {host}. Check the link for typos.") from None
    if not all(ipaddress.ip_address(a.split("%")[0]).is_global for a in found):
        raise LinkError("That link points to a device on your own network, not a recipe site.")


def _get(url: str, accept: str, transport: httpx.BaseTransport | None) -> tuple[httpx.Response, bytes, str]:
    """Return (reply, body, final address), checking every address on the way."""
    try:
        with httpx.Client(headers={**HEADERS, "Accept": accept}, timeout=15, transport=transport) as client:
            for _ in range(MAX_REDIRECTS + 1):
                _check_address(url)
                with client.stream("GET", url) as reply:
                    if reply.is_redirect:
                        url = urljoin(url, reply.headers["location"])
                        continue
                    _check_status(reply.status_code, urlsplit(url).hostname)
                    if accept == PAGE and "html" not in reply.headers.get("content-type", "html"):
                        raise LinkError(f"That link is a file, not a recipe page. {PASTE}")
                    body = b""
                    for chunk in reply.iter_bytes():
                        body += chunk
                        if len(body) > MAX_BYTES:
                            raise LinkError(f"That page is too big to read. {PASTE}")
                    return reply, body, url
    except httpx.TimeoutException:
        raise LinkError(f"The site took too long to answer. Try again, or: {PASTE[0].lower()}{PASTE[1:]}") from None
    except (httpx.HTTPError, httpx.InvalidURL):
        raise LinkError(f"Couldn’t connect to that site. {PASTE}") from None
    raise LinkError(f"That link keeps forwarding to other pages. {PASTE}")


def fetch(url: str, transport: httpx.BaseTransport | None = None) -> tuple[str, str]:
    """Return (html, final address)."""
    reply, body, url = _get(url, PAGE, transport)
    return body.decode(reply.encoding or "utf-8", "replace"), url


def download(url: str, transport: httpx.BaseTransport | None = None) -> bytes:
    """Return the picture at this address."""
    return _get(url, "image/avif,image/webp,image/jpeg,image/png,image/*;q=0.8", transport)[1]


def _check_status(status: int, host: str | None) -> None:
    if status in (401, 402, 403, 406, 429, 451, 503):
        raise LinkError(f"{host} doesn’t let apps read its pages. {PASTE}")
    if status in (404, 410):
        raise LinkError("That page doesn’t exist any more. Check the link.")
    if status >= 400:
        raise LinkError(f"{host} answered with an error ({status}). Try again later. {PASTE}")


def _tidy(text) -> str:
    text = re.sub(r"<[^>]+>", " ", unescape(str(text or "")))
    return re.sub(r"[^\S\n]+", " ", text).strip()


def find_picture(html: str, url: str) -> str:
    """The web address of the recipe's main picture, or "" if the page names none."""
    from bs4 import BeautifulSoup
    from recipe_scrapers import scrape_html

    try:
        found = scrape_html(html, org_url=url, supported_only=False).image()
    except Exception:
        found = None
    if not found:
        # The picture the page offers when it's shared.
        tag = BeautifulSoup(html, "html.parser").find("meta", property="og:image")
        found = tag.get("content") if tag else None
    return urljoin(url, found.strip()) if isinstance(found, str) and found.strip() else ""


def find_labels(html: str, url: str) -> dict:
    """Who the recipe is by, and its style of cooking. "" where the page doesn't say."""
    from recipe_scrapers import scrape_html

    def ask(name):
        try:
            found = _tidy(getattr(page, name)()).replace("\n", " ")
        except Exception:
            return ""
        return "" if "://" in found else found

    try:
        page = scrape_html(html, org_url=url, supported_only=False)
    except Exception:
        return {"chef": "", "style": ""}
    styles = [s.strip() for s in ask("cuisine").split(",")]
    return {"chef": (ask("author") or ask("site_name"))[:80].strip(), "style": ", ".join(dict.fromkeys(filter(None, styles)))[:80].strip(", ")}


def read_page(html: str, url: str) -> dict:
    """Find the recipe in a page. Pasting text gives the same fields."""
    from recipe_scrapers import scrape_html  # slow to load, so only when needed

    def ask(name, default):
        # Any one field may be missing or malformed without spoiling the others.
        try:
            return getattr(page, name)() or default
        except Exception:
            return default

    try:
        page = scrape_html(html, org_url=url, supported_only=False)
    except Exception:
        raise LinkError(f"No recipe found on that page. {PASTE}") from None

    lines = []
    for group in ask("ingredient_groups", []):
        if group.purpose:
            lines.append(_tidy(group.purpose).rstrip(":") + ":")
        lines += [_tidy(i) for i in group.ingredients]
    lines = lines or [_tidy(i) for i in ask("ingredients", [])]
    instructions = "\n".join(filter(None, (_tidy(s) for s in ask("instructions_list", []))))
    instructions = instructions or _tidy(ask("instructions", ""))
    if not lines and not instructions:
        raise LinkError(f"No recipe found on that page. {PASTE}")
    count = re.search(r"\d+(?:\.\d+)?", str(ask("yields", "")))
    servings = float(count[0]) if count else None
    return {
        "title": _tidy(ask("title", "")).replace("\n", " ")[:120],
        "servings": servings if servings and servings <= 500 else None,
        "ingredients": "\n".join(filter(None, lines)),
        "instructions": instructions,
        "source": url,
    }


def import_link(url: str) -> dict:
    url = url.strip()
    if "://" not in url:
        url = f"https://{url}"
    html, final = fetch(url)
    return {**read_page(html, final), "picture": find_picture(html, final), **find_labels(html, final)}
