"""Stage 1 step 2: peer discovery by code (GitHub search and package registries), manual peers, and code's ranking.

Every candidate is confirmed to exist by an API answer (a GitHub search hit, a GitHub repository lookup, or a registry
record that names a GitHub repository). Ranking is code: similarity of the candidate's description, topics and README
terms to the domain's profile (its description and its capabilities' wording), plus popularity, with every part
recorded. Candidates already in the domain, forks, archived repositories and lists ("awesome-...") are left out with
the reason.
"""

from __future__ import annotations

import math
import re
from dataclasses import asdict, dataclass, field
from datetime import date, timedelta
from typing import Any
from urllib.parse import quote, urlsplit

from repoforge.world.update.net import Http, NotCached, Refused

STOP = frozenset("""a an and are as at be by can for from has have in into is it its of on or that the this to with
without when which will your you their them then than these those also any all each more most other such only not
library libraries package packages tool tools support supports supported using used use based simple fast small""".split())

#: GitHub's language names for the world's language ids
GH_LANG = {"python": "Python", "typescript": "TypeScript", "javascript": "JavaScript", "rust": "Rust", "go": "Go",
           "java": "Java", "c#": "C#", "c++": "C++", "c": "C", "ruby": "Ruby", "php": "PHP", "kotlin": "Kotlin",
           "swift": "Swift", "haskell": "Haskell", "scala": "Scala", "elixir": "Elixir"}
LANG_OF_GH = {v.lower(): k for k, v in GH_LANG.items()}


def words(text: str) -> list[str]:
    return [w for w in re.findall(r"[a-z][a-z0-9+#]{1,}", text.lower()) if w not in STOP]


def jaccard(a: set[str], b: set[str]) -> float:
    return len(a & b) / len(a | b) if a and b else 0.0


@dataclass
class Candidate:
    full_name: str  # owner/repo on GitHub
    language: str  # the world's language id ("" when GitHub names none we map)
    found_by: list[str] = field(default_factory=list)  # "github:<query>", "npm:<text>", "crates:<q>", "person"
    confirmed_by: str = ""  # the API answer that shows it exists
    description: str = ""
    topics: list[str] = field(default_factory=list)
    stars: int = 0
    pushed: str = ""
    fork: bool = False
    archived: bool = False
    package: str | None = None
    readme_terms: list[str] = field(default_factory=list)
    score: dict[str, float] = field(default_factory=dict)
    kept: bool = False
    reason: str = ""
    proposed_by: str = "discovery code"
    # who typed a peer named on the command line or the page (C3: --entered-by); "" for discovered ones and old runs.
    # proposed_by stays "person" as the marker the ranking relies on; the records and provenance name entered_by.
    entered_by: str = ""

    @property
    def url(self) -> str:
        return f"https://github.com/{self.full_name}"


def domain_profile(domain: dict[str, Any], caps: list[dict[str, Any]]) -> set[str]:
    text = " ".join([domain.get("name", ""), domain.get("description", "")] +
                    [c["name"] + " " + c.get("description", "") for c in caps])
    return set(words(text))


def topic_guesses(domain_name: str) -> list[str]:
    """``date parsing`` -> ``date-parsing``, ``date-parser``."""
    base = re.sub(r"[^a-z0-9]+", "-", domain_name.lower()).strip("-")
    out = [base]
    if base.endswith("ing"):
        out.append(base[:-3] + "er")
    return list(dict.fromkeys(out))


NAME_STOP = {"and", "or", "of", "the", "for", "in", "to", "a", "an", "with", "on"}


def us_spelling(w: str) -> str:
    for a, b in (("isation", "ization"), ("ised", "ized"), ("iser", "izer"), ("ising", "izing"), ("ise", "ize")):
        if w.endswith(a):
            return w[: -len(a)] + b
    return w


