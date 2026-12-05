"""FX-1: specgen measures only the pinned repository's contracts, so a fresh clone (no site cache) does not try to
apply another repository's reference patch to the pinned checkout."""

from types import SimpleNamespace

from repoforge.specgen import enumerate as E
from repoforge.specgen import filters as F


def _contract(root, rel, adapter):
    d = root / "contracts" / rel
    d.mkdir(parents=True)
    (d / "contract.toml").write_text(f'[repo]\nadapter = "{adapter}"\n', encoding="utf-8")


def test_existing_sites_measures_only_the_pinned_repository(tmp_path, monkeypatch):
    pinned = E.PIN["adapter"]
    _contract(tmp_path, f"{pinned}/one", pinned)
    _contract(tmp_path, "research-ir/two", pinned)
    _contract(tmp_path, "zod/duration", "zod")
    seen = []

    def measure(dirs, clone):
        seen.extend(d.name for d in dirs)
        return [SimpleNamespace(name=d.name, functions={"f"}) for d in dirs]

    monkeypatch.setattr("repoforge.packaging.variation.measure", measure)
    sites = F.Context(root=tmp_path).existing_sites()
    assert sorted(seen) == ["one", "two"]
    assert sorted(sites) == ["one", "two"]
