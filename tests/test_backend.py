"""Small assert-based tests. No testing classes or OOP features are used."""

import json
from pathlib import Path
import sys

PROJECT_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_DIR))

from backend.analytics import get_popular_dishes
from backend.inventory import get_low_stock_items
from backend.menu import get_dish_availability, parse_recipe_text
from backend.orders import calculate_bill, cancel_pending_order, place_order
from backend.scheduler import (
    dispatch_next_order,
    mark_order_completed,
    mark_order_ready,
    refresh_pending_etas,
)
from backend.storage import SAMPLE_DIR, DATA_FILES


def fresh_data():
    """Use pristine fixtures regardless of orders in the running restaurant."""
    return {key: json.loads((SAMPLE_DIR / filename).read_text(encoding="utf-8"))
            for key, filename in DATA_FILES.items()}


def test_sample_data_loads():
    data = fresh_data()
    assert len(data["menu"]) >= 5
    assert "Paneer" in data["inventory"]
    assert len(data["stations"]) >= 1


def test_new_menu_reserves_shared_stock_and_restores_it_on_cancel():
    data = fresh_data()
    cart = {f"M{i}": 1 for i in range(106, 111)}
    before = {key: item["stock"] for key, item in data["inventory"].items()}
    success, message, order = place_order(data, "Menu test", cart)
    assert success, message
    assert order["subtotal"] == 695
    for ingredient, amount in {"Cooked Rice": 0.4, "Butter": 0.025, "Sweet Corn": 0.08,
                               "Curd": 0.16, "Chocolate Brownie": 1}.items():
        assert data["inventory"][ingredient]["stock"] == round(before[ingredient] - amount, 4)
    assert cancel_pending_order(data, order["order_id"])[0]
    assert {key: item["stock"] for key, item in data["inventory"].items()} == before


def test_successful_order_deducts_stock():
    data = fresh_data()
    stock_before = data["inventory"]["Paneer"]["stock"]
    success, message, order = place_order(data, "Test Customer", {"M101": 2}, "Standard")
    assert success, message
    assert data["inventory"]["Paneer"]["stock"] == round(stock_before - 0.30, 4)
    assert order["status"] == "Pending"
    assert order["priority"] == 3


def test_full_cart_validation_prevents_partial_deduction():
    data = fresh_data()
    data["inventory"]["Cheese Slice"]["stock"] = 6
    cheese_before = data["inventory"]["Cheese Slice"]["stock"]
    paneer_before = data["inventory"]["Paneer"]["stock"]
    # Each dish alone can use four cheese slices, but together they need eight.
    success, message, order = place_order(
        data, "Test Customer", {"M102": 4, "M105": 4}, "Standard"
    )
    assert not success
    assert order is None
    assert data["inventory"]["Cheese Slice"]["stock"] == cheese_before
    assert data["inventory"]["Paneer"]["stock"] == paneer_before
    assert len(data["orders"]) == 0


def test_out_of_stock_dish_is_unavailable():
    data = fresh_data()
    data["inventory"]["Milk"]["stock"] = 0
    available, problems = get_dish_availability(data["menu"]["M104"], data["inventory"])
    assert not available
    assert problems


def test_express_order_gets_highest_priority():
    data = fresh_data()
    place_order(data, "Standard customer", {"M101": 1}, "Standard")
    success, message, express_order = place_order(data, "Express customer", {"M104": 1}, "Express")
    assert success, message
    assert express_order["priority"] == 1
    dispatched, message, order_id = dispatch_next_order(data["orders"], data["stations"])
    assert dispatched, message
    assert data["orders"][order_id]["customer"] == "Express customer"


def test_bulk_order_gets_second_priority_tier():
    data = fresh_data()
    success, message, order = place_order(data, "Bulk customer", {"M103": 8}, "Standard")
    assert success, message
    assert order["tier"] == "Bulk"
    assert order["priority"] == 2


def test_fifo_within_same_priority():
    data = fresh_data()
    first_success, first_message, first_order = place_order(data, "First", {"M101": 1}, "Standard")
    second_success, second_message, second_order = place_order(data, "Second", {"M104": 1}, "Standard")
    assert first_success and second_success, first_message + second_message
    dispatched, message, order_id = dispatch_next_order(data["orders"], data["stations"])
    assert dispatched, message
    assert order_id == first_order["order_id"]


def test_cancelled_pending_order_restores_stock():
    data = fresh_data()
    stock_before = data["inventory"]["Paneer"]["stock"]
    success, message, order = place_order(data, "Cancel Me", {"M101": 1}, "Standard")
    assert success, message
    success, message = cancel_pending_order(data, order["order_id"])
    assert success, message
    assert data["inventory"]["Paneer"]["stock"] == stock_before
    assert data["orders"][order["order_id"]]["status"] == "Cancelled"


