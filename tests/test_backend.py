"""Small assert-based tests. No testing classes or OOP features are used."""

from copy import deepcopy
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
from backend.storage import load_all_data


def fresh_data():
    data = deepcopy(load_all_data())
    data["orders"] = {}
    data["purchase_orders"] = {}
    data["waste_log"] = {}
    data["settings"]["next_order_id"] = 1001
    data["settings"]["next_sequence"] = 1
    return data


def test_sample_data_loads():
    data = fresh_data()
    assert len(data["menu"]) >= 5
    assert "Paneer" in data["inventory"]
    assert len(data["stations"]) >= 1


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


# --- Feature 1: Morning Prep Sheet & Auto Supplier PO ---
def test_prep_sheet_14_day_and_short_history():
    from datetime import datetime, timedelta
    from backend.inventory import build_morning_prep_sheet

    data = fresh_data()
    today = datetime.now().date()
    orders = {
        "1": {
            "status": "Completed",
            "completed_at": (today - timedelta(days=13)).isoformat() + "T12:00:00",
            "items": {"M101": {"name": "Paneer Tikka Wrap", "quantity": 14}},
        },
        "2": {
            "status": "Cancelled",
            "created_at": (today - timedelta(days=1)).isoformat() + "T12:00:00",
            "items": {"M101": {"name": "Paneer Tikka Wrap", "quantity": 100}},
        },
    }
    sheet = build_morning_prep_sheet(data["menu"], data["inventory"], orders, prep_date=today.isoformat())
    assert sheet["has_history"] and sheet["observation_days"] == 14
    m101 = next(r for r in sheet["items"] if r["item_id"] == "M101")
    assert m101["avg_daily_sales"] == 1.0 and m101["suggested_prep_qty"] == 1

    # Fewer than 14 days
    short_orders = {
        "1": {
            "status": "Completed",
            "completed_at": (today - timedelta(days=1)).isoformat() + "T12:00:00",
            "items": {"M101": {"name": "Paneer Tikka Wrap", "quantity": 4}},
        }
    }
    short_sheet = build_morning_prep_sheet(data["menu"], data["inventory"], short_orders, prep_date=today.isoformat())
    assert short_sheet["observation_days"] == 2
    assert next(r for r in short_sheet["items"] if r["item_id"] == "M101")["avg_daily_sales"] == 2.0

    # Empty history
    empty_sheet = build_morning_prep_sheet(data["menu"], data["inventory"], {}, prep_date=today.isoformat())
    assert not empty_sheet["has_history"] and empty_sheet["items"] == []


def test_prep_sheet_shared_ingredients_and_po_draft():
    from datetime import datetime
    from backend.inventory import build_morning_prep_sheet, generate_supplier_po_draft

    menu = {
        "D1": {"name": "Dish 1", "recipe": {"Cheese": 2}},
        "D2": {"name": "Dish 2", "recipe": {"Cheese": 3}},
    }
    inv = {"Cheese": {"stock": 10, "unit": "pcs"}}  # sufficient, no supplier
    orders = {
        "1": {
            "status": "Completed",
            "completed_at": datetime.now().date().isoformat() + "T10:00:00",
            "items": {"D1": {"quantity": 1}, "D2": {"quantity": 1}},
        }
    }
    sheet = build_morning_prep_sheet(menu, inv, orders, prep_date=datetime.now().date().isoformat())
    cheese_row = next(r for r in sheet["ingredients"] if r["ingredient"] == "Cheese")
    assert cheese_row["required_qty"] == 5 and cheese_row["shortfall"] == 0
    pos = {}
    ok, _, po = generate_supplier_po_draft(sheet, pos, inv)
    assert not ok and po is None

    # Create shortfall & verify missing supplier defaults to Unassigned + duplicate prevention
    inv["Cheese"]["stock"] = 1
    sheet2 = build_morning_prep_sheet(menu, inv, orders, prep_date=datetime.now().date().isoformat())
    ok1, _, po1 = generate_supplier_po_draft(sheet2, pos, inv)
    ok2, _, po2 = generate_supplier_po_draft(sheet2, pos, inv)
    assert ok1 and ok2 and po1["po_id"] == po2["po_id"] and len(pos) == 1
    assert po1["lines"][0]["quantity"] == 4 and po1["lines"][0]["supplier"] == "Unassigned"
    assert inv["Cheese"]["stock"] == 1  # draft must not alter stock


