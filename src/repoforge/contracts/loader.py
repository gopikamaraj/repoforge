"""Load and check a contract directory."""

from __future__ import annotations

import tomllib
from dataclasses import dataclass
from pathlib import Path, PurePosixPath

from pydantic import ValidationError

from repoforge.adapters import get_adapter
from repoforge.contracts.models import FeatureContract
from repoforge.core.exceptions import ContractError
from repoforge.core.hashing import sha256_bytes, sha256_json

CONTRACT_FILE = "contract.toml"


@dataclass(frozen=True)
class LoadedContract:
    directory: Path
    contract: FeatureContract
    files: dict[str, bytes]  # every referenced file, by contract-relative path
    contract_sha256: str  # contract.toml bytes + every referenced file

    def read(self, rel: str) -> bytes:
        return self.files[rel]


def _safe_rel(rel: str) -> str:
    p = PurePosixPath(rel)
    if p.is_absolute() or ".." in p.parts or "\\" in rel or not rel.strip():
        raise ContractError("Contract paths must be relative and stay inside the contract directory", path=rel)
    return p.as_posix()


def load_contract(directory: Path) -> LoadedContract:
    directory = Path(directory)
    path = directory / CONTRACT_FILE
    if not path.is_file():
        raise ContractError("contract.toml not found", directory=str(directory))
    raw = path.read_bytes()
    try:
        data = tomllib.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, tomllib.TOMLDecodeError) as exc:
        raise ContractError(f"contract.toml is not valid TOML: {exc}", path=str(path)) from exc
    try:
        contract = FeatureContract.model_validate(data)
    except ValidationError as exc:
        raise ContractError("contract.toml does not match repoforge-contract/1", errors=exc.errors(include_url=False)) from exc
    get_adapter(contract.repo.adapter)  # raises ContractError for an unknown adapter

    files: dict[str, bytes] = {}
    root = directory.resolve()
    for rel in contract.referenced_paths():
        rel = _safe_rel(rel)
        target = (directory / rel).resolve()
        if root not in target.parents:
            raise ContractError("Contract path escapes the contract directory", path=rel)
        if not target.is_file():
            raise ContractError("File named by the contract does not exist", path=rel)
        files[rel] = target.read_bytes()
        if b"\r" in files[rel]:
            raise ContractError("Contract files must use LF line endings", path=rel)

    digest = sha256_json({"contract.toml": sha256_bytes(raw), **{k: sha256_bytes(v) for k, v in sorted(files.items())}})
    return LoadedContract(directory=directory, contract=contract, files=files, contract_sha256=digest)