def search_terms(domain_name: str) -> tuple[str, list[str]]:
    """Discovery v2: the head word and the queries built from a domain name. ``YAML parsing and serialisation`` ->
    ``yaml``, [``yaml parsing serialization``, ``yaml parser``, ``yaml serialization``]; ``date parsing`` ->
    ``date``, [``date parsing``, ``date parser``]."""
    words = [us_spelling(w) for w in re.findall(r"[a-z0-9+#-]+", domain_name.lower()) if w not in NAME_STOP]
    head = words[0] if words else domain_name.lower()
    qs = [" ".join(words)]
    ing = next((w for w in words[1:] if w.endswith("ing")), None)
    if ing:
        qs.append(f"{head} {ing[:-3]}er")
    if len(words) > 2:
        qs.append(f"{head} {words[-1]}")
    return head, list(dict.fromkeys(qs))


def topic_guesses_v2(domain_name: str) -> list[str]:
    head, qs = search_terms(domain_name)
    out = topic_guesses(domain_name) + [re.sub(r"[^a-z0-9]+", "-", q).strip("-") for q in qs[1:]] + [head]
    return list(dict.fromkeys(out))


def reason_kind(reason: str) -> str:
    """Discovery v2: a drop reason's category, for the counts (v1 keyed them by the first word)."""
    for prefix, kind in (("README closer to", "README closer to another domain"),
                         ("not among the", "not in the README pool"), ("relevant, below", "relevant, below the top N"),
                         ("fewer than", "too few stars"), ("README missing", "README missing or too short")):
        if reason.startswith(prefix):
            return kind
    return reason.split(" (")[0]


def _from_repo(item: dict[str, Any], how: str) -> Candidate:
    return Candidate(full_name=item["full_name"], language=LANG_OF_GH.get((item.get("language") or "").lower(), ""),
                     found_by=[how], confirmed_by="api.github.com search",
                     description=item.get("description") or "", topics=sorted(item.get("topics") or []),
                     stars=int(item.get("stargazers_count") or 0), pushed=(item.get("pushed_at") or "")[:10],
                     fork=bool(item.get("fork")), archived=bool(item.get("archived")))


def github_search(http: Http, domain_name: str, languages: list[str], today: date, min_stars: int,
                  log: list[dict[str, Any]], v: int = 1) -> list[Candidate]:
    since = (today - timedelta(days=730)).isoformat()
    queries: list[str] = []
    for t in (topic_guesses_v2(domain_name) if v >= 2 else topic_guesses(domain_name)):
        queries.append(f"topic:{t} stars:>={min_stars} pushed:>={since} fork:false archived:false")
    texts = search_terms(domain_name)[1] if v >= 2 else [domain_name]
    for lang in languages:
        gh = GH_LANG.get(lang)
        if gh:
            for text in texts:
                queries.append(f"{text} in:name,description,topics language:\"{gh}\" stars:>={min_stars} "
                               f"pushed:>={since} fork:false archived:false")
    out: list[Candidate] = []
    for q in queries:
        url = f"https://api.github.com/search/repositories?q={quote(q)}&sort=stars&order=desc&per_page=30"
        try:
            data = http.json(url)
        except (Refused, NotCached) as exc:
            log.append({"query": q, "error": str(exc)})
            continue
        items = (data or {}).get("items") or []
        log.append({"query": q, "hits": len(items)})
        out.extend(_from_repo(i, f"github:{q}") for i in items)
    return out


def _github_of(url: str | None) -> str | None:
    if not url:
        return None
    m = re.search(r"github\.com[/:]([A-Za-z0-9_.-]+)/([A-Za-z0-9_.-]+?)(?:\.git)?(?:[/#?].*)?$", url)
    return f"{m.group(1)}/{m.group(2)}" if m else None


def npm_search(http: Http, domain_name: str, log: list[dict[str, Any]], v: int = 1) -> list[Candidate]:
    out = []
    for t in (topic_guesses_v2(domain_name)[-2:] if v >= 2 else topic_guesses(domain_name)[:2]):
        url = f"https://registry.npmjs.org/-/v1/search?text=keywords:{quote(t)}&size=20"
        try:
            data = http.json(url)
        except (Refused, NotCached) as exc:
            log.append({"registry": "npm", "text": t, "error": str(exc)})
            continue
        objs = (data or {}).get("objects") or []
        log.append({"registry": "npm", "text": t, "hits": len(objs)})
        for o in objs:
            pkg = o.get("package") or {}
            gh = _github_of((pkg.get("links") or {}).get("repository"))
            if gh:
                out.append(Candidate(full_name=gh, language="javascript", found_by=[f"npm:keywords:{t}"],
                                     confirmed_by="registry.npmjs.org record", description=pkg.get("description") or "",
                                     topics=sorted(pkg.get("keywords") or [])[:20], package=pkg.get("name")))
    return out


