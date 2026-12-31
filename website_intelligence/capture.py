"""VAIXLNS native, bounded website snapshot execution adapter."""
from __future__ import annotations

from dataclasses import asdict, dataclass, field
from hashlib import sha256
from html.parser import HTMLParser
from html import escape
from ipaddress import ip_address
from pathlib import Path, PurePosixPath
from urllib.error import HTTPError, URLError
from urllib.parse import urljoin, urlsplit, urlunsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener
import json
import re
import socket
import time
import zipfile


class CaptureDenied(ValueError):
    """Capture rejected by the VAIXLNS safety or scope policy."""


@dataclass(frozen=True)
class CapturePolicy:
    authorized: bool = False
    max_pages: int = 20
    max_resources: int = 250
    max_resource_bytes: int = 5_000_000
    max_total_bytes: int = 50_000_000
    timeout_seconds: float = 12.0
    respect_robots: bool = True
    allowed_origins: tuple[str, ...] = ()
    user_agent: str = "VAIXLNS-WebsiteIntelligence/1.0"

    def validate(self) -> None:
        if not self.authorized:
            raise CaptureDenied("EXPLICIT_AUTHORIZATION_REQUIRED")
        if not 1 <= self.max_pages <= 250:
            raise CaptureDenied("MAX_PAGES_OUT_OF_RANGE")
        if not 1 <= self.max_resources <= 2000:
            raise CaptureDenied("MAX_RESOURCES_OUT_OF_RANGE")
        if not 1024 <= self.max_resource_bytes <= 20_000_000:
            raise CaptureDenied("MAX_RESOURCE_BYTES_OUT_OF_RANGE")
        if self.max_resource_bytes > self.max_total_bytes:
            raise CaptureDenied("RESOURCE_LIMIT_EXCEEDS_TOTAL_LIMIT")
        if not 1 <= self.timeout_seconds <= 60:
            raise CaptureDenied("TIMEOUT_OUT_OF_RANGE")


@dataclass(frozen=True)
class FetchResponse:
    status: int
    final_url: str
    headers: dict[str, str]
    body: bytes


@dataclass
class CaptureReport:
    capture_id: str
    source_url: str
    status: str
    pages: int
    resources: int
    bytes_written: int
    files: list[str] = field(default_factory=list)
    skipped: list[dict[str, str]] = field(default_factory=list)
    manifest_path: str = "manifest.json"
    archive_path: str = "snapshot.zip"

    def to_dict(self) -> dict:
        return asdict(self)


class _NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


class _ReferenceParser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.references: list[tuple[str, str]] = []

    def handle_starttag(self, tag, attrs):
        values = dict(attrs)
        for key in ("src", "poster"):
            if values.get(key):
                self.references.append((key, values[key]))
        href = values.get("href")
        if href:
            rel = (values.get("rel") or "").lower()
            if tag == "link" and any(x in rel for x in ("stylesheet", "icon", "preload", "font")):
                self.references.append(("asset_href", href))
            else:
                self.references.append(("href", href))
        if values.get("srcset"):
            for candidate in values["srcset"].split(","):
                value = candidate.strip().split(" ")[0]
                if value:
                    self.references.append(("srcset", value))
        for value in re.findall(r"url\((?:['\"]?)(.*?)['\"]?\)", values.get("style", ""), re.I):
            if value and not value.startswith("data:"):
                self.references.append(("style", value))