# --- Feature 2: Pass Hold Timer & Packaging Seal Checklist ---
def test_hold_timer_and_packaging_checklist():
    from datetime import datetime, timedelta
    from backend.orders import (
        PACKAGING_CHECKS,
        dispatch_ready_order,
        get_hold_status,
        update_packaging_checklist,
    )

    now = datetime.now().astimezone()
    settings = {"hold_warning_minutes": 5, "hold_critical_minutes": 10}
    orders = {
        "1": {"status": "Pending", "created_at": now.isoformat()},
        "2": {"status": "Ready", "ready_at": (now - timedelta(minutes=3)).isoformat()},
        "3": {"status": "Ready", "ready_at": (now - timedelta(minutes=6)).isoformat()},
        "4": {"status": "Ready", "ready_at": (now - timedelta(minutes=12)).isoformat(), "total": 100.0},
        "5": {"status": "Ready"},  # older order without ready_at
    }
    assert get_hold_status(orders["1"], settings, now)["status"] == "Not ready"
    assert get_hold_status(orders["2"], settings, now)["status"] == "Normal"
    assert get_hold_status(orders["3"], settings, now)["status"] == "Warning"
    assert get_hold_status(orders["4"], settings, now)["status"] == "Critical"
    assert get_hold_status(orders["5"], settings, now)["status"] == "Unknown"

    # Incomplete checklist blocks dispatch
    ok, msg = dispatch_ready_order(orders, "4", settings)
    assert not ok and "packaging checklist" in msg.lower()
    assert orders["4"]["status"] == "Ready"

    # Partial update persists
    partial = {"items_packed": True}
    update_packaging_checklist(orders, "4", partial)
    assert orders["4"]["packaging_checklist"]["items_packed"] is True
    assert not dispatch_ready_order(orders, "4", settings)[0]

    # Full checklist permits dispatch and preserves hold duration
    full = {k: True for k, _ in PACKAGING_CHECKS}
    update_packaging_checklist(orders, "4", full)
    ok, _ = dispatch_ready_order(orders, "4", settings)
    assert ok and orders["4"]["status"] == "Completed"
    assert orders["4"]["hold_duration_minutes"] >= 11.9


# --- Feature 3: Allergens, Modifications & Waste/Remake Log ---
def test_allergens_modifications_and_waste_log():
    from backend.analytics import get_waste_summary
    from backend.inventory import record_waste_or_remake
    from backend.menu import get_item_allergens

    data = fresh_data()
    # Missing metadata must be flagged unknown, never allergen-free
    unk = get_item_allergens(data["menu"]["M101"], data["inventory"])
    assert unk["unknown"] is True

    data["inventory"]["Paneer"]["allergens"] = ["Milk"]
    data["menu"]["M101"]["allergens"] = ["Wheat"]
    agg = get_item_allergens(data["menu"]["M101"], data["inventory"])
    assert "Milk" in agg["declared"] and "Wheat" in agg["declared"]

    # Distinguishable line items with allergy flag
    ok, _, order = place_order(
        data, "Asha", {"M101": 2}, "Standard",
        line_items=[
            {"item_id": "M101", "quantity": 1, "modification": "No Wheat wrap", "allergy_request": True},
            {"item_id": "M101", "quantity": 1, "modification": "Extra spicy", "allergy_request": False},
        ],
    )
    assert ok and len(order["line_items"]) == 2
    assert order["allergy_request"] is True
    assert len(order["allergen_mod_flags"]) == 1

    # Waste validation, remake deduction, duplicate guard, and missing cost handling
    bad_ok, _, _ = record_waste_or_remake(data, "ingredient", "Paneer", -1, "Expired ingredient")
    assert not bad_ok
    stock_before = data["inventory"]["Paneer"]["stock"]
    ok1, _, _ = record_waste_or_remake(data, "remake", "M101", 1, "Preparation error", submission_key="dup-1", deduct_inventory=True)
    assert ok1 and data["inventory"]["Paneer"]["stock"] == round(stock_before - 0.15, 4)
    # Duplicate key must not deduct again
    ok2, _, _ = record_waste_or_remake(data, "remake", "M101", 1, "Preparation error", submission_key="dup-1", deduct_inventory=True)
    assert not ok2 and data["inventory"]["Paneer"]["stock"] == round(stock_before - 0.15, 4)
    # Missing cost yields None instead of inventing values
    data["inventory"]["NoCost"] = {"stock": 5, "unit": "pcs", "minimum_stock": 1}
    ok3, _, rec = record_waste_or_remake(data, "ingredient", "NoCost", 1, "Other", deduct_inventory=False)
    assert ok3 and rec["estimated_cost"] is None
    summary = get_waste_summary(data["waste_log"])
    assert summary["total_records"] == 2 and summary["remake_count"] == 1
    assert "portions" in summary["by_unit"] and "pcs" in summary["by_unit"]