def crates_search(http: Http, domain_name: str, log: list[dict[str, Any]], v: int = 1) -> list[Candidate]:
    out = []
    for t in (search_terms(domain_name)[1][-1:] if v >= 2 else topic_guesses(domain_name)[:1]):
        url = f"https://crates.io/api/v1/crates?q={quote(t.replace('-', ' '))}&per_page=20&sort=downloads"
        try:
            data = http.json(url)
        except (Refused, NotCached) as exc:
            log.append({"registry": "crates", "q": t, "error": str(exc)})
            continue
        crates = (data or {}).get("crates") or []
        log.append({"registry": "crates", "q": t, "hits": len(crates)})
        for c in crates:
            gh = _github_of(c.get("repository"))
            if gh:
                out.append(Candidate(full_name=gh, language="rust", found_by=[f"crates:{t}"],
                                     confirmed_by="crates.io record", description=c.get("description") or "",
                                     package=c.get("name")))
    return out


def confirm_registry(http: Http, cands: list[Candidate], min_stars: int, log: list[dict[str, Any]],
                     limit: int = 20) -> None:
    """Discovery v2: a registry find (npm, crates.io) counts only after a GitHub lookup shows it exists, is not a fork
    or archived, and has at least ``min_stars`` stars (v1 kept registry finds with no star count)."""
    reg = [c for c in cands if c.stars == 0 and c.confirmed_by.endswith("record") and not c.reason]
    for n, c in enumerate(reg):
        if n >= limit:
            c.reason = f"registry find beyond the first {limit} (not looked up)"
            continue
        item = lookup(http, c.full_name)
        if not item:
            c.reason = "registry find not confirmed by a GitHub lookup"
            continue
        c.stars = int(item.get("stargazers_count") or 0)
        c.fork, c.archived = bool(item.get("fork")), bool(item.get("archived"))
        c.pushed = (item.get("pushed_at") or "")[:10]
        c.confirmed_by += " + api.github.com repository lookup"
        if c.stars < min_stars:
            c.reason = f"fewer than {min_stars} stars ({c.stars}, GitHub lookup)"
    log.append({"registry_lookups": min(len(reg), limit)})


def lookup(http: Http, full_name: str) -> dict[str, Any] | None:
    try:
        return http.json(f"https://api.github.com/repos/{full_name}")
    except (Refused, NotCached):
        return None


def manual(http: Http, names: list[str], log: list[dict[str, Any]], entered_by: str = "") -> list[Candidate]:
    """``--peers``: ``owner/repo`` or a GitHub URL. Each is looked up; one that does not exist is recorded, not kept.
    ``entered_by``: who typed the names (C3); "" in runs recorded before it."""
    out = []
    for raw in names:
        gh = _github_of(raw) or (raw.strip("/") if re.fullmatch(r"[\w.-]+/[\w.-]+", raw.strip("/")) else None)
        if gh is None:
            log.append({"peer": raw, "error": "give owner/repo or a GitHub URL"})
            continue
        item = lookup(http, gh)
        if not item or "full_name" not in item:
            log.append({"peer": raw, "error": "not found by the GitHub API"})
            out.append(Candidate(full_name=gh, language="", found_by=["person"], proposed_by="person",
                                 reason="not found by the GitHub API", entered_by=entered_by))
            continue
        c = _from_repo(item, "person")
        c.confirmed_by, c.proposed_by = "api.github.com repository lookup", "person"
        c.entered_by = entered_by
        out.append(c)
    return out


