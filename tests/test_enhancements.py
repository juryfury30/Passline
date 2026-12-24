"""Tests for the backend functions added with the redesign (portions, notes,
timeline, analytics extras, dish/hero media)."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import backend.media as media
from backend.analytics import get_average_order_value, get_average_turnaround_minutes, get_service_mix
from backend.menu import get_portions_available, save_menu_item
from backend.orders import get_order_timeline, place_order
from backend.scheduler import dispatch_next_order, mark_order_ready
from backend.storage import load_all_data


def make_data():
    return {
        "menu": {
            "A1": {"name": "Wrap", "category": "Wraps", "price": 100, "prep_time": 5, "recipe": {"Paneer": 0.15, "Tortilla": 1}},
        },
        "inventory": {
            "Paneer": {"stock": 1.0, "unit": "kg", "minimum_stock": 0.2, "cost_per_unit": 300},
            "Tortilla": {"stock": 4, "unit": "pcs", "minimum_stock": 1, "cost_per_unit": 10},
        },
        "stations": {"Station 1": {"name": "Station 1"}},
        "settings": {"gst_percent": 5, "express_surcharge_percent": 10, "bulk_order_threshold": 8,
                     "bottleneck_minutes": 20, "next_order_id": 1001, "next_sequence": 1},
        "orders": {},
    }


def test_portions_available_uses_the_scarcest_ingredient():
    data = make_data()
    # Paneer allows 6 portions (1.0 / 0.15), Tortilla only 4.
    assert get_portions_available(data["menu"]["A1"], data["inventory"]) == 4
    data["inventory"]["Tortilla"]["stock"] = 0
    assert get_portions_available(data["menu"]["A1"], data["inventory"]) == 0
    assert get_portions_available({"recipe": {}}, data["inventory"]) == 0
    assert get_portions_available({"recipe": {"Ghost": 1}}, data["inventory"]) == 0


def test_save_menu_item_stores_description_and_stays_backward_compatible():
    menu = {}
    ok, _ = save_menu_item(menu, "m9", "Toast", "Sides", 50, 3, {"Bread": 2}, "  Crispy  ")
    assert ok and menu["M9"]["description"] == "Crispy"
    ok, _ = save_menu_item(menu, "m8", "Tea", "Beverages", 30, 2, {"Milk": 0.1})  # old call style
    assert ok and menu["M8"]["description"] == ""


def test_order_notes_are_saved_and_trimmed():
    data = make_data()
    ok, _, order = place_order(data, "Asha", {"A1": 1}, "Standard", "  no onions  ")
    assert ok and order["notes"] == "no onions"
    ok, _, order = place_order(data, "Ben", {"A1": 1}, "Standard")
    assert ok and order["notes"] == ""
    ok, _, order = place_order(data, "Cy", {"A1": 1}, "Standard", "x" * 500)
    assert ok and len(order["notes"]) == 200


def test_order_timeline_follows_the_lifecycle():
    data = make_data()
    ok, _, order = place_order(data, "Asha", {"A1": 1})
    steps = dict(get_order_timeline(data["orders"][order["order_id"]]))
    assert steps["Order placed"] and steps["Sent to kitchen"] is None
    dispatch_next_order(data["orders"], data["stations"])
    mark_order_ready(data["orders"], data["stations"], order["order_id"])
    steps = dict(get_order_timeline(data["orders"][order["order_id"]]))
    assert steps["Sent to kitchen"] and steps["Ready for pickup"] and steps["Completed"] is None


def test_cancelled_order_timeline_ends_at_cancellation():
    timeline = get_order_timeline({"status": "Cancelled", "created_at": "2026-01-01T10:00:00", "cancelled_at": "2026-01-01T10:05:00"})
    assert [label for label, _ in timeline] == ["Order placed", "Cancelled"]


def test_new_analytics_helpers():
    data = make_data()
    assert get_average_order_value(data["orders"]) == 0.0
    assert get_average_turnaround_minutes(data["orders"]) is None
    place_order(data, "Asha", {"A1": 1}, "Express")
    place_order(data, "Ben", {"A1": 1}, "Standard")
    assert get_service_mix(data["orders"]) == {"Express": 1, "Bulk": 0, "Standard": 1}
    # 100 -> express 115.5 ; 100 -> standard 105 ; average 110.25
    assert get_average_order_value(data["orders"]) == 110.25
    orders = {"1": {"created_at": "2026-01-01T10:00:00", "ready_at": "2026-01-01T10:12:00"},
              "2": {"created_at": "2026-01-01T11:00:00", "ready_at": "2026-01-01T11:08:00"}}
    assert get_average_turnaround_minutes(orders) == 10.0


def test_media_helpers_find_save_and_remove_files(tmp_path, monkeypatch):
    monkeypatch.setattr(media, "STATIC_DIR", tmp_path)
    assert media.get_dish_image_url("M101") is None
    assert media.get_hero_media() == {"video": None, "image": None}

    from io import BytesIO
    from PIL import Image

    def photo(fmt):
        buffer = BytesIO()
        Image.new("RGB", (6, 4)).save(buffer, format=fmt)
        return buffer.getvalue()

    ok, _ = media.save_dish_image("m101", photo("PNG"), "photo.PNG")
    assert ok and media.get_dish_image_url("M101").startswith("app/static/dishes/M101.png?v=")
    assert not media.save_dish_image("M101", b"invalid", "again.jpg")[0]
    assert media.get_dish_image_path("M101").read_bytes() == photo("PNG")
    ok, _ = media.save_dish_image("M101", photo("JPEG"), "again.jpg")        # replaces, keeps exactly one photo
    assert ok and not (tmp_path / "dishes" / "M101.png").exists()
    assert media.get_dish_image_path("M101").name == "M101.jpg"

    assert not media.save_dish_image("M101", b"x", "notes.txt")[0]       # wrong type
    assert not media.save_dish_image("M101", b"x" * (media.MAX_IMAGE_BYTES + 1), "big.jpg")[0]
    assert not media.save_dish_image("", b"x", "a.jpg")[0]

    (tmp_path / "hero.mp4").write_bytes(b"v")
    (tmp_path / "hero.webp").write_bytes(b"i")
    hero = media.get_hero_media()
    assert hero["video"].startswith("app/static/hero.mp4") and hero["image"].startswith("app/static/hero.webp")

    assert media.remove_dish_image("M101") is True
    assert media.remove_dish_image("M101") is False


def test_sample_menu_has_descriptions():
    data = load_all_data()
    assert all(item.get("description") for item in data["menu"].values())


def test_photo_paths_are_confined_to_dishes(tmp_path, monkeypatch):
    monkeypatch.setattr(media, "STATIC_DIR", tmp_path)
    (tmp_path / "dishes").mkdir()
    hero = tmp_path / "HERO.jpg"
    hero.write_bytes(b"existing")
    assert not media.save_dish_image("../HERO", b"new", "upload.jpg")[0]
    assert not media.remove_dish_image("../HERO")
    assert media.get_dish_image_path("../HERO") is None
    assert hero.read_bytes() == b"existing"
