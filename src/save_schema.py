"""WRC12.5 Save schema versions with migration.

Every save the 3D game writes carries "version". Loading goes through migrate(kind, data), which
upgrades an older save one version at a time to CURRENT[kind]; a save from a newer game is refused
(NewerSaveError) instead of being silently mangled. Each change to a save's shape adds:

  1. CURRENT[kind] += 1, and a function in MIGRATIONS[kind][old_version] that upgrades old -> old+1;
  2. a fixture of the old shape in tests/fixtures/saves/ (the WRC12 gate loads every fixture).

Saves without a version are version 0.
"""
from __future__ import annotations

import copy
from typing import Any, Callable

CURRENT: dict[str, int] = {
    "federation": 5,        # 5: contracts, free agents, ratings history (WRC12.4)
    "career": 1,            # 1: versioned; depth (storylines, injuries, contract) (WRC12.3)
    "title_ladder": 1,
    "match_records": 1,
}


class NewerSaveError(ValueError):
    pass


def _fed_to_4(d: dict) -> dict:
    # versions 0-3 predate the tracked history; every field they lack has a default in from_dict
    return d


def _fed_4_to_5(d: dict) -> dict:
    d.setdefault("contracts", {})           # filled by fed_depth.ensure on first use
    d.setdefault("free_agents", [])
    d.setdefault("ratings_history", [])
    return d


def _career_0_to_1(d: dict) -> dict:
    d.setdefault("depth", {})
    return d


MIGRATIONS: dict[str, dict[int, tuple[int, Callable[[dict], dict]]]] = {    # from -> (to, step)
    "federation": {0: (4, _fed_to_4), 1: (4, _fed_to_4), 2: (4, _fed_to_4), 3: (4, _fed_to_4),
                   4: (5, _fed_4_to_5)},
    "career": {0: (1, _career_0_to_1)},
    "title_ladder": {0: (1, lambda d: d)},
    "match_records": {0: (1, lambda d: d)},
}


def version_of(d: Any) -> int:
    try:
        return int(d.get("version", 0)) if isinstance(d, dict) else 0
    except (TypeError, ValueError):
        return 0


def migrate(kind: str, data: dict) -> dict:
    """A copy of data upgraded to the current version of this kind of save."""
    if not isinstance(data, dict):
        raise ValueError(f"{kind} save is not an object")
    cur = CURRENT[kind]
    v = version_of(data)
    if v > cur:
        raise NewerSaveError(f"{kind} save is version {v}; this game reads up to {cur}")
    d = copy.deepcopy(data)
    while v < cur:
        step = MIGRATIONS[kind].get(v)
        if step is None:
            raise ValueError(f"no migration for {kind} save version {v}")
        v, fn = step[0], step[1]
        d = fn(d)
        d["version"] = v
    return d