def merge_candidates(cands: list[Candidate]) -> list[Candidate]:
    by: dict[str, Candidate] = {}
    for c in cands:
        k = c.full_name.lower()
        if k not in by:
            by[k] = c
            continue
        b = by[k]
        b.found_by = sorted(set(b.found_by) | set(c.found_by))
        if c.proposed_by == "person":
            b.proposed_by = "person"
            b.entered_by = b.entered_by or c.entered_by
        for f in ("description", "language", "package", "pushed"):
            if not getattr(b, f) and getattr(c, f):
                setattr(b, f, getattr(c, f))
        b.topics = sorted(set(b.topics) | set(c.topics))
        b.stars = max(b.stars, c.stars)
        if "search" in c.confirmed_by or "lookup" in c.confirmed_by:
            b.confirmed_by = c.confirmed_by
    return sorted(by.values(), key=lambda c: c.full_name.lower())


class Profiles:
    """TF-IDF over the cached READMEs of every library in the world: one centroid per domain. A candidate is
    relevant to a domain when its README is closer to that domain's libraries than to any other domain's."""

    def __init__(self, docs: dict[str, list[str]], domains_of: dict[str, list[str]]) -> None:
        n = len(docs) or 1
        df: dict[str, int] = {}
        for ws in docs.values():
            for w in set(ws):
                df[w] = df.get(w, 0) + 1
        self.idf = {w: math.log((n + 1) / (c + 1)) + 1 for w, c in df.items()}
        self.centroids: dict[str, dict[str, float]] = {}
        members: dict[str, list[dict[str, float]]] = {}
        for app, ws in docs.items():
            v = self.vec(ws)
            for d in domains_of.get(app, []):
                members.setdefault(d, []).append(v)
        for d, vs in members.items():
            c: dict[str, float] = {}
            for v in vs:
                for w, x in v.items():
                    c[w] = c.get(w, 0.0) + x / len(vs)
            self.centroids[d] = _unit(c)
        self.size = {d: len(v) for d, v in members.items()}

    def vec(self, ws: list[str]) -> dict[str, float]:
        tf: dict[str, float] = {}
        for w in ws:
            tf[w] = tf.get(w, 0) + 1
        return _unit({w: (1 + math.log(c)) * self.idf.get(w, math.log(len(self.idf) + 1) + 1) for w, c in tf.items()})

    def seed(self, domain: str, ws: list[str]) -> None:
        """Discovery v3: a domain with no libraries yet gets a centroid from its own definition (name, description,
        in-scope list). Such a short text is never "closest" against centroids built from whole READMEs, so the
        caller ranks by this score alone (``rank(..., seeded=True)``) instead of applying the closeness test."""
        if domain not in self.centroids:
            self.centroids[domain] = _unit(self.vec(ws))
            self.size[domain] = 0

    def scores(self, ws: list[str]) -> dict[str, float]:
        v = self.vec(ws)
        return {d: round(sum(x * c.get(w, 0.0) for w, x in v.items()), 4) for d, c in self.centroids.items()}


def _unit(v: dict[str, float]) -> dict[str, float]:
    n = math.sqrt(sum(x * x for x in v.values())) or 1.0
    return {k: x / n for k, x in v.items()}


def readme_text(http: Http, full_name: str) -> str:
    for name in ("README.md", "README.rst", "README", "readme.md"):
        try:
            r = http.get(f"https://raw.githubusercontent.com/{full_name}/HEAD/{name}")
        except (Refused, NotCached):
            return ""
        if r["status"] == 200:
            return r["text"][:40000]
    return ""


def readme_terms(http: Http, full_name: str) -> list[str]:
    for name in ("README.md", "README.rst", "README"):
        try:
            r = http.get(f"https://raw.githubusercontent.com/{full_name}/HEAD/{name}")
        except (Refused, NotCached):
            return []
        if r["status"] == 200:
            ws = words(r["text"][:20000])
            freq: dict[str, int] = {}
            for w in ws:
                freq[w] = freq.get(w, 0) + 1
            return sorted(freq, key=lambda w: (-freq[w], w))[:80]
    return []


