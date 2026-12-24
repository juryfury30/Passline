"""JSON file storage helpers. Data is kept as ordinary Python dictionaries."""

import json
import os
import shutil
from pathlib import Path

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


def read_json(file_path, default_value):
    """Read JSON data, returning a copy of the default when the file is absent."""
    if not file_path.exists():
        return json.loads(json.dumps(default_value))

    try:
        with file_path.open("r", encoding="utf-8") as file:
            return json.load(file)
    except (json.JSONDecodeError, OSError):
        # Do not silently overwrite a damaged file; return defaults for this run.
        return json.loads(json.dumps(default_value))


def write_json(file_path, data):
    """Write JSON through a temporary file to reduce the chance of partial saves."""
    file_path.parent.mkdir(parents=True, exist_ok=True)
    temporary_path = file_path.with_suffix(file_path.suffix + ".tmp")
    with temporary_path.open("w", encoding="utf-8") as file:
        json.dump(data, file, indent=2, ensure_ascii=False)
    os.replace(temporary_path, file_path)


def load_all_data():
    """Load every project data file into one dictionary."""
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    all_data = {}

    for data_key, file_name in DATA_FILES.items():
        live_path = DATA_DIR / file_name
        sample_path = SAMPLE_DIR / file_name
        if not live_path.exists() and sample_path.exists():
            shutil.copyfile(sample_path, live_path)
        default_data = read_json(sample_path, {})
        all_data[data_key] = read_json(live_path, default_data)

    return all_data


def save_all_data(all_data):
    """Save all project dictionaries to their matching JSON files."""
    for data_key, file_name in DATA_FILES.items():
        write_json(DATA_DIR / file_name, all_data.get(data_key, {}))


def reset_demo_data():
    """Restore the original sample menu, inventory, stations, settings and orders."""
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    for file_name in DATA_FILES.values():
        sample_path = SAMPLE_DIR / file_name
        live_path = DATA_DIR / file_name
        if sample_path.exists():
            shutil.copyfile(sample_path, live_path)
    return load_all_data()
