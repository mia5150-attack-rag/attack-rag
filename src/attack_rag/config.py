"""Run configuration: reads configs/default.yaml into one object that every script uses.

Why it matters for the study. A condition is defined by its settings (model, quantization, prompt version,
token budget, retrieval settings, seeds). Keeping them in one file, and writing a hash of them into every
run manifest, ties each reported number to the exact settings that produced it (D20).

Settings can be changed for one run from the command line, for example retrieval.top_k=5. A misspelt setting
name is refused, so a typing error cannot silently create a new setting.
Terms are defined in docs/GLOSSARY.md.
"""
from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Sequence

import yaml


@dataclass(frozen=True)
class Config:
    """The settings of one run, grouped as in configs/default.yaml.

    Each attribute is one section of the file: `llm` holds the model settings, `retrieval` the RAG settings,
    `unguided` the no-retrieval settings, and so on. The object cannot be modified after loading.
    """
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
        """A 12-character fingerprint of all settings. Two runs with the same hash used identical settings."""
        blob = json.dumps(self.__dict__, sort_keys=True, default=str).encode()
        return hashlib.sha256(blob).hexdigest()[:12]

    def path(self, key: str) -> Path:
        """The folder configured under `paths.<key>`, as a path.

        When `paths.storage_root` is set (for example the working folder on Kaggle), every path is placed
        beneath it, so run outputs land on storage that survives the session.
        """
        base = self.paths[key]
        root = self.paths.get("storage_root")
        return Path(root) / base if root else Path(base)


def _set_dotted(data: dict, dotted: str, value: Any) -> None:
    """Change one setting given as 'section.key', for example 'retrieval.top_k'. Unknown names raise an error."""
    # Walk down to the section that holds the setting.
    keys = dotted.split(".")
    cur = data
    for k in keys[:-1]:
        if not isinstance(cur.get(k), dict):
            raise KeyError(f"Unknown config section in override: {dotted!r}")
        cur = cur[k]
    # The setting must already exist in the file. This is what catches a misspelt name.
    if keys[-1] not in cur:
        raise KeyError(f"Unknown config key in override (typo?): {dotted!r}")
    cur[keys[-1]] = value


def load_config(path: str | Path = "configs/default.yaml",
                overrides: Sequence[str] = ()) -> Config:
    """Load the configuration file, then apply the command-line changes.

    `overrides` are strings of the form 'section.key=value'. The value is read the way the file itself is
    read, so 'retrieval.top_k=5' gives a whole number and 'llm.adapter_path=null' gives an empty value. An
    unknown setting name raises an error.
    """
    with open(path, "r", encoding="utf-8") as fh:
        data = yaml.safe_load(fh)
    for item in overrides:
        dotted, sep, raw = item.partition("=")
        if not sep:
            raise ValueError(f"Override must look like key=value, got {item!r}")
        _set_dotted(data, dotted.strip(), yaml.safe_load(raw))
    return Config(**data)
