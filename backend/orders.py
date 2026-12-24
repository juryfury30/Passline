"""Order creation, complete-cart validation, billing and cancellation."""

from datetime import datetime
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP

from backend.menu import get_item_allergens
from backend.scheduler import get_surge_status, refresh_pending_etas

DEFAULT_HOLD_WARNING_MINUTES = 5.0
DEFAULT_HOLD_CRITICAL_MINUTES = 10.0

PACKAGING_CHECKS = (
    ("items_packed", "All ordered items packed"),
    ("quantities_verified", "Item quantities verified"),
    ("packaging_sealed", "Packaging sealed"),
    ("label_attached", "Order label attached"),
    ("instructions_checked", "Special instructions checked"),
)

DEFAULT_CHANNELS = {
    "Direct": {"enabled": True, "commission_percent": 0.0},
    "Swiggy": {"enabled": True, "commission_percent": 25.0},
    "Zomato": {"enabled": True, "commission_percent": 25.0},
    "Other": {"enabled": True, "commission_percent": 15.0},
}


def _round_money(value):
    return float(Decimal(str(value)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))


def get_channel_settings(settings):
    """Return configured channels merged safely with defaults."""
    configured = settings.get("channels") if isinstance(settings.get("channels"), dict) else {}
    merged = {}
    for name, default_row in DEFAULT_CHANNELS.items():
        raw = configured.get(name, {}) if isinstance(configured.get(name), dict) else {}
        merged[name] = {
            "enabled": bool(raw.get("enabled", default_row["enabled"])),
            "commission_percent": float(raw.get("commission_percent", default_row["commission_percent"])),
        }
    for name, raw in configured.items():
        if name not in merged and isinstance(raw, dict):
            merged[name] = {
                "enabled": bool(raw.get("enabled", True)),
                "commission_percent": float(raw.get("commission_percent", 0.0)),
            }
    return merged


def validate_commission_rate(rate_percent):
    """Validate commission percentage is a finite number in [0, 100]."""
    try:
        dec = Decimal(str(rate_percent))
    except (InvalidOperation, TypeError, ValueError):
        return False, "Commission percentage must be a number."
    if dec < Decimal("0") or dec > Decimal("100"):
        return False, "Commission percentage must be between 0 and 100."
    return True, "Valid"


def save_channel_setting(settings, channel_name, commission_percent, enabled=True):
    """Save one channel's commission settings without altering historical orders."""
    cleaned_name = str(channel_name).strip()
    if not cleaned_name:
        return False, "Enter a channel name."
    ok, msg = validate_commission_rate(commission_percent)
    if not ok:
        return False, msg
    channels = get_channel_settings(settings)
    channels[cleaned_name] = {
        "enabled": bool(enabled),
        "commission_percent": float(Decimal(str(commission_percent)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)),
    }
    settings["channels"] = channels
    return True, f"Channel '{cleaned_name}' saved."


