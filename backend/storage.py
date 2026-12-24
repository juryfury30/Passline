"""JSON persistence for one Streamlit process with concurrent browser sessions."""

import json
import os
from math import isfinite
from copy import deepcopy
from pathlib import Path
from threading import RLock

PROJECT_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = PROJECT_DIR / "data"
SAMPLE_DIR = DATA_DIR / "sample"
DATA_FILES = {
    "menu": "menu.json",
    "inventory": "inventory.json",
    "stations": "stations.json",
    "settings": "settings.json",
    "orders": "orders.json",
}
_STORAGE_LOCK = RLock()


def read_json(file_path, default_value):
    """Use defaults only for absent files. Never mask damage as an empty database."""
    try:
        data = json.loads(file_path.read_text(encoding="utf-8"))
        if not isinstance(data, dict):
            raise ValueError
        # Python's JSON decoder also accepts NaN and infinities.
        json.dumps(data, allow_nan=False)
        return data
    except FileNotFoundError:
        if default_value is None:
            raise
        return deepcopy(default_value)
    except ValueError as error:
        raise ValueError(f"Check {file_path.name} for invalid JSON before continuing.") from error


def write_json(file_path, data):
    """Replace a single file only after its full contents are written."""
    file_path.parent.mkdir(parents=True, exist_ok=True)
    temporary_path = file_path.with_suffix(file_path.suffix + ".tmp")
    contents = json.dumps(data, indent=2, ensure_ascii=False, allow_nan=False)
    temporary_path.write_text(contents, encoding="utf-8")
    os.replace(temporary_path, file_path)


def _validate_records(key, records):
    """Check fields used directly by the ordering and stock screens."""
    if key == "settings":
        for field in ("gst_percent", "express_surcharge_percent"):
            rate = float(records.get(field, 0))
            if not isfinite(rate) or rate < 0:
                raise ValueError
        for field in ("bulk_order_threshold", "bottleneck_minutes", "next_order_id", "next_sequence"):
            if int(records.get(field, 1)) < 1:
                raise ValueError
        return
    for row in records.values():
        if not isinstance(row, dict):
            raise ValueError
        if key == "menu":
            if not isinstance(row["name"], str) or row["price"] <= 0 or row["prep_time"] < 1:
                raise ValueError
            if not isinstance(row["recipe"], dict) or any(q < 0.0001 for q in row["recipe"].values()):
                raise ValueError
        elif key == "inventory":
            if row["stock"] < 0 or not isinstance(row["unit"], str):
                raise ValueError
        elif key == "orders":
            if not row.get("status") or not isinstance(row.get("items"), dict):
                raise ValueError


def _read_folder(folder):
    data = {}
    for key, filename in DATA_FILES.items():
        records = read_json(folder / filename, None)
        try:
            _validate_records(key, records)
        except (KeyError, TypeError, ValueError, OverflowError) as error:
            raise ValueError(f"Invalid record in {filename}. Check the file before continuing.") from error
        data[key] = records
    return data


def load_all_data():
    """Seed a new folder, but avoid mixing sample records into a partial live set."""
    with _STORAGE_LOCK:
        if not any((DATA_DIR / name).exists() for name in DATA_FILES.values()):
            return reset_demo_data()
        data = _read_folder(DATA_DIR)
        data["_snapshot"] = deepcopy(data)
        return data


def _replace_changed(data, previous):
    """Roll back earlier replacements if a later file write fails."""
    changed = []
    try:
        for key, name in DATA_FILES.items():
            if previous.get(key) != data[key]:
                write_json(DATA_DIR / name, data[key])
                changed.append(key)
    except (OSError, ValueError, TypeError, KeyError):
        for key in reversed(changed):
            if key in previous:
                write_json(DATA_DIR / DATA_FILES[key], previous[key])
            else:
                # A partial first run would prevent the next startup from seeding.
                (DATA_DIR / DATA_FILES[key]).unlink(missing_ok=True)
        raise


def save_all_data(all_data):
    """Reject edits from a session that loaded data before another session saved."""
    with _STORAGE_LOCK:
        current = _read_folder(DATA_DIR)
        if current != all_data.get("_snapshot"):
            raise RuntimeError("Another session changed the kitchen data. Refresh and review your changes.")
        for key in DATA_FILES:
            _validate_records(key, all_data[key])
        _replace_changed(all_data, current)
        all_data["_snapshot"] = {key: deepcopy(all_data[key]) for key in DATA_FILES}


def reset_demo_data():
    """Read every sample file before replacing anything."""
    with _STORAGE_LOCK:
        sample = _read_folder(SAMPLE_DIR)
        previous = {key: read_json(DATA_DIR / name, None)
                    for key, name in DATA_FILES.items() if (DATA_DIR / name).exists()}
        _replace_changed(sample, previous)
        sample["_snapshot"] = deepcopy(sample)
        return sample