# --- Feature 4: Surge Guard & Channel Commission Tracker ---
def test_surge_guard_and_channel_commissions():
    from backend.analytics import get_channel_revenue_summary
    from backend.orders import (
        PACKAGING_CHECKS,
        calculate_channel_commission,
        dispatch_ready_order,
        save_channel_setting,
        validate_commission_rate,
    )
    from backend.scheduler import get_surge_status

    # Test with isolated station capacity & clean settings
    data = fresh_data()
    data["stations"] = {"S1": {"name": "S1"}}
    data["settings"]["bottleneck_minutes"] = 10
    data["settings"]["surge_protection_enabled"] = True

    s0 = get_surge_status(data["orders"], data["stations"], data["settings"])
    assert s0["state"] == "Normal"

    # Place M101 (8 min): busy (>= 60% of 10 min)
    ok, _, o1 = place_order(data, "Guest 1", {"M101": 1}, "Standard", channel="Swiggy")
    assert ok
    s1 = get_surge_status(data["orders"], data["stations"], data["settings"])
    assert s1["state"] == "Busy"

    # Second M101 (8+8=16 > 10 min): rejected when overloaded
    ok2, msg2, _ = place_order(data, "Guest 2", {"M101": 1}, "Standard")
    assert not ok2 and "overloaded" in msg2.lower()

    # Disabling surge protection allows acceptance
    data["settings"]["surge_protection_enabled"] = False
    ok3, _, o3 = place_order(data, "Guest 3", {"M104": 1}, "Standard", channel="Direct")
    assert ok3

    # Complete o1 and verify historical commission preserved when rate changes later
    assert not validate_commission_rate(-5)[0]
    assert not validate_commission_rate(105)[0]
    save_channel_setting(data["settings"], "Swiggy", 20.0, True)
    dispatch_next_order(data["orders"], data["stations"])
    mark_order_ready(data["orders"], data["stations"], o1["order_id"])
    data["orders"][o1["order_id"]]["packaging_checklist"] = {k: True for k, _ in PACKAGING_CHECKS}
    assert dispatch_ready_order(data["orders"], o1["order_id"], data["settings"])[0]
    comm_val, net_val = calculate_channel_commission(o1["total"], 20.0)
    assert data["orders"][o1["order_id"]]["commission_amount"] == comm_val
    assert data["orders"][o1["order_id"]]["net_revenue"] == net_val

    # Change Swiggy rate to 30%; old order must remain at 20%
    save_channel_setting(data["settings"], "Swiggy", 30.0, True)
    summary = get_channel_revenue_summary(data["orders"], data["settings"])
    assert summary["total_commission"] == comm_val
    assert summary["total_net"] == net_val
    assert summary["direct_revenue"] == 0.0

    # Capacity recovers once active order is completed
    data["settings"]["surge_protection_enabled"] = True
    s_after = get_surge_status(data["orders"], data["stations"], data["settings"])
    assert s_after["active_order_count"] == 1  # o3 still pending, o1 completed excluded


def test_per_station_priority_queues_and_ten_order_cap():
    from backend.scheduler import get_station_queue_map, is_kitchen_queue_full, sync_station_queues

    data = fresh_data()
    data["stations"] = {f"Counter {i}": {"name": f"Counter {i}"} for i in range(1, 5)}
    data["settings"]["surge_protection_enabled"] = False
    # Give abundant stock for stress test
    for ing in data["inventory"].values():
        ing["stock"] = 1000.0

    # 1. Place 10 orders -> 4 cooking (1 per station) + 6 queued across station queues
    for i in range(10):
        tier = "Express" if i == 6 else "Standard"
        cart = {"M103": 8} if i == 7 else {"M103": 1}  # i==7 is Bulk
        ok, msg, _ = place_order(data, f"G{i}", cart, tier)
        assert ok, msg
        sync_station_queues(data["orders"], data["stations"], data["settings"])

    active_stations = {o["station"] for o in data["orders"].values() if o["status"] == "Preparing"}
    assert len(active_stations) == 4, active_stations
    qmap = get_station_queue_map(data["orders"], data["stations"])
    assert sum(len(v) for v in qmap.values()) == 6

    # 2. Express & Bulk must jump ahead of Standard inside their own station queue
    for name, qlist in qmap.items():
        priorities = [o["priority"] for o in qlist]
        assert priorities == sorted(priorities), (name, priorities)

    # 3. Express placed after Standard jumps to #1 next spot on a station
    express_oid = next(oid for oid, o in data["orders"].items() if o["status"] == "Pending" and o["tier"] == "Express")
    exp_station = data["orders"][express_oid]["assigned_station"]
    assert qmap[exp_station][0]["order_id"] == express_oid
    active_on_exp = next(oid for oid, o in data["orders"].items() if o["status"] == "Preparing" and o["station"] == exp_station)
    mark_order_ready(data["orders"], data["stations"], active_on_exp)
    sync_station_queues(data["orders"], data["stations"], data["settings"])
    assert data["orders"][express_oid]["status"] == "Preparing"
    assert data["orders"][express_oid]["station"] == exp_station

    # 4. Fill all 4 station queues to exact cap (10 queued each = 40 queued + 4 cooking)
    data["orders"] = {}
    for i in range(44):
        ok, msg, _ = place_order(data, f"Cap{i}", {"M104": 1}, "Standard")
        assert ok, (i, msg)
        sync_station_queues(data["orders"], data["stations"], data["settings"])
    assert is_kitchen_queue_full(data["orders"], data["stations"], data["settings"]) is True
    qmap_full = get_station_queue_map(data["orders"], data["stations"])
    assert all(len(v) == 10 for v in qmap_full.values())


