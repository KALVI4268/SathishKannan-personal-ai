import ipaddress
import re
import socket
from datetime import datetime, timezone
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import parse_qs, unquote, urljoin, urlparse

import httpx

from app.documents import DocumentService

MAX_PAGE_BYTES = 500000


def validate_url(url: str) -> None:
    parsed = urlparse(url)
    if parsed.scheme not in {"http", "https"} or not parsed.hostname:
        raise ValueError("Only public HTTP and HTTPS URLs are allowed.")
    try:
        addresses = socket.getaddrinfo(parsed.hostname, parsed.port or 443, type=socket.SOCK_STREAM)
    except socket.gaierror as error:
        raise ValueError("URL host could not be resolved.") from error
    for address in addresses:
        ip = ipaddress.ip_address(address[4][0])
        if ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_reserved or ip.is_multicast:
            raise ValueError("Private, local, and non-public addresses are blocked.")


class PageParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.title = ""
        self.text = []
        self.links = []
        self.publication_date = None
        self._in_title = False
        self._skip = 0

    def handle_starttag(self, tag, attrs):
        attributes = dict(attrs)
        if tag in {"script", "style"}:
            self._skip += 1
        if tag == "title":
            self._in_title = True
        if tag == "meta":
            key = attributes.get("property") or attributes.get("name")
            if key in {"article:published_time", "date", "publishdate"}:
                self.publication_date = attributes.get("content")
        if tag == "a" and attributes.get("href"):
            self.links.append(attributes["href"])

    def handle_endtag(self, tag):
        if tag in {"script", "style"} and self._skip:
            self._skip -= 1
        if tag == "title":
            self._in_title = False

    def handle_data(self, data):
        if self._skip:
            return
        if self._in_title:
            self.title += data
        else:
            self.text.append(data)


def parse_html(html: str) -> dict:
    parser = PageParser()
    parser.feed(html)
    return {
        "title": parser.title.strip(),
        "text": " ".join(" ".join(parser.text).split()),
        "links": parser.links,
        "publication_date": parser.publication_date,
    }


class ResearchService:
    def __init__(self):
        self.summarizer = DocumentService(Path("."))

    async def fetch_page(self, url: str) -> dict:
        current = url
        async with httpx.AsyncClient(timeout=15, follow_redirects=False) as client:
            for _ in range(4):
                validate_url(current)
                async with client.stream("GET", current) as response:
                    if response.status_code in {301, 302, 303, 307, 308}:
                        current = urljoin(current, response.headers.get("location", ""))
                        continue
                    response.raise_for_status()
                    content_type = response.headers.get("content-type", "")
                    if "text/html" not in content_type and "text/plain" not in content_type:
                        raise ValueError("Only HTML and plain-text pages are supported.")
                    chunks = []
                    total = 0
                    async for chunk in response.aiter_bytes():
                        total += len(chunk)
                        if total > MAX_PAGE_BYTES:
                            raise ValueError("Page exceeds the 500 KB research limit.")
                        chunks.append(chunk)
                    raw = b"".join(chunks).decode("utf-8", errors="replace")
                    if "text/html" in content_type:
                        parsed = parse_html(raw)
                    else:
                        parsed = {"title": current, "text": raw, "links": [], "publication_date": None}
                    return {
                        "url": current,
                        "title": parsed["title"] or current,
                        "text": parsed["text"],
                        "publication_date": parsed["publication_date"],
                        "retrieved_at": datetime.now(timezone.utc).isoformat(),
                        "verified": True,
                        "verification": "HTTP 200; publication date unknown" if not parsed["publication_date"] else "HTTP 200; publication date reported by page",
                    }
        raise ValueError("Too many redirects.")

    async def search(self, query: str) -> list[dict]:
        endpoint = "https://html.duckduckgo.com/html/"
        validate_url(endpoint)
        async with httpx.AsyncClient(timeout=15) as client:
            response = await client.get(endpoint, params={"q": query})
            response.raise_for_status()
        pattern = re.compile(r'class="result__a"[^>]*href="([^"]+)"[^>]*>(.*?)</a>', re.DOTALL)
        results = []
        for href, title_html in pattern.findall(response.text):
            title = re.sub(r"<.*?>", "", title_html).strip()
            if "uddg=" in href:
                target = unquote(parse_qs(urlparse(href).query).get("uddg", [""])[0])
            else:
                target = href
            if target.startswith("http") and target not in {item["url"] for item in results}:
                results.append({"title": title or target, "url": target})
            if len(results) >= 5:
                break
        return results

    async def run_research(self, query: str) -> dict:
        results = await self.search(query)
        sources = []
        texts = []
        for result in results[:3]:
            try:
                page = await self.fetch_page(result["url"])
                texts.append(page["text"])
                sources.append(
                    {
                        "title": page["title"],
                        "url": page["url"],
                        "publication_date": page["publication_date"],
                        "retrieved_at": page["retrieved_at"],
                        "verified": page["verified"],
                        "verification": page["verification"],
                        "text_preview": page["text"][:500],
                    }
                )
            except Exception as error:
                sources.append(
                    {
                        "title": result["title"],
                        "url": result["url"],
                        "verified": False,
                        "verification": f"Could not verify: {error}",
                    }
                )
        summary = self.summarizer.summarize(" ".join(texts), 3) if texts else "No verified page text was retrieved."
        return {
            "query": query,
            "sources": sources,
            "summary": summary,
            "disclaimer": "AI-generated extractive summary. Verified means the page was fetched successfully; important claims still require independent verification.",
        }
