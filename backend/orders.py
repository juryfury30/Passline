"""Order creation, complete-cart validation, billing and cancellation."""

from datetime import datetime

from backend.scheduler import refresh_pending_etas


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


def place_order(data, customer_name, cart, requested_service="Standard"):
    """Validate the entire cart, deduct ingredients once, and create an order."""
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

    requirements, item_snapshots, total_units, subtotal, prep_minutes, error = (
        _get_cart_requirements(menu, cart)
    )
    if error:
        return False, error, None

    # Validate combined cart requirements first. No stock is deducted in this loop.
    stock_problems = []
    for ingredient_name, required_quantity in requirements.items():
        if ingredient_name not in inventory:
            stock_problems.append(f"{ingredient_name} is missing from inventory.")
            continue
        available_quantity = float(inventory[ingredient_name].get("stock", 0))
        if available_quantity + 1e-9 < required_quantity:
            unit = inventory[ingredient_name].get("unit", "units")
            stock_problems.append(
                f"{ingredient_name}: need {required_quantity:g} {unit}, "
                f"but only {available_quantity:g} {unit} is available."
            )

    if stock_problems:
        return False, "Order not placed. " + " ".join(stock_problems), None

    # All checks passed. Only now deduct the combined ingredient quantities.
    for ingredient_name, required_quantity in requirements.items():
        inventory[ingredient_name]["stock"] = round(
            float(inventory[ingredient_name]["stock"]) - required_quantity, 4
        )

    bulk_threshold = int(settings.get("bulk_order_threshold", 8))
    if requested_service == "Express":
        tier = "Express"
        priority = 1
    elif total_units >= bulk_threshold:
        tier = "Bulk"
        priority = 2
    else:
        tier = "Standard"
        priority = 3

    bill = calculate_bill(subtotal, requested_service, settings)
    order_id = str(settings.get("next_order_id", 1001))
    sequence = int(settings.get("next_sequence", 1))
    settings["next_order_id"] = int(order_id) + 1
    settings["next_sequence"] = sequence + 1

    order_details = {
        "order_id": order_id,
        "customer": customer_name.strip(),
        "items": item_snapshots,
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
        "created_at": datetime.now().astimezone().isoformat(timespec="seconds"),
    }
    orders[order_id] = order_details
    refresh_pending_etas(orders, data["stations"])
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