class _HTMLRewriter(HTMLParser):
    def __init__(self, base_url: str, mapping: dict[str, str], output_path: str):
        super().__init__(convert_charrefs=False)
        self.base_url, self.mapping = base_url, mapping
        self.output_path = PurePosixPath(output_path)
        self.parts: list[str] = []

    def _local(self, value: str) -> str:
        try:
            absolute = _normalize_url(urljoin(self.base_url, value))
        except CaptureDenied:
            return value
        target = self.mapping.get(absolute)
        if not target:
            return value
        import posixpath
        return posixpath.relpath(target, self.output_path.parent.as_posix() or ".")

    def _attrs(self, attrs):
        rendered = []
        for key, value in attrs:
            if value is None:
                rendered.append(key)
                continue
            if key.lower() in {"href", "src", "poster"}:
                value = self._local(value)
            elif key.lower() == "srcset":
                entries = []
                for item in value.split(","):
                    bits = item.strip().split()
                    if bits:
                        bits[0] = self._local(bits[0])
                        entries.append(" ".join(bits))
                value = ", ".join(entries)
            elif key.lower() == "style":
                value = re.sub(
                    r"url\((['\"]?)(.*?)\1\)",
                    lambda m: "url(" + m.group(1) + self._local(m.group(2)) + m.group(1) + ")",
                    value, flags=re.I,
                )
            rendered.append(key + '="' + escape(value, quote=True) + '"')
        return (" " + " ".join(rendered)) if rendered else ""

    def handle_starttag(self, tag, attrs):
        self.parts.append("<" + tag + self._attrs(attrs) + ">")

    def handle_startendtag(self, tag, attrs):
        self.parts.append("<" + tag + self._attrs(attrs) + "/>")

    def handle_endtag(self, tag):
        self.parts.append("</" + tag + ">")

    def handle_data(self, data):
        self.parts.append(data)

    def handle_entityref(self, name):
        self.parts.append("&" + name + ";")

    def handle_charref(self, name):
        self.parts.append("&#" + name + ";")

    def handle_comment(self, data):
        self.parts.append("<!--" + data + "-->")

    def handle_decl(self, decl):
        self.parts.append("<!" + decl + ">")


def _normalize_url(url: str) -> str:
    parts = urlsplit(url)
    if parts.scheme not in {"http", "https"} or not parts.hostname:
        raise CaptureDenied("HTTP_URL_REQUIRED")
    if parts.username or parts.password:
        raise CaptureDenied("URL_CREDENTIALS_FORBIDDEN")
    if parts.port and parts.port not in ({80} if parts.scheme == "http" else {443}):
        raise CaptureDenied("NON_STANDARD_PORT_FORBIDDEN")
    return urlunsplit((parts.scheme.lower(), parts.netloc.lower(), parts.path or "/", parts.query, ""))


def _origin(url: str) -> str:
    parts = urlsplit(url)
    return parts.scheme + "://" + parts.netloc


def _safe_host(host: str, resolver=socket.getaddrinfo) -> None:
    if host.lower() == "localhost" or host.endswith(".localhost"):
        raise CaptureDenied("LOCAL_HOST_FORBIDDEN")
    try:
        addresses = [ip_address(host)]
    except ValueError:
        try:
            records = resolver(host, None, type=socket.SOCK_STREAM)
            addresses = [ip_address(record[4][0]) for record in records]
        except Exception as exc:
            raise CaptureDenied("HOST_RESOLUTION_FAILED") from exc
    if not addresses or any(not address.is_global for address in addresses):
        raise CaptureDenied("NON_PUBLIC_ADDRESS_FORBIDDEN")


def _safe_relative_path(url: str, *, page: bool) -> str:
    parts = urlsplit(url)
    host = parts.hostname or "unknown"
    raw = parts.path.lstrip("/")
    if not raw or raw.endswith("/"):
        raw += "index.html"
    path = PurePosixPath(raw)
    if any(part in {"..", "."} for part in path.parts):
        raise CaptureDenied("UNSAFE_PATH")
    if page and not path.suffix:
        raw = str(path / "index.html")
    if parts.query:
        digest = sha256(parts.query.encode()).hexdigest()[:10]
        item = PurePosixPath(raw)
        raw = str(item.with_name(item.stem + "-" + digest + item.suffix))
    return str(PurePosixPath(raw)) if page else str(PurePosixPath("assets") / host / raw)


