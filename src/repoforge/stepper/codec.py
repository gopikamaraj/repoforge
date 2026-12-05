"""State values <-> JSON, so a checkpoint can be stored by content hash, shown, edited and loaded again.

A step's state values are plain data (str, int, dict, list), pydantic models (the IR ``Feature``, the local flow's
``Idea``/``ApiDraft``/``RulesDraft``), dataclasses (``Case``, ``CompileResult``, ``RefResult``, ``IdeaRun``,
``LocalAttempt``, ``ContextPack``), bytes (patches), paths, tuples and sets, and the local flow's edit overlay
(``generation.edits.Tree``). Each is written as JSON with a small type tag, so :func:`decode` rebuilds the same
object. Plain JSON values are written as themselves, so a person can read and edit them in the debug view.

Tags (the only keys that start with ``$``): ``$bytes`` (UTF-8 text) or ``$b64``, ``$path``, ``$tuple``, ``$set``,
``$fset``, ``$items`` (a dict with non-string keys, or with a key that starts with ``$``), ``$model`` + ``v``
(pydantic), ``$dc`` + ``v`` (dataclass), ``$tree`` (edit overlay).

The codec is only used for checkpoints. A batch run keeps its objects in memory and never round-trips them.
"""

from __future__ import annotations

import base64
import dataclasses
import hashlib
import importlib
import json
from pathlib import Path, PurePath
from typing import Any

from pydantic import BaseModel


class CodecError(TypeError):
    """A value the codec cannot store (the step's checkpoint then leaves that key out and says so)."""


def _qual(cls: type) -> str:
    return f"{cls.__module__}:{cls.__qualname__}"


def _cls(name: str) -> type:
    mod, _, qual = name.partition(":")
    obj: Any = importlib.import_module(mod)
    for part in qual.split("."):
        obj = getattr(obj, part)
    if not isinstance(obj, type):
        raise CodecError(f"{name} is not a class")
    return obj


def encode(v: Any) -> Any:
    if v is None or isinstance(v, (bool, int, float, str)):
        return v
    if isinstance(v, bytes):
        try:
            return {"$bytes": v.decode("utf-8")}
        except UnicodeDecodeError:
            return {"$b64": base64.b64encode(v).decode("ascii")}
    if isinstance(v, PurePath):
        return {"$path": v.as_posix()}
    if isinstance(v, tuple):
        return {"$tuple": [encode(x) for x in v]}
    if isinstance(v, frozenset):
        return {"$fset": sorted((encode(x) for x in v), key=_sort_key)}
    if isinstance(v, set):
        return {"$set": sorted((encode(x) for x in v), key=_sort_key)}
    if isinstance(v, list):
        return [encode(x) for x in v]
    if isinstance(v, dict):
        if all(isinstance(k, str) and not k.startswith("$") for k in v):
            return {k: encode(x) for k, x in v.items()}
        return {"$items": [[encode(k), encode(x)] for k, x in v.items()]}
    if isinstance(v, BaseModel):
        return {"$model": _qual(type(v)), "v": v.model_dump(mode="json", by_alias=True)}
    from repoforge.generation.edits import Tree

    if isinstance(v, Tree):
        return {"$tree": {"root": v.root.as_posix(), "changed": dict(v.changed)}}
    if dataclasses.is_dataclass(v) and not isinstance(v, type):
        return {"$dc": _qual(type(v)),
                "v": {f.name: encode(getattr(v, f.name)) for f in dataclasses.fields(v) if f.init}}
    if hasattr(v, "keys") and hasattr(v, "__getitem__"):  # Mapping types (e.g. MappingProxy)
        return encode(dict(v))
    raise CodecError(f"cannot store a {type(v).__name__} in a checkpoint")


def _sort_key(x: Any) -> str:
    return json.dumps(x, sort_keys=True, ensure_ascii=False)


def decode(v: Any) -> Any:
    if isinstance(v, list):
        return [decode(x) for x in v]
    if not isinstance(v, dict):
        return v
    if "$bytes" in v:
        return v["$bytes"].encode("utf-8")
    if "$b64" in v:
        return base64.b64decode(v["$b64"])
    if "$path" in v:
        return Path(v["$path"])
    if "$tuple" in v:
        return tuple(decode(x) for x in v["$tuple"])
    if "$set" in v:
        return {_hashable(decode(x)) for x in v["$set"]}
    if "$fset" in v:
        return frozenset(_hashable(decode(x)) for x in v["$fset"])
    if "$items" in v:
        return {_hashable(decode(k)): decode(x) for k, x in v["$items"]}
    if "$model" in v:
        return _cls(v["$model"]).model_validate(v["v"])
    if "$tree" in v:
        from repoforge.generation.edits import Tree

        return Tree(Path(v["$tree"]["root"]), dict(v["$tree"]["changed"]))
    if "$dc" in v:
        cls = _cls(v["$dc"])
        return cls(**{k: decode(x) for k, x in v["v"].items()})
    return {k: decode(x) for k, x in v.items()}


def _hashable(x: Any) -> Any:
    return tuple(_hashable(i) for i in x) if isinstance(x, list) else x


def dumps(v: Any) -> bytes:
    """Canonical JSON bytes of an encoded value (sorted keys, LF, UTF-8)."""
    return (json.dumps(encode(v), sort_keys=True, ensure_ascii=False, indent=1) + "\n").encode("utf-8")


def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def roundtrips(v: Any) -> bool:
    """True when decoding the stored form gives back a value that stores identically (checked per checkpoint)."""
    try:
        first = dumps(v)
        return dumps(decode(json.loads(first))) == first
    except Exception:  # noqa: BLE001 - any failure means "does not round-trip"
        return False