def test_order_status_workflow():
    data = fresh_data()
    success, message, order = place_order(data, "Workflow", {"M104": 1}, "Standard")
    assert success, message
    dispatched, message, order_id = dispatch_next_order(data["orders"], data["stations"])
    assert dispatched, message
    assert data["orders"][order_id]["status"] == "Preparing"
    success, message = mark_order_ready(data["orders"], data["stations"], order_id)
    assert success, message
    success, message = mark_order_completed(data["orders"], order_id)
    assert success, message
    assert data["orders"][order_id]["status"] == "Completed"


def test_recipe_parser_rejects_unknown_ingredient():
    data = fresh_data()
    recipe, message = parse_recipe_text("Imaginary Ingredient=2", data["inventory"])
    assert recipe is None
    assert "not in inventory" in message


def test_low_stock_alert_is_separate_from_out_of_stock():
    data = fresh_data()
    data["inventory"]["Paneer"]["stock"] = 0.4
    assert "Paneer" in get_low_stock_items(data["inventory"])
    available, problems = get_dish_availability(data["menu"]["M101"], data["inventory"])
    assert available


def test_cancelled_orders_are_excluded_from_popular_dishes():
    data = fresh_data()
    success, message, order = place_order(data, "Cancelled", {"M103": 2}, "Standard")
    assert success, message
    cancel_pending_order(data, order["order_id"])
    assert get_popular_dishes(data["orders"]) == {}


def test_eta_simulation_respects_priority_on_one_station():
    data = fresh_data()
    data["stations"] = {"Only Station": {"name": "Only Station"}}
    success, message, standard_order = place_order(data, "Standard", {"M101": 1}, "Standard")
    assert success, message
    success, message, express_order = place_order(data, "Express", {"M104": 1}, "Express")
    assert success, message
    refresh_pending_etas(data["orders"], data["stations"])
    assert data["orders"][express_order["order_id"]]["eta_minutes"] == 3
    assert data["orders"][standard_order["order_id"]]["eta_minutes"] == 11


def test_dispatch_uses_least_loaded_station():
    data = fresh_data()
    success, message, first_order = place_order(data, "First", {"M101": 1}, "Standard")
    assert success, message
    dispatched, message, first_id = dispatch_next_order(data["orders"], data["stations"])
    assert dispatched, message
    first_station = data["orders"][first_id]["station"]

    success, message, second_order = place_order(data, "Second", {"M104": 1}, "Standard")
    assert success, message
    dispatched, message, second_id = dispatch_next_order(data["orders"], data["stations"])
    assert dispatched, message
    assert data["orders"][second_id]["station"] != first_station


def test_preparing_order_cannot_be_cancelled():
    data = fresh_data()
    success, message, order = place_order(data, "Already started", {"M104": 1}, "Standard")
    assert success, message
    dispatched, message, order_id = dispatch_next_order(data["orders"], data["stations"])
    assert dispatched, message
    success, message = cancel_pending_order(data, order_id)
    assert not success
    assert data["orders"][order_id]["status"] == "Preparing"


def test_configurable_express_bill_calculation():
    bill = calculate_bill(
        100.0,
        "Express",
        {"express_surcharge_percent": 10.0, "gst_percent": 5.0},
    )
    assert bill["subtotal"] == 100.0
    assert bill["express_fee"] == 10.0
    assert bill["tax_amount"] == 5.5
    assert bill["total"] == 115.5


def run_tests():
    test_functions = [
        test_sample_data_loads,
        test_successful_order_deducts_stock,
        test_full_cart_validation_prevents_partial_deduction,
        test_out_of_stock_dish_is_unavailable,
        test_express_order_gets_highest_priority,
        test_bulk_order_gets_second_priority_tier,
        test_fifo_within_same_priority,
        test_cancelled_pending_order_restores_stock,
        test_order_status_workflow,
        test_recipe_parser_rejects_unknown_ingredient,
        test_low_stock_alert_is_separate_from_out_of_stock,
        test_cancelled_orders_are_excluded_from_popular_dishes,
        test_eta_simulation_respects_priority_on_one_station,
        test_dispatch_uses_least_loaded_station,
        test_preparing_order_cannot_be_cancelled,
        test_configurable_express_bill_calculation,
    ]
    passed = 0
    failed = []
    for test_function in test_functions:
        try:
            test_function()
            passed += 1
            print(f"PASS: {test_function.__name__}")
        except Exception as error:
            failed.append((test_function.__name__, str(error)))
            print(f"FAIL: {test_function.__name__}: {error}")

    print(f"\nResult: {passed}/{len(test_functions)} tests passed.")
    if failed:
        raise SystemExit(1)


if __name__ == "__main__":
    run_tests()
