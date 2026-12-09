"""The update pipeline's only door to the network (v2.0 Principle 5).

* Hosts: an allowlist (code hosts, package registries). Anything else is refused and recorded.
* robots.txt: read once per host and obeyed for the identifying user agent (a missing robots.txt allows all).
* Rate limits: a minimum gap between requests per host; a 403/429 answer stops further requests to that host.
* User agent: generic and identifying (no personal data, no project owner's name).
* Cache: every answer is stored under ``world/cache/http/<sha256(url)>.json`` with its URL, date, status and the
  SHA-256 of the body. ``replay`` mode reads only the cache: a URL that is not cached raises ``NotCached``.
* Nothing secret is ever sent: no tokens, no cookies, no authorisation headers.
"""

from __future__ import annotations

import hashlib
import json
import time
import urllib.error
import urllib.request
import re
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

USER_AGENT = "repoforge-world/2.0 (world context engine; research crawler; obeys robots.txt)"
HOSTS = {  # host -> minimum seconds between requests
    "api.github.com": 7.0,  # unauthenticated search: 10 per minute
    "raw.githubusercontent.com": 1.0,
    "github.com": 2.0,
    "registry.npmjs.org": 1.0,
    "crates.io": 1.5,  # crawler policy: at most 1 request per second
    "pypi.org": 1.0,
}


class NotCached(RuntimeError):
    """Replay mode asked for a URL the cache does not hold."""


class Refused(RuntimeError):
    """The host is not allowed, robots.txt disallows the path, or the host told us to stop."""


@dataclass
class Http:
    cache: Path
    mode: str = "live"
    log: list[dict[str, Any]] = field(default_factory=list)
    _last: dict[str, float] = field(default_factory=dict)
    _robots: dict[str, list[tuple[bool, str]]] = field(default_factory=dict)
    _stopped: set[str] = field(default_factory=set)
    opener: Any = None  # tests pass a fake: (url, headers) -> (status, bytes)

    def _key(self, url: str) -> Path:
        return self.cache / "http" / (hashlib.sha256(url.encode()).hexdigest() + ".json")

    def cached(self, url: str) -> dict[str, Any] | None:
        p = self._key(url)
        return json.loads(p.read_text(encoding="utf-8")) if p.is_file() else None

    def _raw(self, url: str) -> tuple[int, bytes]:
        if self.opener is not None:
            return self.opener(url, {"User-Agent": USER_AGENT})
        req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT, "Accept": "application/json, text/*"})
        try:
            with urllib.request.urlopen(req, timeout=30) as r:  # noqa: S310 (the allowlist is checked first)
                return r.status, r.read()
        except urllib.error.HTTPError as e:
            return e.code, e.read() if e.fp else b""

    def _wait(self, host: str) -> None:
        gap = HOSTS[host] - (time.monotonic() - self._last.get(host, -1e9))
        if gap > 0 and self.opener is None:
            time.sleep(gap)
        self._last[host] = time.monotonic()

    def allowed_by_robots(self, url: str) -> bool:
        host = urlsplit(url).hostname or ""
        if host not in self._robots:
            robots = f"https://{host}/robots.txt"
            hit = self.cached(robots)
            if hit is None:
                if self.mode != "live":
                    raise NotCached(robots)
                self._wait(host)
                status, body = self._raw(robots)
                hit = self._store(robots, status, body)
            self._robots[host] = robots_rules(hit["text"]) if hit["status"] == 200 else []
        parts = urlsplit(url)
        return robots_allows(self._robots[host], parts.path + (("?" + parts.query) if parts.query else ""))

    def _store(self, url: str, status: int, body: bytes) -> dict[str, Any]:
        rec = {"url": url, "status": status, "retrieved": datetime.now(UTC).date().isoformat(),
               "sha256": hashlib.sha256(body).hexdigest(), "bytes": len(body),
               "text": body.decode("utf-8", errors="replace")}
        p = self._key(url)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps(rec, sort_keys=True, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
        return rec

    def get(self, url: str) -> dict[str, Any]:
        """``{url, status, retrieved, sha256, bytes, text}``; from the cache when it holds the URL."""
        host = urlsplit(url).hostname or ""
        hit = self.cached(url)
        if hit is not None:
            self.log.append({"url": url, "from": "cache", "status": hit["status"], "sha256": hit["sha256"]})
            return hit
        if self.mode != "live":
            raise NotCached(url)
        if host not in HOSTS:
            self.log.append({"url": url, "refused": "host not on the allowlist"})
            raise Refused(f"host not on the allowlist: {host}")
        if host in self._stopped:
            raise Refused(f"{host} asked us to stop (rate limit)")
        if not self.allowed_by_robots(url):
            self.log.append({"url": url, "refused": "robots.txt"})
            raise Refused(f"robots.txt disallows {urlsplit(url).path}")
        self._wait(host)
        status, body = self._raw(url)
        if status in (403, 429):
            self._stopped.add(host)
            self.log.append({"url": url, "status": status, "stopped": host})
            raise Refused(f"{host} answered {status}: stopping requests to it for this run")
        rec = self._store(url, status, body)
        self.log.append({"url": url, "from": "network", "status": status, "sha256": rec["sha256"]})
        return rec

    def json(self, url: str) -> Any:
        r = self.get(url)
        if r["status"] != 200:
            return None
        try:
            return json.loads(r["text"])
        except ValueError:
            return None


UA_NAME = "repoforge-world"


def robots_rules(text: str) -> list[tuple[bool, str]]:
    """The rules of the group for our user agent (else ``*``), with ``*`` and ``$`` wildcards kept. Text that is not
    a robots file (an API answering in JSON) gives no rules."""
    groups: list[tuple[list[str], list[tuple[bool, str]]]] = []
    agents: list[str] = []
    rules: list[tuple[bool, str]] = []
    last_was_agent = False
    for raw in text.splitlines():
        line = raw.split("#", 1)[0].strip()
        if ":" not in line:
            continue
        k, v = (x.strip() for x in line.split(":", 1))
        k = k.lower()
        if k == "user-agent":
            if not last_was_agent:
                agents, rules = [], []
                groups.append((agents, rules))
            agents.append(v.lower())
            last_was_agent = True
            continue
        last_was_agent = False
        if k in ("allow", "disallow") and groups and v:
            rules.append((k == "allow", v))
    mine = [r for a, r in groups if any(UA_NAME in x for x in a)]
    star = [r for a, r in groups if "*" in a]
    chosen = mine or star
    return [x for r in chosen for x in r]


def _pattern(p: str) -> re.Pattern[str]:
    end = p.endswith("$")
    body = re.escape(p[:-1] if end else p).replace(r"\*", ".*")
    return re.compile(body + ("$" if end else ""))


def robots_allows(rules: list[tuple[bool, str]], path: str) -> bool:
    """Longest matching rule wins; on a tie, allow wins; no match allows."""
    best: tuple[int, bool] | None = None
    for allow, pat in rules:
        if _pattern(pat).match(path):
            key = (len(pat), allow)
            if best is None or key > best:
                best = key
    return True if best is None else best[1]
