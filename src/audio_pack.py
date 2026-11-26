"""Validated WrestleFest Recovered Audio Pack Loader (A10/A12).

Loads `assets/audio_wrestlefest/audio_pack.json` with strict relative-path traversal guards
and graceful fallback diagnostics. Zero runtime dependency on MAME or the arcade ROM.
"""
from __future__ import annotations

from dataclasses import dataclass, field
import json
import os
from typing import Any


@dataclass
class AudioPackLoadResult:
    loaded: bool = False
    pack_dir: str = ""
    pack_name: str = ""
    pack_version: str = ""
    assets_meta: dict[str, dict[str, Any]] = field(default_factory=dict)
    cue_overrides: dict[str, dict[str, Any]] = field(default_factory=dict)
    valid_asset_paths: dict[str, str] = field(default_factory=dict)
    diagnostics: list[str] = field(default_factory=list)


def validate_pack_relative_path(pack_dir: str, rel_path: Any) -> str | None:
    """Resolve `rel_path` strictly inside `pack_dir`; return None on traversal or absolute path."""
    if not isinstance(rel_path, str) or not rel_path.strip():
        return None
    norm_raw = rel_path.strip()
    if os.path.isabs(norm_raw) or norm_raw.startswith(("/", "\\")):
        return None
    if ":" in norm_raw:
        return None
    parts = norm_raw.replace("\\", "/").split("/")
    if any(p in ("", ".", "..") for p in parts):
        return None
    pack_abs = os.path.abspath(pack_dir)
    cand = os.path.abspath(os.path.join(pack_abs, *parts))
    try:
        if os.path.commonpath([pack_abs, cand]) != pack_abs:
            return None
    except ValueError:
        return None
    if cand == pack_abs:
        return None
    return cand


def load_audio_pack(pack_dir: str) -> AudioPackLoadResult:
    """Load and validate an audio_pack.json manifest; never raises on missing/corrupt data."""
    res = AudioPackLoadResult(pack_dir=os.path.abspath(pack_dir) if pack_dir else "")
    if not pack_dir or not os.path.isdir(pack_dir):
        res.diagnostics.append(f"audio_pack_missing_dir: {pack_dir}")
        return res

    manifest_path = os.path.join(pack_dir, "audio_pack.json")
    if not os.path.isfile(manifest_path):
        res.diagnostics.append(f"audio_pack_missing_manifest: {manifest_path}")
        return res

    try:
        with open(manifest_path, "r", encoding="utf-8") as fh:
            data = json.load(fh)
    except Exception as exc:
        res.diagnostics.append(f"audio_pack_invalid_json: {type(exc).__name__}")
        return res

    if not isinstance(data, dict):
        res.diagnostics.append("audio_pack_invalid_root_type")
        return res

    assets = data.get("assets")
    overrides = data.get("cue_overrides")
    if not isinstance(assets, dict) or not isinstance(overrides, dict):
        res.diagnostics.append("audio_pack_invalid_schema_missing_assets_or_overrides")
        return res

    res.pack_name = str(data.get("pack_name", ""))
    res.pack_version = str(data.get("pack_version", ""))

    for asset_id, meta in assets.items():
        if not isinstance(asset_id, str) or not isinstance(meta, dict):
            res.diagnostics.append(f"audio_pack_malformed_asset_entry: {asset_id}")
            continue
        rel = meta.get("relative_path")
        safe_abs = validate_pack_relative_path(pack_dir, rel)
        if safe_abs is None:
            res.diagnostics.append(f"audio_pack_rejected_path: {asset_id} -> {rel!r}")
            continue
        if not os.path.isfile(safe_abs):
            res.diagnostics.append(f"audio_pack_missing_file: {asset_id} -> {rel}")
            continue
        res.assets_meta[asset_id] = meta
        res.valid_asset_paths[asset_id] = safe_abs

    for cue_name, spec in overrides.items():
        if not isinstance(cue_name, str) or not isinstance(spec, dict):
            continue
        aid = spec.get("asset")
        if isinstance(aid, str) and aid in res.valid_asset_paths:
            res.cue_overrides[cue_name] = spec
        else:
            res.diagnostics.append(f"audio_pack_unresolved_override: {cue_name} -> {aid!r}")

    res.loaded = len(res.valid_asset_paths) > 0
    return res
