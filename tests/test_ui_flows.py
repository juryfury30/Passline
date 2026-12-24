"""End-to-end tests that drive the real Streamlit app (app.py) with AppTest.

Each test works on a temporary copy of the data folder, so the project's own
data/ files are never modified. Run with:  python -m pytest tests -q
"""

import json
import shutil
from pathlib import Path
import sys

import pytest

PROJECT_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_DIR))

from streamlit.testing.v1 import AppTest  # noqa: E402

import backend.storage as storage  # noqa: E402


@pytest.fixture()
def app(tmp_path, monkeypatch):
    data_dir = tmp_path / "data"
    shutil.copytree(PROJECT_DIR / "data/sample", data_dir / "sample")
    monkeypatch.setenv("KITCHEN_MANAGER_PIN", "2468")
    monkeypatch.setattr(storage, "DATA_DIR", data_dir)
    monkeypatch.setattr(storage, "SAMPLE_DIR", data_dir / "sample")
    # Start every test from the pristine sample data.
    storage.reset_demo_data()
    test_app = AppTest.from_file(str(PROJECT_DIR / "app.py"), default_timeout=30)
    test_app.data_dir = data_dir
    test_app.run()
    assert not test_app.exception
    return test_app


def read(app, name):
    return json.loads((app.data_dir / f"{name}.json").read_text(encoding="utf-8"))


def button(app, label=None, key=None):
    for candidate in app.button:
        if (key is not None and candidate.key == key) or (key is None and candidate.label == label):
            return candidate
    raise AssertionError(f"button not found: {label or key}")


def checkout(app, cart):
    if app.session_state["customer_view"] != "Menu":
        button(app, key="nav_customer_portal").click().run()
    for dish_id in cart:
        button(app, key=f"add_to_cart_{dish_id}").click().run()
    button(app, key="nav_cart").click().run()
    for dish_id, quantity in cart.items():
        if quantity != 1:
            app.number_input(key=f"edit_{dish_id}").set_value(quantity).run()
    button(app, key="checkout").click().run()


def place(app, cart, name="Asha", service="Standard"):
    """Add dishes through the real UI and check out."""
    checkout(app, cart)
    app.text_input(key="checkout_customer_name").set_value(name)
    app.radio(key="checkout_service_type").set_value(service)
    app.run()
    button(app, "Confirm and place order").click()
    app.run()
    assert not app.exception


def open_manager(app, section):
    button(app, key="nav_manager_portal").click()
    app.run()
    app.text_input(key="manager_pin_input").set_value("2468")
    button(app, "Login").click()
    app.run()
    app.radio(key="manager_navigation").set_value(section)
    app.run()
    assert not app.exception


def test_customer_page_renders_menu_and_category_filter(app):
    add_buttons = [b for b in app.button if (b.key or "").startswith("add_to_cart_")]
    assert len(add_buttons) == 10
    assert all(not b.disabled for b in add_buttons)
    category = app.radio(key="customer_category_filter")
    assert category.options[0] == "All" and "Burgers" in category.options
    category.set_value("Burgers")
    app.run()
    shown = [b.key for b in app.button if (b.key or "").startswith("add_to_cart_")]
    assert shown == ["add_to_cart_M102"]
    assert not app.exception


def test_place_order_deducts_stock_and_clears_cart(app):
    paneer_before = read(app, "inventory")["Paneer"]["stock"]
    place(app, {"M101": 2, "M102": 1}, name="Asha", service="Express")
    orders = read(app, "orders")
    assert list(orders) == ["1001"]
    order = orders["1001"]
    assert order["status"] == "Pending" and order["tier"] == "Express" and order["priority"] == 1
    # subtotal 2*160 + 140 = 460; +10% express = 506; +5% tax = 531.30
    assert order["total"] == 531.30
    assert read(app, "inventory")["Paneer"]["stock"] == round(paneer_before - 0.30, 4)
    assert app.session_state["customer_cart"] == {}
    assert app.session_state["track_order_id"] == "1001"


def test_checkout_requires_customer_name(app):
    checkout(app, {"M103": 1})
    button(app, "Confirm and place order").click()
    app.run()
    assert any("customer name" in e.value for e in app.error)
    assert read(app, "orders") == {}


def test_overselling_whole_cart_is_blocked(app):
    inventory = read(app, "inventory")
    inventory["Cheese Slice"]["stock"] = 6
    (app.data_dir / "inventory.json").write_text(json.dumps(inventory), encoding="utf-8")
    app.run()
    place(app, {"M102": 4, "M105": 4})
    assert read(app, "orders") == {}
    assert read(app, "inventory")["Cheese Slice"]["stock"] == 6
    assert any("Order not placed" in e.value for e in app.error)