def _default_fetch(url: str, timeout: float, limit: int, user_agent: str) -> FetchResponse:
    opener = build_opener(_NoRedirect())
    request = Request(url, headers={"User-Agent": user_agent, "Accept": "*/*"})
    try:
        with opener.open(request, timeout=timeout) as response:
            body = response.read(limit + 1)
            if len(body) > limit:
                raise CaptureDenied("RESOURCE_SIZE_LIMIT_EXCEEDED")
            return FetchResponse(response.status, response.geturl(),
                                 {k.lower(): v for k, v in response.headers.items()}, body)
    except HTTPError as exc:
        return FetchResponse(exc.code, url, {k.lower(): v for k, v in exc.headers.items()}, b"")
    except (URLError, TimeoutError, OSError) as exc:
        raise CaptureDenied("FETCH_FAILED") from exc


class WebsiteIntelligence:
    """Bounded static-site capture with local references, manifest and ZIP."""

    def __init__(self, policy: CapturePolicy, *, fetcher=None, resolver=socket.getaddrinfo):
        policy.validate()
        self.policy, self.fetcher, self.resolver = policy, fetcher or _default_fetch, resolver
        self._robots: dict[str, object] = {}

    def _check(self, url: str, root_origin: str) -> str:
        normalized = _normalize_url(url)
        if _origin(normalized) not in {root_origin, *self.policy.allowed_origins}:
            raise CaptureDenied("ORIGIN_OUTSIDE_CAPTURE_SCOPE")
        _safe_host(urlsplit(normalized).hostname or "", self.resolver)
        return normalized

    def _get(self, url: str) -> FetchResponse:
        response = self.fetcher(url, self.policy.timeout_seconds,
                                self.policy.max_resource_bytes, self.policy.user_agent)
        if response.status in {301, 302, 303, 307, 308}:
            raise CaptureDenied("REDIRECT_NOT_FOLLOWED")
        if response.status != 200:
            raise CaptureDenied("HTTP_STATUS_" + str(response.status))
        if len(response.body) > self.policy.max_resource_bytes:
            raise CaptureDenied("RESOURCE_SIZE_LIMIT_EXCEEDED")
        return response

    def _allowed_by_robots(self, url: str, origin: str) -> bool:
        if not self.policy.respect_robots:
            return True
        import urllib.robotparser
        if origin not in self._robots:
            robots_url = origin + "/robots.txt"
            try:
                response = self._get(robots_url)
                parser = urllib.robotparser.RobotFileParser()
                parser.set_url(robots_url)
                parser.parse(response.body.decode("utf-8", errors="replace").splitlines())
                self._robots[origin] = parser
            except CaptureDenied:
                self._robots[origin] = False
        parser = self._robots[origin]
        return False if parser is False else bool(parser.can_fetch(self.policy.user_agent, url))

    def capture(self, source_url: str, output_dir: str | Path) -> CaptureReport:
        root = _normalize_url(source_url)
        root_origin = _origin(root)
        self._check(root, root_origin)
        if not self._allowed_by_robots(root, root_origin):
            raise CaptureDenied("ROBOTS_POLICY_DISALLOWS_CAPTURE")
        output = Path(output_dir)
        output.mkdir(parents=True, exist_ok=True)
        capture_id = "VX-WEB-" + sha256(root.encode()).hexdigest()[:20]
        queue = [root]
        seen_pages: set[str] = set()
        page_bodies: dict[str, tuple[bytes, str]] = {}
        resource_bodies: dict[str, tuple[bytes, str]] = {}
        skipped: list[dict[str, str]] = []
        total = 0

        while queue and len(seen_pages) < self.policy.max_pages:
            page_url = queue.pop(0)
            if page_url in seen_pages:
                continue
            seen_pages.add(page_url)
            try:
                response = self._get(page_url)
                content_type = response.headers.get("content-type", "").lower()
                if "text/html" not in content_type and page_url != root:
                    skipped.append({"url": page_url, "reason": "NOT_HTML"})
                    continue
                total += len(response.body)
                if total > self.policy.max_total_bytes:
                    raise CaptureDenied("TOTAL_CAPTURE_SIZE_LIMIT_EXCEEDED")
                page_bodies[page_url] = (response.body, content_type)
                parser = _ReferenceParser()
                parser.feed(response.body.decode("utf-8", errors="replace"))
                for kind, raw_ref in parser.references:
                    try:
                        candidate = self._check(urljoin(page_url, raw_ref.strip()), root_origin)
                    except CaptureDenied as exc:
                        skipped.append({"url": raw_ref[:500], "reason": str(exc)})
                        continue
                    if kind == "href" and (
                        urlsplit(candidate).path.lower().endswith((".html", ".htm", "/"))
                    ):
                        if candidate not in seen_pages and candidate not in queue and self._allowed_by_robots(candidate, root_origin):
                            queue.append(candidate)
                    elif kind in {"src", "poster", "srcset", "style", "asset_href"}:
                        if candidate not in resource_bodies and len(resource_bodies) < self.policy.max_resources:
                            try:
                                asset = self._get(candidate)
                                total += len(asset.body)
                                if total > self.policy.max_total_bytes:
                                    raise CaptureDenied("TOTAL_CAPTURE_SIZE_LIMIT_EXCEEDED")
                                resource_bodies[candidate] = (asset.body, asset.headers.get("content-type", ""))
                            except CaptureDenied as exc:
                                skipped.append({"url": candidate, "reason": str(exc)})
            except CaptureDenied as exc:
                skipped.append({"url": page_url, "reason": str(exc)})

        mapping = {url: _safe_relative_path(url, page=True) for url in page_bodies}
        mapping.update({url: _safe_relative_path(url, page=False) for url in resource_bodies})
        files: list[str] = []
        for url, (body, _) in page_bodies.items():
            local = mapping[url]
            parser = _HTMLRewriter(url, mapping, local)
            parser.feed(body.decode("utf-8", errors="replace"))
            target = output / local
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text("".join(parser.parts), encoding="utf-8")
            files.append(local)

        for url, (body, content_type) in resource_bodies.items():
            local = mapping[url]
            target = output / local
            target.parent.mkdir(parents=True, exist_ok=True)
            if "text/css" in content_type or target.suffix.lower() == ".css":
                css = body.decode("utf-8", errors="replace")
                def replace_css(match):
                    raw = match.group(2).strip()
                    try:
                        absolute = _normalize_url(urljoin(url, raw))
                    except CaptureDenied:
                        return match.group(0)
                    mapped = mapping.get(absolute)
                    if not mapped:
                        return match.group(0)
                    import posixpath
                    return "url(" + posixpath.relpath(mapped, str(PurePosixPath(local).parent)) + ")"
                css = re.sub(r"url\((['\"]?)(.*?)\1\)", replace_css, css, flags=re.I)
                body = css.encode("utf-8")
            target.write_bytes(body)
            files.append(local)

        manifest = {
            "schema": "vaixlns.website-capture-manifest.v1",
            "capture_id": capture_id,
            "source_url": root,
            "policy": {
                "max_pages": self.policy.max_pages,
                "max_resources": self.policy.max_resources,
                "max_resource_bytes": self.policy.max_resource_bytes,
                "max_total_bytes": self.policy.max_total_bytes,
                "respect_robots": self.policy.respect_robots,
                "allowed_origins": list(self.policy.allowed_origins),
            },
            "status": "complete" if not skipped and not queue else "partial",
            "pages": sorted(page_bodies),
            "resources": sorted(resource_bodies),
            "files": sorted(files),
            "skipped": skipped,
            "content_digest": sha256(json.dumps(
                {name: sha256((output / name).read_bytes()).hexdigest() for name in sorted(files)},
                sort_keys=True, separators=(",", ":")
            ).encode()).hexdigest(),
            "captured_at_epoch": int(time.time()),
        }
        manifest_path = output / "manifest.json"
        manifest_path.write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")
        files.append("manifest.json")
        archive_path = output.with_suffix(".zip")
        with zipfile.ZipFile(archive_path, "w", compression=zipfile.ZIP_DEFLATED) as archive:
            for name in sorted(files):
                archive.write(output / name, arcname=name)
        return CaptureReport(
            capture_id, root, manifest["status"], len(page_bodies), len(resource_bodies),
            total, sorted(files), skipped, str(manifest_path), str(archive_path)
        )