def calculate_channel_commission(gross_revenue, rate_percent):
    """Decimal-safe commission calculation returning (commission, net_revenue)."""
    gross = Decimal(str(gross_revenue or 0)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    rate = Decimal(str(rate_percent or 0))
    commission = (gross * rate / Decimal("100")).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    net = (gross - commission).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    return float(commission), float(net)


def apply_order_commission(order, settings):
    """Preserve the applicable commission rate and amounts on an order once finalized."""
    if order.get("commission_finalized"):
        return order
    channel = str(order.get("channel") or "Direct")
    channels = get_channel_settings(settings)
    rate = float(channels.get(channel, {}).get("commission_percent", 0.0))
    gross = _round_money(order.get("total", 0))
    commission, net = calculate_channel_commission(gross, rate)
    order["channel"] = channel
    order["commission_rate_percent"] = rate
    order["commission_basis"] = "order_total"
    order["commission_amount"] = commission
    order["net_revenue"] = net
    order["commission_finalized"] = True
    return order


def get_hold_thresholds(settings=None):
    cfg = settings or {}
    warn = float(cfg.get("hold_warning_minutes", DEFAULT_HOLD_WARNING_MINUTES))
    crit = float(cfg.get("hold_critical_minutes", DEFAULT_HOLD_CRITICAL_MINUTES))
    if crit < warn:
        crit = warn
    return warn, crit


def get_hold_status(order, settings=None, now=None):
    """Compute pass hold duration and status ('Not ready', 'Normal', 'Warning', 'Critical', 'Unknown')."""
    status = order.get("status", "")
    ready_ts = order.get("ready_at")
    if status in ("Pending", "Preparing", "Cancelled") and not ready_ts:
        return {"duration_minutes": None, "status": "Not ready", "ready_at": None, "dispatched": False}
    if not ready_ts:
        return {"duration_minutes": None, "status": "Unknown", "ready_at": None, "dispatched": status == "Completed"}

    warn_min, crit_min = get_hold_thresholds(settings)
    if order.get("hold_duration_minutes") is not None:
        duration = max(0.0, float(order["hold_duration_minutes"]))
        dispatched = True
    else:
        try:
            ready_dt = datetime.fromisoformat(str(ready_ts))
            end_raw = order.get("dispatched_at") or order.get("completed_at")
            if end_raw and status == "Completed":
                end_dt = datetime.fromisoformat(str(end_raw))
                dispatched = True
            else:
                end_dt = now or datetime.now().astimezone()
                dispatched = False
            if ready_dt.tzinfo is None and end_dt.tzinfo is not None:
                end_dt = end_dt.replace(tzinfo=None)
            elif ready_dt.tzinfo is not None and end_dt.tzinfo is None:
                ready_dt = ready_dt.replace(tzinfo=None)
            duration = round(max(0.0, (end_dt - ready_dt).total_seconds() / 60.0), 1)
        except (TypeError, ValueError):
            return {"duration_minutes": None, "status": "Unknown", "ready_at": ready_ts, "dispatched": False}

    if duration >= crit_min:
        level = "Critical"
    elif duration >= warn_min:
        level = "Warning"
    else:
        level = "Normal"
    return {"duration_minutes": duration, "status": level, "ready_at": ready_ts, "dispatched": dispatched}


def get_packaging_checklist(order):
    """Return normalized checklist dict {check_key: bool} for an order."""
    saved = order.get("packaging_checklist") if isinstance(order.get("packaging_checklist"), dict) else {}
    return {key: bool(saved.get(key, False)) for key, _ in PACKAGING_CHECKS}


def get_incomplete_packaging_checks(order):
    """List human-readable labels of packaging checks still incomplete."""
    checklist = get_packaging_checklist(order)
    return [label for key, label in PACKAGING_CHECKS if not checklist.get(key, False)]


def update_packaging_checklist(orders, order_id, checks):
    """Persist packaging check completion for an order before dispatch."""
    order_key = str(order_id)
    if order_key not in orders:
        return False, "Order not found."
    order = orders[order_key]
    if order.get("status") == "Completed":
        return False, "Checklist cannot be changed after dispatch."
    normalized = {key: bool(checks.get(key, False)) for key, _ in PACKAGING_CHECKS}
    order["packaging_checklist"] = normalized
    order["packaging_updated_at"] = datetime.now().astimezone().isoformat(timespec="seconds")
    return True, "Packaging checklist saved."


def dispatch_ready_order(orders, order_id, settings=None):
    """Dispatch a Ready order only after all packaging checks are completed.

    Stops the pass hold timer, preserves hold_duration_minutes, and snapshots commission.
    """
    order_key = str(order_id)
    if order_key not in orders:
        return False, "Order not found."
    order = orders[order_key]
    if order.get("status") != "Ready":
        return False, "Only a Ready order can be dispatched."
    incomplete = get_incomplete_packaging_checks(order)
    if incomplete:
        return False, "Complete packaging checklist before dispatch: " + ", ".join(incomplete) + "."

    now_dt = datetime.now().astimezone()
    hold_info = get_hold_status(order, settings=settings, now=now_dt)
    if hold_info["duration_minutes"] is not None:
        order["hold_duration_minutes"] = hold_info["duration_minutes"]
    order["dispatched_at"] = now_dt.isoformat(timespec="seconds")
    order["completed_at"] = now_dt.isoformat(timespec="seconds")
    order["status"] = "Completed"
    apply_order_commission(order, settings or {})
    return True, f"Order #{order_key} dispatched."


def flag_allergen_modifications(modification_text, declared_allergens):
    """Flag modification terms that match any explicitly declared allergen."""
    text = str(modification_text or "").lower()
    if not text or not declared_allergens:
        return []
    flagged = []
    for allergen in declared_allergens:
        a = str(allergen).strip()
        if a and a.lower() in text:
            flagged.append(a)
    return flagged


def _get_cart_requirements(menu, cart):
    """Combine ingredient needs across the entire cart before stock is changed."""
    total_requirements = {}
    item_snapshots = {}
    total_units = 0
    subtotal = 0.0
    prep_minutes = 0

    for item_id, raw_quantity in cart.items():
        if item_id not in menu:
            return None, None, 0, 0.0, 0, f"Menu item {item_id} no longer exists."
        try:
            quantity = int(raw_quantity)
        except (TypeError, ValueError):
            return None, None, 0, 0.0, 0, "Every item quantity must be a whole number."
        if quantity <= 0:
            return None, None, 0, 0.0, 0, "Every item quantity must be at least one."

        item = menu[item_id]
        recipe = item.get("recipe", {})
        if not recipe:
            return None, None, 0, 0.0, 0, f"{item.get('name', item_id)} has no recipe configured."

        for ingredient_name, amount_per_dish in recipe.items():
            needed = float(amount_per_dish) * quantity
            total_requirements[ingredient_name] = (
                total_requirements.get(ingredient_name, 0.0) + needed
            )

        item_snapshots[item_id] = {
            "name": item.get("name", item_id),
            "quantity": quantity,
            "unit_price": float(item.get("price", 0)),
            "prep_time": int(item.get("prep_time", 0)),
            "recipe": dict(recipe),
        }
        total_units += quantity
        subtotal += float(item.get("price", 0)) * quantity
        # Simple conservative estimate: this workstation prepares line items in sequence.
        prep_minutes += int(item.get("prep_time", 0)) * quantity

    return total_requirements, item_snapshots, total_units, subtotal, prep_minutes, None


def calculate_bill(subtotal, requested_service, settings):
    """Calculate surcharge, configurable tax and final bill."""
    express_surcharge_percent = float(settings.get("express_surcharge_percent", 0))
    gst_percent = float(settings.get("gst_percent", 0))
    express_fee = 0.0
    if requested_service == "Express":
        express_fee = subtotal * express_surcharge_percent / 100

    taxable_amount = subtotal + express_fee
    tax_amount = taxable_amount * gst_percent / 100
    total = taxable_amount + tax_amount

    return {
        "subtotal": round(subtotal, 2),
        "express_fee": round(express_fee, 2),
        "gst_percent": gst_percent,
        "tax_amount": round(tax_amount, 2),
        "total": round(total, 2),
    }


def classify_order_tier(total_units, requested_service, settings):
    """Return (tier, priority). Express always wins; otherwise Bulk starts at the threshold."""
    bulk_threshold = int(settings.get("bulk_order_threshold", 8))
    if requested_service == "Express":
        return "Express", 1
    if total_units >= bulk_threshold:
        return "Bulk", 2
    return "Standard", 3


def _find_stock_problems(requirements, inventory):
    """List a readable problem for every ingredient the combined cart cannot be served from."""
    problems = []
    for ingredient_name, required_quantity in requirements.items():
        if ingredient_name not in inventory:
            problems.append(f"{ingredient_name} is missing from inventory.")
            continue
        available_quantity = float(inventory[ingredient_name].get("stock", 0))
        if available_quantity + 1e-9 < required_quantity:
            unit = inventory[ingredient_name].get("unit", "units")
            problems.append(
                f"{ingredient_name}: need {required_quantity:g} {unit}, "
                f"but only {available_quantity:g} {unit} is available."
            )
    return problems


def get_cart_stock_problems(menu, inventory, cart):
    """Check a whole cart against current stock without changing anything."""
    if not cart:
        return []
    requirements, _, _, _, _, error = _get_cart_requirements(menu, cart)
    if error:
        return [error]
    return _find_stock_problems(requirements, inventory)


def summarize_cart(menu, cart, requested_service, settings):
    """Describe a cart for display: lines, units, bill and the tier it would receive.

    Items that no longer exist on the menu are skipped, so a stale browser session
    never produces a wrong total.
    """
    lines = []
    total_units = 0
    subtotal = 0.0
    for item_id, raw_quantity in cart.items():
        if item_id not in menu:
            continue
        try:
            quantity = int(raw_quantity)
        except (TypeError, ValueError):
            continue
        if quantity <= 0:
            continue
        item = menu[item_id]
        unit_price = float(item.get("price", 0))
        lines.append({
            "item_id": item_id,
            "name": item.get("name", item_id),
            "quantity": quantity,
            "unit_price": unit_price,
            "line_total": round(unit_price * quantity, 2),
        })
        total_units += quantity
        subtotal += unit_price * quantity

    tier, priority = classify_order_tier(total_units, requested_service, settings)
    return {
        "lines": lines,
        "total_units": total_units,
        "subtotal": round(subtotal, 2),
        "bill": calculate_bill(subtotal, requested_service, settings),
        "tier": tier,
        "priority": priority,
    }


def get_order_age_minutes(order, now=None):
    """Whole minutes since an order was placed (0 when the timestamp is missing)."""
    try:
        placed = datetime.fromisoformat(order["created_at"])
    except (KeyError, TypeError, ValueError):
        return 0
    current = now or datetime.now().astimezone()
    if placed.tzinfo is None:
        current = current.replace(tzinfo=None)
    return max(0, int((current - placed).total_seconds() // 60))


def place_order(
    data,
    customer_name,
    cart,
    requested_service="Standard",
    notes="",
    channel="Direct",
    item_modifications=None,
    allergy_request=False,
    allergy_note="",
    line_items=None,
):
    """Validate the entire cart, enforce surge guard, deduct ingredients once, and create an order."""
    menu = data["menu"]
    inventory = data["inventory"]
    settings = data["settings"]
    orders = data["orders"]

    if not customer_name.strip():
        return False, "Enter a customer name before placing the order.", None
    if not cart:
        return False, "Your cart is empty.", None
    if requested_service not in ("Standard", "Express"):
        return False, "Choose Standard or Express service.", None

    channels = get_channel_settings(settings)
    cleaned_channel = str(channel or "Direct").strip()
    if cleaned_channel not in channels or not channels[cleaned_channel].get("enabled", True):
        return False, f"Order channel '{cleaned_channel}' is unavailable.", None

    requirements, item_snapshots, total_units, subtotal, prep_minutes, error = (
        _get_cart_requirements(menu, cart)
    )
    if error:
        return False, error, None

    # Feature 4: enforce surge guard strictly inside backend order creation
    surge = get_surge_status(orders, data["stations"], settings, additional_minutes=prep_minutes)
    if surge["enabled"] and surge["state"] == "Overloaded":
        return (
            False,
            f"Kitchen is currently overloaded ({surge['current_total_workload']:g}/{surge['total_capacity_minutes']:g} min capacity). "
            "New orders are temporarily paused; please try again shortly.",
            None,
        )

    # Validate combined cart requirements first. No stock is deducted here.
    stock_problems = _find_stock_problems(requirements, inventory)
    if stock_problems:
        return False, "Order not placed. " + " ".join(stock_problems), None

    # Build per-line modifications & allergen snapshots cleanly
    mod_map = item_modifications if isinstance(item_modifications, dict) else {}
    order_allergens = []
    seen_allergens = set()
    unknown_allergen_items = []
    flagged_allergen_mods = []
    normalized_lines = []

    if isinstance(line_items, list) and line_items:
        for idx, raw_line in enumerate(line_items, start=1):
            lid = raw_line.get("item_id")
            if lid not in menu:
                continue
            allergen_info = get_item_allergens(menu[lid], inventory)
            mod_text = str(raw_line.get("modification", "")).strip()[:160]
            line_allergy = bool(raw_line.get("allergy_request", False))
            flagged = flag_allergen_modifications(mod_text, allergen_info["declared"])
            for a in allergen_info["declared"]:
                if a.lower() not in seen_allergens:
                    seen_allergens.add(a.lower())
                    order_allergens.append(a)
            if allergen_info["unknown"]:
                unknown_allergen_items.append(menu[lid].get("name", lid))
            if flagged:
                flagged_allergen_mods.append({"item": menu[lid].get("name", lid), "allergens": flagged, "modification": mod_text})
            normalized_lines.append({
                "line_id": f"L{idx}",
                "item_id": lid,
                "name": menu[lid].get("name", lid),
                "quantity": int(raw_line.get("quantity", 1)),
                "modification": mod_text,
                "allergy_request": line_allergy,
                "declared_allergens": list(allergen_info["declared"]),
                "allergens_unknown": allergen_info["unknown"],
                "allergen_mod_flags": flagged,
            })
    else:
        for idx, (item_id, snap) in enumerate(item_snapshots.items(), start=1):
            allergen_info = get_item_allergens(menu[item_id], inventory)
            mod_text = str(mod_map.get(item_id, "")).strip()[:160]
            flagged = flag_allergen_modifications(mod_text, allergen_info["declared"])
            for a in allergen_info["declared"]:
                if a.lower() not in seen_allergens:
                    seen_allergens.add(a.lower())
                    order_allergens.append(a)
            if allergen_info["unknown"]:
                unknown_allergen_items.append(snap["name"])
            if flagged:
                flagged_allergen_mods.append({"item": snap["name"], "allergens": flagged, "modification": mod_text})
            snap["declared_allergens"] = list(allergen_info["declared"])
            snap["allergens_unknown"] = allergen_info["unknown"]
            if mod_text:
                snap["modification"] = mod_text
            normalized_lines.append({
                "line_id": f"L{idx}",
                "item_id": item_id,
                "name": snap["name"],
                "quantity": snap["quantity"],
                "modification": mod_text,
                "allergy_request": bool(allergy_request) and bool(mod_text),
                "declared_allergens": list(allergen_info["declared"]),
                "allergens_unknown": allergen_info["unknown"],
                "allergen_mod_flags": flagged,
            })

    # All checks passed. Only now deduct the combined ingredient quantities.
    for ingredient_name, required_quantity in requirements.items():
        inventory[ingredient_name]["stock"] = round(
            float(inventory[ingredient_name]["stock"]) - required_quantity, 4
        )

    tier, priority = classify_order_tier(total_units, requested_service, settings)
    bill = calculate_bill(subtotal, requested_service, settings)
    order_id = str(settings.get("next_order_id", 1001))
    while order_id in orders:  # never overwrite an existing order, even if the counter is behind
        order_id = str(int(order_id) + 1)
    sequence = int(settings.get("next_sequence", 1))
    settings["next_order_id"] = int(order_id) + 1
    settings["next_sequence"] = sequence + 1

    order_details = {
        "order_id": order_id,
        "customer": customer_name.strip(),
        "items": item_snapshots,
        "line_items": normalized_lines,
        "ingredients_used": requirements,
        "total_units": total_units,
        "tier": tier,
        "priority": priority,
        "sequence": sequence,
        "subtotal": bill["subtotal"],
        "express_fee": bill["express_fee"],
        "gst_percent": bill["gst_percent"],
        "tax_amount": bill["tax_amount"],
        "total": bill["total"],
        "prep_minutes": max(1, prep_minutes),
        "eta_minutes": None,
        "status": "Pending",
        "station": None,
        "channel": cleaned_channel,
        "notes": str(notes).strip()[:200],
        "declared_allergens": order_allergens,
        "unknown_allergen_items": unknown_allergen_items,
        "allergy_request": bool(allergy_request) or any(ln["allergy_request"] for ln in normalized_lines),
        "allergy_note": str(allergy_note).strip()[:200],
        "allergen_mod_flags": flagged_allergen_mods,
        "surge_state_at_order": surge["state"],
        "packaging_checklist": {key: False for key, _ in PACKAGING_CHECKS},
        "created_at": datetime.now().astimezone().isoformat(timespec="seconds"),
    }
    orders[order_id] = order_details
    refresh_pending_etas(orders, data["stations"])
    if surge["state"] == "Busy" and orders[order_id].get("eta_minutes") is not None:
        import math
        orders[order_id]["eta_minutes"] = math.ceil(float(orders[order_id]["eta_minutes"]) * 1.25)
    order_details["eta_minutes"] = orders[order_id].get("eta_minutes")

    return True, f"Order #{order_id} placed successfully.", order_details


def cancel_pending_order(data, order_id):
    """Cancel a pending order and return its reserved ingredients to inventory."""
    order_key = str(order_id)
    if order_key not in data["orders"]:
        return False, "Order not found."

    order_details = data["orders"][order_key]
    if order_details.get("status") != "Pending":
        return False, "Only Pending orders can be cancelled and refunded to inventory."

    for ingredient_name, quantity in order_details.get("ingredients_used", {}).items():
        if ingredient_name in data["inventory"]:
            data["inventory"][ingredient_name]["stock"] = round(
                float(data["inventory"][ingredient_name].get("stock", 0))
                + float(quantity),
                4,
            )

    order_details["status"] = "Cancelled"
    order_details["cancelled_at"] = datetime.now().astimezone().isoformat(timespec="seconds")
    refresh_pending_etas(data["orders"], data["stations"])
    return True, f"Order #{order_key} cancelled; reserved ingredients returned to inventory."


def get_order_timeline(order):
    """Return the lifecycle milestones of an order for the tracking screen.

    Each milestone is (label, ISO timestamp or None). Cancelled orders end at
    the cancellation time instead of continuing to Ready / Completed.
    """
    steps = [
        ("Order placed", order.get("created_at")),
        ("Sent to kitchen", order.get("started_at")),
        ("Ready for pickup", order.get("ready_at")),
        ("Completed", order.get("completed_at")),
    ]
    if order.get("status") == "Cancelled":
        steps = steps[:1] + [("Cancelled", order.get("cancelled_at"))]
    return steps
