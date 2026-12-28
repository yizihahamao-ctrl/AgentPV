"""Generate deterministic, group-isolated 140-step Phase-2 episodes."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
import hashlib
import json
from pathlib import Path
import sys

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from common.constants import CLASS_MAPPING, FEATURE_COLUMNS

OUTPUT = ROOT / "data" / "phase2_candidates"
SEED = 20261012
EPISODE_LENGTH = 140
FAULT_ONSET = 40
PILOT_WINDOW = (30, 80)  # 10 pre-onset steps + onset/progression
SPLIT_COUNTS = {"train": 3, "val": 1, "test": 1}


def canonical(value) -> bytes:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")


def sha256(value) -> str:
    return hashlib.sha256(canonical(value)).hexdigest()


def _baseline(system: str, t: np.ndarray, rng: np.random.Generator) -> dict[str, np.ndarray]:
    daylight = np.maximum(0.0, np.sin(np.pi * (t + 0.15)))
    if system == "PV":
        irradiance = 850 * daylight + rng.normal(0, 10, len(t))
        temperature = 24 + 18 * daylight + rng.normal(0, 0.6, len(t))
        voltage = 390 + rng.normal(0, 2, len(t))
        current = np.maximum(0, irradiance / 850 * 12 + rng.normal(0, 0.15, len(t)))
        power = voltage * current
        soc = np.zeros(len(t)); resistance = np.zeros(len(t)); capacity = np.zeros(len(t))
    else:
        current = 22 * np.sin(4 * np.pi * t) + rng.normal(0, 0.4, len(t))
        soc = np.clip(72 - np.cumsum(current) / 600, 20, 95)
        resistance = np.full(len(t), 0.050) + rng.normal(0, 0.0005, len(t))
        capacity = np.full(len(t), 100.0) + rng.normal(0, 0.25, len(t))
        temperature = 26 + 0.06 * np.abs(current) + rng.normal(0, 0.25, len(t))
        voltage = 51.2 - current * resistance + rng.normal(0, 0.08, len(t))
        power = voltage * current
        irradiance = np.zeros(len(t))
    return dict(zip(FEATURE_COLUMNS, [irradiance, temperature, voltage, current, power, soc, resistance, capacity]))


def _apply_fault(name: str, data: dict[str, np.ndarray], progress: np.ndarray, rng: np.random.Generator) -> None:
    p = progress
    if name == "PV_PartialShading":
        data["current"] *= 1 - 0.55 * p
    elif name == "PV_Soiling":
        data["current"] *= 1 - 0.28 * p
    elif name == "PV_BypassDiodeFault":
        data["voltage"] *= 1 - 0.22 * p
    elif name == "PV_StringDisconnection":
        data["current"] *= 1 - 0.68 * p
    elif name == "PV_InverterFault":
        data["power"] *= 1 - 0.80 * p
        data["voltage"] += rng.normal(0, 7, len(p)) * p
    elif name == "PV_Degradation":
        data["voltage"] *= 1 - 0.08 * p
        data["current"] *= 1 - 0.12 * p
    elif name == "BESS_CapacityFade":
        data["capacity"] *= 1 - 0.30 * p
        data["soc"] -= 8 * p
    elif name == "BESS_ResistanceIncrease":
        data["internal_resistance"] *= 1 + 1.7 * p
        data["voltage"] -= np.abs(data["current"]) * 0.035 * p
    elif name == "BESS_ThermalAnomaly":
        data["temperature"] += 30 * p
        data["internal_resistance"] *= 1 + 0.7 * p
    elif name == "BESS_CellImbalance":
        data["voltage"] += 2.5 * np.sin(8 * np.pi * np.linspace(0, 1, len(p))) * p
        data["soc"] -= 6 * p
    if name.startswith("PV_"):
        data["power"] = data["voltage"] * data["current"]
    else:
        data["power"] = data["voltage"] * data["current"]


def make_episode(class_id: int, split: str, index: int) -> dict:
    name = CLASS_MAPPING[class_id]
    system = "PV" if name.startswith("PV_") else "BESS"
    seed = SEED + class_id * 100 + {"train": 0, "val": 20, "test": 40}[split] + index
    rng = np.random.default_rng(seed)
    t = np.linspace(0, 1, EPISODE_LENGTH)
    data = _baseline(system, t, rng)
    progress = np.clip((np.arange(EPISODE_LENGTH) - FAULT_ONSET) / 50, 0, 1)
    _apply_fault(name, data, progress, rng)
    start = datetime(2026, 1, 1, tzinfo=timezone.utc) + timedelta(days=class_id * 10 + index)
    episode_id = f"p2-{split}-{class_id:02d}-{index:02d}"
    device_id = f"{system.lower()}-{split}-{class_id:02d}-{index:02d}"
    steps = []
    for step in range(EPISODE_LENGTH):
        row = {feature: float(data[feature][step]) for feature in FEATURE_COLUMNS}
        row.update({"timestamp": (start + timedelta(minutes=5 * step)).isoformat(), "step": step})
        steps.append(row)
    return {
        "schema_version": "2.0", "episode_id": episode_id, "device_id": device_id,
        "split": split, "class_id": class_id, "fault_class": name, "system_type": system,
        "length": EPISODE_LENGTH, "sample_interval_minutes": 5, "fault_onset_step": FAULT_ONSET,
        "pilot_window_start": PILOT_WINDOW[0], "pilot_window_end_exclusive": PILOT_WINDOW[1],
        "generator_seed": seed, "steps": steps,
    }


def generate() -> dict:
    OUTPUT.mkdir(parents=True, exist_ok=True)
    records = []
    for split, count in SPLIT_COUNTS.items():
        for class_id in sorted(CLASS_MAPPING):
            for index in range(count):
                episode = make_episode(class_id, split, index)
                episode_hash = sha256(episode)
                episode["episode_hash"] = episode_hash
                path = OUTPUT / split / f"{episode['episode_id']}.json"
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(json.dumps(episode, indent=2), encoding="utf-8")
                records.append({k: episode[k] for k in ("episode_id", "device_id", "split", "class_id", "fault_class", "episode_hash")})
    manifest = {
        "schema_version": "2.0", "dataset_version": "phase2-2026-10-12-v1",
        "fixture_status": "candidate_pending_professor_confirmation",
        "generator_seed": SEED, "episode_length": EPISODE_LENGTH, "fault_onset_step": FAULT_ONSET,
        "pilot_window": {"start": PILOT_WINDOW[0], "end_exclusive": PILOT_WINDOW[1], "length": 50},
        "split_policy": "device-and-episode grouped before window extraction",
        "split_counts_per_class": SPLIT_COUNTS, "feature_order": FEATURE_COLUMNS,
        "episodes": records,
    }
    manifest["manifest_hash"] = sha256(manifest)
    (OUTPUT / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    return manifest


if __name__ == "__main__":
    result = generate()
    print(json.dumps({"episodes": len(result["episodes"]), "manifest_hash": result["manifest_hash"]}, indent=2))
