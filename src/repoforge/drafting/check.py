"""``repoforge config check``: which drafting backends are configured, reachable and have the chosen model.

Only free metadata endpoints are called: Ollama ``/api/version``, ``/api/tags`` and ``/api/show``,
Gemini ``GET /v1beta/models`` and Anthropic ``GET /v1/models``. No generation call is made. Model
names are checked against the provider's own list, never guessed. Secret values are never
printed: keys show as ``set``/``missing``, and the tunnel URL as ``scheme://host#<hash>``.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any

from repoforge.drafting import http
from repoforge.drafting.redact import Redactor, redact_url
from repoforge.drafting.settings import PAID_BACKENDS, LoadedSettings

GEMINI_MODELS_URL = "https://generativelanguage.googleapis.com/v1beta/models"
ANTHROPIC_MODELS_URL = "https://api.anthropic.com/v1/models"
ANTHROPIC_VERSION = "2023-06-01"
PROBE_TIMEOUT_S = 20.0


@dataclass
class BackendStatus:
    name: str
    in_chain: bool
    paid: bool
    configured: bool
    missing: list[str] = field(default_factory=list)
    settings: dict[str, str] = field(default_factory=dict)  # already redacted
    reachable: bool | None = None  # None: not checked
    reach_detail: str = ""
    model: str | None = None
    model_exists: bool | None = None
    model_detail: dict[str, Any] = field(default_factory=dict)
    problems: list[str] = field(default_factory=list)

    @property
    def ready(self) -> bool:
        if self.name == "replay":
            return True
        return bool(self.configured and self.reachable and self.model_exists)


def _set(value: object) -> str:
    return "set" if value else "missing"


def ollama_headers(s: Any) -> dict[str, str]:
    """Cloudflare Access service-token headers, only when both halves are set."""
    if s.ollama_cf_access_client_id and s.ollama_cf_access_client_secret:
        return {"CF-Access-Client-Id": s.ollama_cf_access_client_id.get_secret_value(),
                "CF-Access-Client-Secret": s.ollama_cf_access_client_secret.get_secret_value()}
    return {}


def ollama_headers2(s: Any) -> dict[str, str]:
    """Access headers for the second server: its own pair if set; the first server's pair only when both
    servers share a parent domain (one tunnel's credentials are never sent to an unrelated host)."""
    from urllib.parse import urlsplit

    if s.ollama_cf_access_client_id2 and s.ollama_cf_access_client_secret2:
        return {"CF-Access-Client-Id": s.ollama_cf_access_client_id2.get_secret_value(),
                "CF-Access-Client-Secret": s.ollama_cf_access_client_secret2.get_secret_value()}
    if s.ollama_base_url and s.ollama_base_url2:
        h1 = urlsplit(s.ollama_base_url.get_secret_value()).hostname or ""
        h2 = urlsplit(s.ollama_base_url2.get_secret_value()).hostname or ""
        if h1 and h1.split(".")[-2:] == h2.split(".")[-2:]:
            return ollama_headers(s)
    return {}


def _ollama(st: BackendStatus, loaded: LoadedSettings, network: bool) -> None:
    s = loaded.settings
    url = s.ollama_base_url.get_secret_value().rstrip("/") if s.ollama_base_url else None
    st.model = s.repoforge_ollama_model
    st.settings = {
        "OLLAMA_BASE_URL": redact_url(url) if url else "missing",
        "REPOFORGE_OLLAMA_MODEL": st.model or "missing",
        "OLLAMA_CF_ACCESS_CLIENT_ID": _set(s.ollama_cf_access_client_id),
        "OLLAMA_CF_ACCESS_CLIENT_SECRET": _set(s.ollama_cf_access_client_secret),
        "REPOFORGE_OLLAMA_TIMEOUT_S": f"{s.repoforge_ollama_timeout_s:g}",
        "OLLAMA_BASE_URL2": (redact_url(s.ollama_base_url2.get_secret_value()) if s.ollama_base_url2
                             else "not set (no second server)"),
        "REPOFORGE_OLLAMA_MODEL2": s.repoforge_ollama_model2 or f"not set (uses {st.model or 'the first model'})",
    }
    if bool(s.ollama_cf_access_client_id) != bool(s.ollama_cf_access_client_secret):
        st.problems.append("only one of OLLAMA_CF_ACCESS_CLIENT_ID / _SECRET is set; Access headers are not sent")
    st.missing = [k for k in ("OLLAMA_BASE_URL", "REPOFORGE_OLLAMA_MODEL") if st.settings[k] == "missing"]
    st.configured = not st.missing
    if not network or not url:
        return
    headers = ollama_headers(s)
    try:
        r = http.request_json("GET", f"{url}/api/version", headers=headers, timeout=PROBE_TIMEOUT_S)
        st.reachable = True
        st.reach_detail = f"version {(r.data or {}).get('version', '?')} ({r.seconds * 1000:.0f} ms)"
    except http.HttpFailure as exc:
        st.reachable = False
        hint = " (Cloudflare Access refused: check the service token)" if exc.status in (401, 403) else ""
        st.reach_detail = f"{exc}{hint}"
        return
    try:
        tags = http.request_json("GET", f"{url}/api/tags", headers=headers, timeout=PROBE_TIMEOUT_S).data or {}
    except http.HttpFailure as exc:
        st.problems.append(f"/api/tags failed: {exc}")
        return
    models = {m.get("name"): m for m in tags.get("models", [])}
    st.model_detail["installed"] = sorted(n for n in models if n)
    if not st.model:
        return
    name = st.model if st.model in models else (f"{st.model}:latest" if f"{st.model}:latest" in models else None)
    st.model_exists = name is not None
    if name is None:
        return
    m = models[name]
    st.model_detail.update(name=name, digest=m.get("digest"), size_bytes=m.get("size"),
                           parameter_size=(m.get("details") or {}).get("parameter_size"),
                           quantization=(m.get("details") or {}).get("quantization_level"))
    try:
        show = http.request_json("POST", f"{url}/api/show", headers=headers, body={"model": name},
                                 timeout=PROBE_TIMEOUT_S).data or {}
        info = show.get("model_info") or {}
        ctx = {k: v for k, v in info.items() if k.endswith(".context_length")}
        st.model_detail["context_length"] = next(iter(ctx.values()), None)
        st.model_detail["family"] = (show.get("details") or {}).get("family")
        params = show.get("parameters") or ""
        num_ctx = [ln.split()[-1] for ln in params.splitlines() if ln.strip().startswith("num_ctx")]
        st.model_detail["num_ctx_parameter"] = num_ctx[0] if num_ctx else None
    except http.HttpFailure as exc:
        st.problems.append(f"/api/show failed: {exc}")


def _gemini(st: BackendStatus, loaded: LoadedSettings, network: bool) -> None:
    s = loaded.settings
    st.model = s.repoforge_gemini_model
    st.settings = {"GEMINI_API_KEY": _set(s.gemini_api_key), "REPOFORGE_GEMINI_MODEL": st.model or "missing",
                   "REPOFORGE_GEMINI_TIMEOUT_S": f"{s.repoforge_gemini_timeout_s:g}"}
    st.missing = [k for k in ("GEMINI_API_KEY", "REPOFORGE_GEMINI_MODEL") if st.settings[k] == "missing"]
    st.configured = not st.missing
    if not s.repoforge_allow_paid_backends:
        st.reach_detail = "not contacted: paid backends are off (REPOFORGE_ALLOW_PAID_BACKENDS)"
        return
    if not network or not s.gemini_api_key:
        return
    headers = {"x-goog-api-key": s.gemini_api_key.get_secret_value()}
    names: dict[str, list[str]] = {}
    token = ""
    try:
        for _ in range(20):
            q = f"?pageSize=1000{'&pageToken=' + token if token else ''}"
            r = http.request_json("GET", GEMINI_MODELS_URL + q, headers=headers, timeout=PROBE_TIMEOUT_S)
            for m in (r.data or {}).get("models", []):
                names[m.get("name", "").removeprefix("models/")] = m.get("supportedGenerationMethods", [])
            token = (r.data or {}).get("nextPageToken") or ""
            if not token:
                break
        st.reachable = True
        st.reach_detail = f"model list: {len(names)} models"
    except http.HttpFailure as exc:
        st.reachable = False
        st.reach_detail = str(exc)
        return
    if st.model:
        key = st.model.removeprefix("models/")
        st.model_exists = key in names and "generateContent" in names[key]
        if key in names and "generateContent" not in names[key]:
            st.problems.append(f"{key} does not support generateContent")
        if not st.model_exists:
            st.model_detail["similar"] = sorted(n for n in names if n.split("-")[0] == key.split("-")[0])[:15]


def _anthropic(st: BackendStatus, loaded: LoadedSettings, network: bool) -> None:
    s = loaded.settings
    st.model = s.repoforge_anthropic_model
    st.settings = {"ANTHROPIC_API_KEY": _set(s.anthropic_api_key),
                   "REPOFORGE_ANTHROPIC_MODEL": st.model or "missing",
                   "REPOFORGE_ANTHROPIC_TIMEOUT_S": f"{s.repoforge_anthropic_timeout_s:g}"}
    st.missing = [k for k in ("ANTHROPIC_API_KEY", "REPOFORGE_ANTHROPIC_MODEL") if st.settings[k] == "missing"]
    st.configured = not st.missing
    if not s.repoforge_allow_paid_backends:
        st.reach_detail = "not contacted: paid backends are off (REPOFORGE_ALLOW_PAID_BACKENDS)"
        return
    if not network or not s.anthropic_api_key:
        return
    headers = {"x-api-key": s.anthropic_api_key.get_secret_value(), "anthropic-version": ANTHROPIC_VERSION}
    ids: list[str] = []
    after = ""
    try:
        for _ in range(20):
            q = f"?limit=1000{'&after_id=' + after if after else ''}"
            r = http.request_json("GET", ANTHROPIC_MODELS_URL + q, headers=headers, timeout=PROBE_TIMEOUT_S)
            data = r.data or {}
            ids += [m.get("id", "") for m in data.get("data", [])]
            if not data.get("has_more"):
                break
            after = data.get("last_id") or ""
        st.reachable = True
        st.reach_detail = f"model list: {len(ids)} models"
    except http.HttpFailure as exc:
        st.reachable = False
        st.reach_detail = str(exc)
        return
    if st.model:
        st.model_exists = st.model in ids
        if not st.model_exists:
            st.model_detail["available"] = sorted(ids)[:25]


def _claude_cli(st: BackendStatus, loaded: LoadedSettings, network: bool) -> None:
    """Only checks that the executable runs (``--version``); no model call."""
    import shutil
    import subprocess

    s = loaded.settings
    st.model = s.repoforge_claude_cli_model
    st.settings = {"REPOFORGE_CLAUDE_CLI_PATH": s.repoforge_claude_cli_path,
                   "REPOFORGE_CLAUDE_CLI_MODEL": s.repoforge_claude_cli_model,
                   "REPOFORGE_CLAUDE_CLI_TIMEOUT_S": f"{s.repoforge_claude_cli_timeout_s:g}"}
    exe = shutil.which(s.repoforge_claude_cli_path)
    st.configured = exe is not None
    if exe is None:
        st.missing = ["REPOFORGE_CLAUDE_CLI_PATH"]
        return
    try:
        out = subprocess.run([exe, "--version"], capture_output=True, text=True, timeout=60, check=False)  # noqa: S603
        st.reachable = out.returncode == 0
        st.reach_detail = f"subscription (not billed per token); {out.stdout.strip()[:60]}"
    except (OSError, subprocess.TimeoutExpired) as exc:
        st.reachable = False
        st.reach_detail = str(exc)


def _replay(st: BackendStatus, loaded: LoadedSettings, network: bool) -> None:
    st.configured = True
    st.reach_detail = "no network; reads recorded responses (--replay-from at run time)"


PROBES = {"ollama": _ollama, "gemini": _gemini, "anthropic": _anthropic, "claude-cli": _claude_cli, "replay": _replay}


def check(loaded: LoadedSettings, *, network: bool = True) -> list[BackendStatus]:
    chain = {n for c in loaded.settings.role_chains.values() for n in c} | set(loaded.settings.chain)
    out = []
    redact = Redactor(loaded.settings.secret_values())
    for name, probe in PROBES.items():
        st = BackendStatus(name=name, in_chain=name in chain, paid=name in PAID_BACKENDS, configured=False)
        probe(st, loaded, network)
        # Defence in depth: nothing that leaves this function may contain a secret value.
        st.reach_detail = redact(st.reach_detail)
        st.problems = [redact(p) for p in st.problems]
        st.model_detail = redact.obj(st.model_detail)  # type: ignore[assignment]
        out.append(st)
    return out


def chain_ready(statuses: list[BackendStatus], chain: tuple[str, ...]) -> bool:
    by = {s.name: s for s in statuses}
    return all(by[n].ready for n in chain)


def render(loaded: LoadedSettings, statuses: list[BackendStatus], network: bool) -> str:
    s = loaded.settings
    src = loaded.sources
    lines = [
        "RepoForge drafting configuration (secret values are never printed)",
        f"  .env file : {loaded.env_file.as_posix()} ({'found' if loaded.env_file_found else 'not found'})",
        f"  chain     : {' -> '.join(s.chain)}   (REPOFORGE_DRAFTER from {src['repoforge_drafter']})",
        f"  budget    : paid backends ${s.repoforge_budget_total_usd:.2f} total, "
        f"${s.repoforge_budget_per_attempt_usd:.2f} per attempt "
        f"(from {src['repoforge_budget_total_usd']} / {src['repoforge_budget_per_attempt_usd']})",
        f"  network   : {'checked (metadata endpoints only, no generation call)' if network else 'not checked (--offline)'}",
        "",
    ]
    for st in statuses:
        tag = ("in chain" if st.in_chain else "not in chain") + (", paid" if st.paid else ", free")
        lines.append(f"{st.name} ({tag})")
        if st.name != "replay":
            lines.append(f"  configured : {'yes' if st.configured else 'no'}"
                         + (f" (missing: {', '.join(st.missing)})" if st.missing else ""))
            for k, v in st.settings.items():
                lines.append(f"    {k:<32} {v}   [{src.get(k.lower(), 'default')}]")
        reach = {True: "yes", False: "NO", None: "not checked"}[st.reachable]
        lines.append(f"  reachable  : {reach}{(' - ' + st.reach_detail) if st.reach_detail else ''}")
        if st.name != "replay":
            exists = {True: "yes", False: "NO", None: "not checked"}[st.model_exists]
            lines.append(f"  model      : {st.model or '-'} (exists: {exists})")
        for k, v in st.model_detail.items():
            lines.append(f"    {k}: {v}")
        for p in st.problems:
            lines.append(f"  problem    : {p}")
        lines.append("")
    ready = chain_ready(statuses, s.chain)
    lines.append(f"chain ready: {'yes' if ready else 'NO'}"
                 + ("" if ready else " (every backend in the chain must be configured, reachable and have its model)"))
    return "\n".join(lines) + "\n"


def as_json(loaded: LoadedSettings, statuses: list[BackendStatus]) -> dict[str, Any]:
    return {"env_file": loaded.env_file.as_posix(), "env_file_found": loaded.env_file_found,
            "chain": list(loaded.settings.chain), "sources": loaded.sources,
            "budget_total_usd": loaded.settings.repoforge_budget_total_usd,
            "budget_per_attempt_usd": loaded.settings.repoforge_budget_per_attempt_usd,
            "backends": [{**asdict(s), "ready": s.ready} for s in statuses],
            "chain_ready": chain_ready(statuses, loaded.settings.chain)}
