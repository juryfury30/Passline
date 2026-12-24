"""Regression checks using disposable JSON files and independent session snapshots."""

from copy import deepcopy

import pytest

from backend import storage
from backend.menu import parse_recipe_text
from backend.orders import calculate_bill, cancel_pending_order, place_order
from backend.scheduler import dispatch_next_order, mark_order_completed


@pytest.fixture
def kitchen(tmp_path, monkeypatch):
    monkeypatch.setattr(storage, "DATA_DIR", tmp_path)
    return storage.load_all_data()


def test_older_session_cannot_erase_an_order(kitchen):
    stale = storage.load_all_data()
    assert place_order(kitchen, "One", {"M101": 1})[0]
    storage.save_all_data(kitchen)
    assert place_order(stale, "Two", {"M101": 2})[0]
    with pytest.raises(RuntimeError):
        storage.save_all_data(stale)
    saved = storage.load_all_data()
    assert saved["orders"]["1001"]["customer"] == "One"
    assert saved["inventory"] == kitchen["inventory"]


def test_write_failure_rolls_back(kitchen, monkeypatch):
    before = storage.load_all_data()
    write = storage.write_json

    def fail_order_save(path, records):
        if path.name == "orders.json":
            raise OSError("disk error")
        write(path, records)

    monkeypatch.setattr(storage, "write_json", fail_order_save)
    assert place_order(kitchen, "One", {"M101": 1})[0]
    with pytest.raises(OSError):
        storage.save_all_data(kitchen)
    assert storage.load_all_data() == before


@pytest.mark.parametrize("damage", ["{", "[]", '{"id":null}', '{"id":{"total":NaN}}'])
def test_corrupted_records_are_never_replaced(kitchen, damage):
    path = storage.DATA_DIR / "orders.json"
    path.write_text(damage, encoding="utf-8")
    with pytest.raises(ValueError):
        storage.load_all_data()
    with pytest.raises(ValueError):
        storage.save_all_data(kitchen)
    assert path.read_text(encoding="utf-8") == damage


def test_missing_file_in_live_set_does_not_reseed_stock(kitchen):
    path = storage.DATA_DIR / "inventory.json"
    path.unlink()
    with pytest.raises(FileNotFoundError):
        storage.load_all_data()
    assert not path.exists()


def test_failed_first_run_can_retry(tmp_path, monkeypatch):
    monkeypatch.setattr(storage, "DATA_DIR", tmp_path)
    write = storage.write_json

    def fail_settings(path, records):
        if path.name == "settings.json":
            raise OSError("disk full")
        write(path, records)

    with monkeypatch.context() as patch:
        patch.setattr(storage, "write_json", fail_settings)
        with pytest.raises(OSError):
            storage.load_all_data()
    assert not list(tmp_path.glob("*.json"))
    assert storage.load_all_data()["menu"]


def test_nonfinite_tax_string_is_rejected(kitchen):
    kitchen["settings"]["gst_percent"] = "NaN"
    with pytest.raises(ValueError):
        storage.save_all_data(kitchen)
    assert storage.load_all_data()["settings"]["gst_percent"] == 5


def test_restored_counters_preserve_history_fifo_and_priority(kitchen):
    kitchen["settings"]["bulk_order_threshold"] = 2
    first = place_order(kitchen, "One", {"M101": 2}, "Express")[2]
    kitchen["settings"].update(next_order_id=1001, next_sequence=1)
    second = place_order(kitchen, "Two", {"M102": 2}, "Express")[2]
    bulk = place_order(kitchen, "Three", {"M101": 1, "M102": 1})[2]
    assert bulk["priority"] == 2
    assert first["priority"] == second["priority"] == 1
    assert second["sequence"] > first["sequence"]
    assert len(kitchen["orders"]) == 3
    assert dispatch_next_order(kitchen["orders"], kitchen["stations"])[2] == first["order_id"]
    assert not mark_order_completed(kitchen["orders"], first["order_id"])[0]


def test_refund_is_complete_and_only_once(kitchen):
    original = deepcopy(kitchen["inventory"])
    order_id = place_order(kitchen, "One", {"M101": 2})[2]["order_id"]
    mint = kitchen["inventory"].pop("Mint Sauce")
    before = deepcopy(kitchen["inventory"])
    assert not cancel_pending_order(kitchen, order_id)[0]
    assert kitchen["inventory"] == before
    kitchen["inventory"]["Mint Sauce"] = mint
    assert cancel_pending_order(kitchen, order_id)[0]
    assert not cancel_pending_order(kitchen, order_id)[0]
    assert kitchen["inventory"] == original


def test_invalid_quantities_do_not_mutate_stock(kitchen):
    before = deepcopy(kitchen)
    for quantity in (1.5, True, float("inf"), float("nan"), "1.5", -1, 0):
        assert not place_order(kitchen, "One", {"M101": quantity})[0]
    for amount in ("nan", "Infinity", "0.000001"):
        assert parse_recipe_text(f"Paneer={amount}", kitchen["inventory"])[0] is None
    assert kitchen == before


def test_bill_rounds_each_line_to_paise(kitchen):
    bill = calculate_bill(100.05, "Express", kitchen["settings"])
    assert bill["express_fee"] == 10.01
    assert bill["tax_amount"] == 5.50
    assert bill["total"] == 115.56