def test_unavailable_dish_has_disabled_add_button(app):
    inventory = read(app, "inventory")
    inventory["Paneer"]["stock"] = 0.1
    (app.data_dir / "inventory.json").write_text(json.dumps(inventory), encoding="utf-8")
    app.run()
    assert button(app, key="add_to_cart_M101").disabled
    assert not button(app, key="add_to_cart_M102").disabled


def test_manager_pin_gate(app):
    button(app, key="nav_manager_portal").click()
    app.run()
    app.text_input(key="manager_pin_input").set_value("0000")
    button(app, "Login").click()
    app.run()
    assert any("Incorrect PIN" in e.value for e in app.error)
    assert not app.session_state["manager_authenticated"] if "manager_authenticated" in app.session_state else True
    app.text_input(key="manager_pin_input").set_value("2468")
    button(app, "Login").click()
    app.run()
    assert app.session_state["manager_authenticated"] is True
    assert not app.exception


def test_full_order_lifecycle_and_priority_order(app):
    place(app, {"M103": 1}, name="Standard Sam", service="Standard")   # order 1001
    place(app, {"M104": 1}, name="Express Eva", service="Express")     # order 1002
    open_manager(app, "Orders & Kitchen")

    # Express (1002) must be dispatched before the earlier Standard order (1001).
    button(app, "Dispatch next order").click()
    app.run()
    orders = read(app, "orders")
    assert orders["1002"]["status"] == "Preparing"
    assert orders["1001"]["status"] == "Pending"
    first_station = orders["1002"]["station"]

    button(app, "Dispatch next order").click()
    app.run()
    orders = read(app, "orders")
    assert orders["1001"]["status"] == "Preparing"
    assert orders["1001"]["station"] != first_station   # least-loaded station

    button(app, key="ready_1002").click()
    app.run()
    assert read(app, "orders")["1002"]["status"] == "Ready"
    button(app, key="complete_1002").click()
    app.run()
    assert read(app, "orders")["1002"]["status"] == "Completed"
    assert not app.exception


def test_cancel_pending_order_returns_stock(app):
    stock_before = read(app, "inventory")["Potato"]["stock"]
    place(app, {"M103": 2})
    assert read(app, "inventory")["Potato"]["stock"] < stock_before
    open_manager(app, "Orders & Kitchen")
    button(app, key="refund_1001").click()
    app.run()
    assert read(app, "orders")["1001"]["status"] == "Cancelled"
    assert read(app, "inventory")["Potato"]["stock"] == stock_before


def test_inventory_replenish_and_new_ingredient(app):
    open_manager(app, "Inventory")
    before = read(app, "inventory")["Milk"]["stock"]
    app.selectbox[0].set_value("Milk").run()
    app.number_input[0].set_value(2.0)
    button(app, "Add stock").click()
    app.run()
    assert read(app, "inventory")["Milk"]["stock"] == round(before + 2.0, 4)

    next(field for field in app.text_input if field.label == "Ingredient name").set_value("Basil")
    button(app, "Add ingredient").click()
    app.run()
    assert "Basil" in read(app, "inventory")
    assert not app.exception


def test_menu_add_dish_station_and_settings(app):
    open_manager(app, "Menu & Recipes")
    app.text_input(key="menu_id_New dish").set_value("m111")
    app.text_input(key="menu_name_New dish").set_value("Butter Toast")
    app.text_area(key="menu_recipe_New dish").set_value("Bread=2; Butter=0.02")
    button(app, "Save dish").click()
    app.run()
    assert read(app, "menu")["M111"]["name"] == "Butter Toast"

    app.radio(key="manager_navigation").set_value("Workstations")
    app.run()
    app.text_input[0].set_value("Station 3")
    button(app, "Add workstation").click()
    app.run()
    assert "Station 3" in read(app, "stations")

    app.radio(key="manager_navigation").set_value("Settings")
    app.run()
    app.number_input[0].set_value(12.0)
    button(app, "Save settings").click()
    app.run()
    assert read(app, "settings")["gst_percent"] == 12.0
    assert not app.exception


@pytest.mark.parametrize(
    "section",
    ["Overview", "Menu & Recipes", "Inventory", "Orders & Kitchen", "Workstations", "Settings", "Analytics", "Demo Data"],
)
def test_every_manager_section_renders_with_and_without_orders(app, section):
    open_manager(app, section)
    place_orders_app = AppTest.from_file(str(PROJECT_DIR / "app.py"), default_timeout=30)
    place_orders_app.data_dir = app.data_dir
    place_orders_app.run()
    place(place_orders_app, {"M101": 3, "M102": 1}, name="<b>Tag & Co</b>", service="Express")
    place(place_orders_app, {"M103": 9}, name="Bulk Buyer")
    app.run()
    assert not app.exception


def test_details_match_visible_dishes(app):
    button(app, key="details_M103").click()
    app.run()
    assert app.number_input(key="detail_quantity_M103").value == 1
    app.radio(key="customer_category_filter").set_value("Burgers")
    app.run()
    assert [b.key for b in app.button if (b.key or "").startswith("details_")] == ["details_M102"]
    button(app, key="details_M102").click().run()
    assert app.number_input(key="detail_quantity_M102").value == 1
    assert not app.exception