def rank(http: Http, cands: list[Candidate], profile: set[str], existing_repos: set[str], top_n: int,
         readme_pool: int, profiles: Profiles | None = None, domain: str = "", seeded: bool = False) -> list[Candidate]:
    """Exclusions, then relevance and score. With ``profiles`` (the normal case), the README decides relevance: a
    candidate is kept only if its README is closer (TF-IDF cosine) to this domain's libraries than to any other
    domain's, and score = 0.70 README similarity + 0.15 text + 0.15 popularity. Without it (tests), the v2.0 first
    formula is used. Manual peers are always kept if they exist; the rest fill up to ``top_n``; ties break by name."""
    pool = []
    for c in cands:
        name = c.full_name.split("/")[-1].lower()
        if c.full_name.lower() in existing_repos:
            c.reason = "already in the world"
        elif c.reason:
            pass
        elif c.fork or c.archived:
            c.reason = "fork or archived"
        elif "awesome" in name or name.endswith(("-list", "-lists")):
            c.reason = "a list, not a library"
        elif not c.language and c.proposed_by != "person":
            c.reason = "language not one the world knows (or not given by the API)"
        else:
            pool.append(c)
    for c in pool:
        text = set(words(c.description + " " + " ".join(t.replace("-", " ") for t in c.topics)))
        c.score = {"text": round(min(jaccard(text, profile) * 4, 1.0), 4) if text else 0.0,
                   "popularity": round(min(1.0, math.log10(max(c.stars, 1)) / 5), 4)}
    pool.sort(key=lambda c: (-(c.proposed_by == "person"), -(c.score["text"] + c.score["popularity"]),
                             c.full_name.lower()))
    relevant = []
    for c in pool[:readme_pool] + [x for x in pool[readme_pool:] if x.proposed_by == "person"]:
        if profiles is None:
            c.readme_terms = readme_terms(http, c.full_name)
            c.score["readme"] = round(min(jaccard(set(c.readme_terms), profile) * 4, 1), 4)
            c.score["total"] = round(0.45 * c.score["text"] + 0.35 * c.score["readme"] + 0.20 * c.score["popularity"], 4)
            relevant.append(c)
            continue
        ws = words(readme_text(http, c.full_name))
        if len(ws) < 50:
            c.reason = "README missing or too short to judge"
            continue
        sc = profiles.scores(ws)
        best = max(sc, key=lambda d: (sc[d], d))
        c.score["readme"] = sc.get(domain, 0.0)
        c.score["closest_domain"] = best  # type: ignore[assignment]
        c.score["total"] = round(0.70 * c.score["readme"] + 0.15 * c.score["text"] + 0.15 * c.score["popularity"], 4)
        if best != domain and c.proposed_by != "person" and not seeded:
            c.reason = f"README closer to {best} ({sc[best]}) than to this domain ({sc.get(domain, 0.0)})"
            continue
        relevant.append(c)
    for c in pool[readme_pool:]:
        if c.proposed_by != "person":
            c.reason = f"not among the {readme_pool} best by text and popularity (README not read)"
    relevant.sort(key=lambda c: (-(c.proposed_by == "person"), -c.score["total"], c.full_name.lower()))
    n = 0
    for c in relevant:
        if c.proposed_by == "person":
            c.kept, c.reason = True, f"named by {named_by(c.entered_by)}"
            continue
        if n < top_n:
            c.kept, c.reason = True, f"rank {n + 1} of {len(relevant)} relevant"
            n += 1
        else:
            c.reason = f"relevant, below the top {top_n}"
    return cands


def named_by(entered_by: str) -> str:
    """The words for who named a peer: a person (old runs, the page, ``--entered-by person``) or the session."""
    return "a person" if entered_by in ("", "person") else entered_by


def as_rows(cands: list[Candidate]) -> list[dict[str, Any]]:
    # entered_by only when set: runs recorded before C3 keep their exact rows
    return [{k: v for k, v in asdict(c).items() if k != "entered_by" or v} | {"url": c.url} for c in cands]


def host_of(url: str) -> str:
    return urlsplit(url).hostname or ""
