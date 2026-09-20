"""Load configs/*.yaml into a typed object. The config hash goes into every run manifest."""
from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Sequence

import yaml


@dataclass(frozen=True)
class Config:
    seed: int
    paths: dict[str, Any]
    data: dict[str, Any]
    embedding: dict[str, Any]
    vector_store: dict[str, Any]
    retrieval: dict[str, Any]
    llm: dict[str, Any]
    unguided: dict[str, Any]
    prompt: dict[str, Any]
    evaluation: dict[str, Any]
    runtime: dict[str, Any]

    def hash(self) -> str:
        blob = json.dumps(self.__dict__, sort_keys=True, default=str).encode()
        return hashlib.sha256(blob).hexdigest()[:12]

    def path(self, key: str) -> Path:
        """Resolve a configured path, beneath storage_root when one is set."""
        base = self.paths[key]
        root = self.paths.get("storage_root")
        return Path(root) / base if root else Path(base)


def _set_dotted(data: dict, dotted: str, value: Any) -> None:
    keys = dotted.split(".")
    cur = data
    for k in keys[:-1]:
        if not isinstance(cur.get(k), dict):
            raise KeyError(f"Unknown config section in override: {dotted!r}")
        cur = cur[k]
    if keys[-1] not in cur:
        raise KeyError(f"Unknown config key in override (typo?): {dotted!r}")
    cur[keys[-1]] = value


def load_config(path: str | Path = "configs/default.yaml",
                overrides: Sequence[str] = ()) -> Config:
    """Load a config, then apply overrides given as 'section.key=value' strings.

    Values are parsed as YAML, so 'retrieval.top_k=5' gives an int and 'llm.adapter_path=null' gives None.
    Unknown keys raise, so a typo cannot silently create a new setting.
    """
    with open(path, "r", encoding="utf-8") as fh:
        data = yaml.safe_load(fh)
    for item in overrides:
        dotted, sep, raw = item.partition("=")
        if not sep:
            raise ValueError(f"Override must look like key=value, got {item!r}")
        _set_dotted(data, dotted.strip(), yaml.safe_load(raw))
    return Config(**data)