def test_order_notes_reach_the_kitchen_and_are_cleared_for_next_order(app):
    checkout(app, {"M103": 1})
    app.text_input(key="checkout_customer_name").set_value("Noor")
    app.text_area(key="checkout_notes").set_value("extra spicy")
    button(app, "Confirm and place order").click()
    app.run()
    assert read(app, "orders")["1001"]["notes"] == "extra spicy"
    assert not app.exception

    checkout(app, {"M103": 1})
    assert app.text_area(key="checkout_notes").value == ""


def test_dish_description_saved_from_manager_form(app):
    open_manager(app, "Menu & Recipes")
    app.selectbox(key="manager_menu_select").set_value("M101")
    app.run()
    app.text_area(key="menu_description_M101").set_value("Smoky and fresh.")
    button(app, "Save dish").click()
    app.run()
    assert read(app, "menu")["M101"]["description"] == "Smoky and fresh."
    assert not app.exception


def test_station_load_and_inventory_filter_render(app):
    place(app, {"M101": 1})
    open_manager(app, "Overview")
    app.radio(key="manager_navigation").set_value("Workstations")
    app.run()
    assert "Station 2" in app.selectbox[0].options
    assert not app.exception
    app.radio(key="manager_navigation").set_value("Inventory")
    app.run()
    app.radio(key="inventory_filter").set_value("Needs attention")
    app.run()
    assert not app.exception


def test_discovery_and_reset(app):
    app.text_input(key="dish_search").set_value("MINT sauce").run()
    assert [b.key for b in app.button if (b.key or "").startswith("add_to_cart")] == ["add_to_cart_M101"]
    app.text_input(key="dish_search").set_value("nonexistent").run()
    button(app, "Clear filters").click().run()
    app.selectbox(key="dish_sort").set_value("Quickest").run()
    assert next(b.key for b in app.button if (b.key or "").startswith("add_to_cart")) == "add_to_cart_M104"
    assert not app.exception


def test_edit_cart_and_recommendation(app):
    checkout(app, {"M103": 3})
    assert app.session_state["customer_cart"] == {"M103": 3}
    app.text_input(key="checkout_customer_name").set_value("Test")
    button(app, "Confirm and place order").click().run()
    assert read(app, "orders")["1001"]["items"]["M103"]["quantity"] == 3
    button(app, key="nav_customer_portal").click().run()
    assert next(b.key for b in app.button if (b.key or "").startswith("add_to_cart")) == "add_to_cart_M103"
    assert not app.exception


def test_cart_and_notes_survive_navigation_and_removal(app):
    checkout(app, {"M101": 2, "M104": 1})
    app.text_area(key="checkout_notes").set_value("No sugar").run()
    button(app, key="nav_customer_portal").click().run()
    button(app, key="nav_cart").click().run()
    button(app, key="remove_M101").click().run()
    assert app.session_state["customer_cart"] == {"M104": 1}
    button(app, key="checkout").click().run()
    assert app.text_area(key="checkout_notes").value == "No sugar"
    assert not app.exception


def test_price_change_requires_fresh_confirmation(app):
    checkout(app, {"M101": 1})
    menu = read(app, "menu")
    menu["M101"]["price"] = 999
    (app.data_dir / "menu.json").write_text(json.dumps(menu), encoding="utf-8")
    app.text_input(key="checkout_customer_name").set_value("Kai")
    button(app, "Confirm and place order").click().run()
    assert read(app, "orders") == {}
    assert any("Order details changed" in w.value for w in app.warning)
    button(app, "Confirm and place order").click().run()
    assert read(app, "orders")["1001"]["subtotal"] == 999
    assert not app.exception


def test_tracking_privacy_and_updates_across_sessions(app):
    place(app, {"M103": 1}, name="Private name")
    assert any(t.value == "Private name" for t in app.text)
    other = AppTest.from_file(str(PROJECT_DIR / "app.py"), default_timeout=30).run()
    button(other, key="nav_track").click().run()
    other.text_input(key="track_order_id").set_value("1001").run()
    assert not other.exception
    assert any("original ordering session" in t.value for t in other.caption)
    assert all("Private name" not in t.value for t in other.text)
    open_manager(other, "Orders & Kitchen")
    for action, stage in [({"label": "Dispatch next order"}, "Preparing"),
                          ({"key": "ready_1001"}, "Ready"),
                          ({"key": "complete_1001"}, "Completed")]:
        button(other, **action).click().run()
        button(app, key="refresh_tracking").click().run()
        assert read(app, "orders")["1001"]["status"] == stage
        assert any(f"<h2>{stage}</h2>" in t.value for t in app.get("html"))
        assert not app.exception and not other.exception
