"""Phase 3 Stage 0.3: the local model check. Prints only the model name, the redacted endpoint host, the server
version, the context length and latencies; then sends one short call twice and compares the outputs byte for byte.

Usage: python scripts/research/p3_model_check.py <out.json>
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from p3_common import model  # noqa: E402


def main(argv: list[str]) -> int:
    from repoforge.drafting.check import BackendStatus, _ollama
    from repoforge.drafting.settings import env_file_path, load_settings

    out: dict = {"env_file_found": env_file_path().is_file()}
    loaded = load_settings()
    st = BackendStatus(name="ollama", in_chain=True, paid=False, configured=False)
    _ollama(st, loaded, network=True)
    out["status"] = {"configured": st.configured, "reachable": st.reachable, "reach_detail": st.reach_detail,
                     "model": st.model, "model_exists": st.model_exists,
                     "endpoint": st.settings.get("OLLAMA_BASE_URL"),
                     "context_length": st.model_detail.get("context_length"),
                     "digest": st.model_detail.get("digest"),
                     "parameter_size": st.model_detail.get("parameter_size"),
                     "quantization": st.model_detail.get("quantization_level") or st.model_detail.get("quantization"),
                     "num_ctx_sent": loaded.settings.repoforge_ollama_num_ctx,
                     "think": loaded.settings.repoforge_ollama_think, "problems": st.problems}
    if st.reachable and st.model_exists:
        m = model()
        system = "You are a careful Python programmer. Answer with code only."
        prompt = "Write a Python function `clamp(x, lo, hi)` that returns x limited to the range [lo, hi]."
        replies = [m.complete(system, prompt, stage="0", purpose="model-check", attempt=f"check-{i}",
                              max_output_tokens=300) for i in (1, 2)]
        out["calls"] = [{"ok": r.text is not None, "error": r.error, "seconds": r.seconds, "tokens_in": r.tokens_in,
                         "tokens_out": r.tokens_out, "backend_calls": r.calls, "prompt_sha256": r.prompt_sha256,
                         "output_sha256": None if r.text is None else __import__("hashlib").sha256(
                             r.text.encode()).hexdigest()} for r in replies]
        out["byte_identical"] = (replies[0].text is not None and replies[0].text == replies[1].text)
        out["output_1"] = replies[0].text
    Path(argv[0]).write_text(json.dumps(out, indent=1) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps({k: v for k, v in out.items() if k != "output_1"}, indent=1))
    return 0


if __name__ == "__main__":
    from repoforge.stepper.entry import run_script  # every run is a captured session

    raise SystemExit(run_script(__file__, main))