def test_item_level_splitting_one_item_per_station():
    from backend.scheduler import get_item_station_state, is_kitchen_item_queue_full, mark_item_task_ready, sync_item_station_queues

    data = fresh_data()
    data["stations"] = {f"Counter {i}": {"name": f"Counter {i}"} for i in range(1, 5)}
    data["settings"]["surge_protection_enabled"] = False
    for ing in data["inventory"].values():
        ing["stock"] = 1000.0

    # Single order with 5 items -> splits across 4 active stations (1 item each!) + 1 queued
    ok, msg, o1 = place_order(data, "Multi", {"M101": 1, "M102": 1, "M103": 2, "M104": 1}, "Standard")
    assert ok, msg
    sync_item_station_queues(data["orders"], data["stations"], data["settings"])
    st = get_item_station_state(data["orders"], data["stations"], data["settings"])
    assert all(st["active_by_station"][f"Counter {i}"] is not None for i in range(1, 5))
    assert sum(len(q) for q in st["queues_by_station"].values()) == 1

    # Express order jumps straight to #1 NEXT behind an active item
    ok2, _, o2 = place_order(data, "VIP", {"M105": 1}, "Express")
    assert ok2
    sync_item_station_queues(data["orders"], data["stations"], data["settings"])
    st2 = get_item_station_state(data["orders"], data["stations"], data["settings"])
    vip_task = o2["item_tasks"][0]
    vip_station = vip_task["assigned_station"]
    assert st2["queues_by_station"][vip_station][0]["task_id"] == vip_task["task_id"]

    # Completing active item on VIP's station immediately starts VIP's Express item
    active_task = st2["active_by_station"][vip_station]
    ok_r, _, info = mark_item_task_ready(data["orders"], data["stations"], active_task["task_id"], data["settings"])
    assert ok_r and info["order_ready"] is False  # other items of o1 still cooking!
    st3 = get_item_station_state(data["orders"], data["stations"], data["settings"])
    assert st3["active_by_station"][vip_station]["task_id"] == vip_task["task_id"]

    # Mark all remaining items of o1 Ready -> parent order auto-moves to Ready
    for _ in range(10):
        rem = [t for t in o1["item_tasks"] if t["status"] == "Preparing"]
        if not rem:
            break
        mark_item_task_ready(data["orders"], data["stations"], rem[0]["task_id"], data["settings"])
    assert o1["status"] == "Ready"

    # Full capacity check: 44 single items fills 4 active + 40 queued
    data["orders"] = {}
    for i in range(44):
        ok_c, _, _ = place_order(data, f"F{i}", {"M104": 1}, "Standard")
        assert ok_c
        sync_item_station_queues(data["orders"], data["stations"], data["settings"])
    assert is_kitchen_item_queue_full(data["orders"], data["stations"], data["settings"], incoming_units=1) is True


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
        test_prep_sheet_14_day_and_short_history,
        test_prep_sheet_shared_ingredients_and_po_draft,
        test_hold_timer_and_packaging_checklist,
        test_allergens_modifications_and_waste_log,
        test_surge_guard_and_channel_commissions,
        test_per_station_priority_queues_and_ten_order_cap,
        test_item_level_splitting_one_item_per_station,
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
