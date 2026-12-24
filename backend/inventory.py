"""Inventory calculations and stock updates using dictionaries and functions."""


def check_ingredient_stock(inventory, ingredient_name, required_quantity):
    """Return whether one ingredient has enough stock for a recipe line."""
    if ingredient_name not in inventory:
        return False, "Ingredient is not registered in inventory."

    available_quantity = float(inventory[ingredient_name].get("stock", 0))
    if available_quantity + 1e-9 < required_quantity:
        unit = inventory[ingredient_name].get("unit", "units")
        return False, f"Need {required_quantity:g} {unit}; only {available_quantity:g} {unit} available."

    return True, "Available"


def check_recipe_stock(inventory, recipe, multiplier=1):
    """Check every ingredient in a recipe and return a list of problems."""
    problems = []
    for ingredient_name, quantity_needed in recipe.items():
        required_quantity = float(quantity_needed) * multiplier
        is_available, message = check_ingredient_stock(
            inventory, ingredient_name, required_quantity
        )
        if not is_available:
            problems.append(f"{ingredient_name}: {message}")
    return len(problems) == 0, problems


def get_low_stock_items(inventory):
    """Return ingredients at or below their manager-defined minimum stock."""
    low_stock_items = []
    for ingredient_name, details in inventory.items():
        stock = float(details.get("stock", 0))
        minimum_stock = float(details.get("minimum_stock", 0))
        if stock <= minimum_stock:
            low_stock_items.append(ingredient_name)
    return low_stock_items


def get_out_of_stock_items(inventory):
    """Return ingredients whose available stock is zero or lower."""
    out_of_stock = []
    for ingredient_name, details in inventory.items():
        if float(details.get("stock", 0)) <= 0:
            out_of_stock.append(ingredient_name)
    return out_of_stock


def add_stock(inventory, ingredient_name, quantity):
    """Increase an existing ingredient's stock by a positive quantity."""
    if ingredient_name not in inventory:
        return False, "Ingredient does not exist. Add it as a new ingredient first."
    if quantity <= 0:
        return False, "Replenishment quantity must be greater than zero."

    inventory[ingredient_name]["stock"] = round(
        float(inventory[ingredient_name].get("stock", 0)) + quantity, 4
    )
    return True, f"Added {quantity:g} {inventory[ingredient_name].get('unit', 'units')} of {ingredient_name}."


def add_new_ingredient(inventory, name, stock, unit, minimum_stock, cost_per_unit):
    """Add an ingredient after checking its values."""
    cleaned_name = name.strip()
    if not cleaned_name:
        return False, "Ingredient name cannot be empty."
    if cleaned_name in inventory:
        return False, "That ingredient already exists. Use replenishment instead."
    if stock < 0 or minimum_stock < 0 or cost_per_unit < 0:
        return False, "Stock, minimum stock and unit cost cannot be negative."
    if not unit.strip():
        return False, "Please provide a stock unit, such as kg, litres or pcs."

    inventory[cleaned_name] = {
        "stock": round(float(stock), 4),
        "unit": unit.strip(),
        "minimum_stock": round(float(minimum_stock), 4),
        "cost_per_unit": round(float(cost_per_unit), 2),
    }
    return True, f"Added {cleaned_name} to inventory."


def set_stock_level(inventory, ingredient_name, new_quantity):
    """Set a stock count for a correction after a physical stock check."""
    if ingredient_name not in inventory:
        return False, "Ingredient does not exist."
    if new_quantity < 0:
        return False, "Stock cannot be negative."
    inventory[ingredient_name]["stock"] = round(float(new_quantity), 4)
    return True, f"Stock for {ingredient_name} updated."


def stock_value(inventory):
    """Estimate the value of the current inventory."""
    total_value = 0.0
    for details in inventory.values():
        total_value += float(details.get("stock", 0)) * float(details.get("cost_per_unit", 0))
    return round(total_value, 2)


# ---------------------------------------------------------------------------
# Feature 1: Morning Prep Sheet & Auto Supplier PO
# ---------------------------------------------------------------------------
def build_morning_prep_sheet(menu, inventory, orders, prep_date=None, lookback_days=14):
    """Build daily prep suggestions and ingredient shortfalls from recent completed orders."""
    import math
    from datetime import date, datetime, timedelta

    target_date = date.fromisoformat(str(prep_date)) if prep_date else date.today()
    days_cap = max(1, int(lookback_days))
    window_start = target_date - timedelta(days=days_cap)

    completed_orders = []
    observed_dates = []
    for order in orders.values():
        if order.get("status") != "Completed":
            continue
        raw_ts = order.get("completed_at") or order.get("created_at") or ""
        try:
            order_day = datetime.fromisoformat(str(raw_ts)).date()
        except ValueError:
            continue
        if order_day >= window_start and order_day <= target_date:
            completed_orders.append(order)
            observed_dates.append(order_day)

    if not completed_orders:
        return {
            "prep_date": target_date.isoformat(),
            "observation_days": 0,
            "completed_order_count": 0,
            "has_history": False,
            "items": [],
            "ingredients": [],
            "flags": [],
        }

    earliest = min(observed_dates)
    observation_days = max(1, min(days_cap, (target_date - earliest).days + 1))

    sold_by_id = {}
    for order in completed_orders:
        for item_id, item_snap in order.get("items", {}).items():
            sold_by_id[item_id] = sold_by_id.get(item_id, 0) + int(item_snap.get("quantity", 0))

    items_rows = []
    ingredient_totals = {}
    ingredient_units = {}
    flags = []

    for item_id, menu_item in menu.items():
        sold_qty = sold_by_id.get(item_id, 0)
        avg_daily = round(sold_qty / observation_days, 2)
        suggested_qty = int(math.ceil(avg_daily)) if avg_daily > 0 else 0
        recipe = menu_item.get("recipe", {})
        if not recipe:
            flags.append(f"{menu_item.get('name', item_id)} ({item_id}): missing recipe mapping.")
        req_text_parts = []
        for ing_name, per_unit in recipe.items():
            req_qty = round(suggested_qty * float(per_unit), 4)
            inv_row = inventory.get(ing_name)
            if inv_row is None:
                flags.append(f"{menu_item.get('name', item_id)}: ingredient '{ing_name}' missing from inventory.")
                unit = "unknown"
            else:
                unit = str(inv_row.get("unit", "units")).strip() or "units"

            if ing_name in ingredient_units and ingredient_units[ing_name] != unit:
                flags.append(f"{ing_name}: incompatible units ({ingredient_units[ing_name]} vs {unit}); skipped aggregation.")
                continue
            ingredient_units[ing_name] = unit
            ingredient_totals[ing_name] = round(ingredient_totals.get(ing_name, 0.0) + req_qty, 4)
            if req_qty > 0:
                req_text_parts.append(f"{ing_name}: {req_qty:g} {unit}")

        items_rows.append({
            "item_id": item_id,
            "name": menu_item.get("name", item_id),
            "avg_daily_sales": avg_daily,
            "suggested_prep_qty": suggested_qty,
            "required_ingredients": ", ".join(req_text_parts) if req_text_parts else "—",
        })

    ingredient_rows = []
    for ing_name in sorted(ingredient_totals):
        required = ingredient_totals[ing_name]
        inv_row = inventory.get(ing_name)
        available = float(inv_row.get("stock", 0)) if inv_row is not None else 0.0
        unit = ingredient_units.get(ing_name, "units")
        shortfall = round(max(0.0, required - available), 4)
        supplier = str(inv_row.get("supplier", "")).strip() if inv_row else ""
        ingredient_rows.append({
            "ingredient": ing_name,
            "required_qty": required,
            "available_qty": available,
            "shortfall": shortfall,
            "unit": unit,
            "supplier": supplier or "Unassigned",
            "missing_inventory": inv_row is None,
        })

    return {
        "prep_date": target_date.isoformat(),
        "observation_days": observation_days,
        "completed_order_count": len(completed_orders),
        "has_history": True,
        "items": items_rows,
        "ingredients": ingredient_rows,
        "flags": flags,
    }


def _shortfall_signature(lines):
    pairs = sorted((ln["ingredient"], round(float(ln["quantity"]), 4), ln["unit"]) for ln in lines)
    return "|".join(f"{n}:{q}:{u}" for n, q, u in pairs)


def generate_supplier_po_draft(prep_sheet, purchase_orders, inventory, prep_date=None):
    """Create a DRAFT purchase order from positive ingredient shortfalls without touching stock."""
    from datetime import datetime

    target_date = str(prep_date or prep_sheet.get("prep_date", ""))
    lines = []
    for row in prep_sheet.get("ingredients", []):
        shortfall = round(max(0.0, float(row.get("shortfall", 0))), 4)
        if shortfall <= 0:
            continue
        inv_row = inventory.get(row["ingredient"], {})
        supplier = str(inv_row.get("supplier", "")).strip() or "Unassigned"
        lines.append({
            "ingredient": row["ingredient"],
            "quantity": shortfall,
            "unit": row.get("unit", "units"),
            "supplier": supplier,
            "status": "DRAFT",
        })

    if not lines:
        return False, "Current inventory covers all prep requirements. No purchase order needed.", None

    sig = _shortfall_signature(lines)
    for existing_po in purchase_orders.values():
        if (
            existing_po.get("prep_date") == target_date
            and existing_po.get("status") == "DRAFT"
            and existing_po.get("signature") == sig
        ):
            return True, f"Draft PO {existing_po['po_id']} already exists for {target_date}.", existing_po

    next_num = len(purchase_orders) + 1
    po_id = f"PO-{target_date.replace('-', '')}-{next_num:03d}"
    while po_id in purchase_orders:
        next_num += 1
        po_id = f"PO-{target_date.replace('-', '')}-{next_num:03d}"

    by_supplier = {}
    for line in lines:
        by_supplier.setdefault(line["supplier"], []).append(line)

    po_record = {
        "po_id": po_id,
        "prep_date": target_date,
        "created_at": datetime.now().astimezone().isoformat(timespec="seconds"),
        "status": "DRAFT",
        "signature": sig,
        "lines": lines,
        "by_supplier": by_supplier,
    }
    purchase_orders[po_id] = po_record
    return True, f"Draft purchase order {po_id} created with {len(lines)} line(s).", po_record


def confirm_supplier_po(purchase_orders, po_id):
    """Mark a DRAFT purchase order as CONFIRMED (inventory is not modified automatically)."""
    from datetime import datetime

    po = purchase_orders.get(str(po_id))
    if not po:
        return False, "Purchase order not found."
    if po.get("status") != "DRAFT":
        return False, f"Purchase order {po_id} is already {po.get('status')}."
    po["status"] = "CONFIRMED"
    po["confirmed_at"] = datetime.now().astimezone().isoformat(timespec="seconds")
    return True, f"Purchase order {po_id} confirmed."


def format_po_csv(po):
    """Export a purchase order record to CSV text using the standard library."""
    import csv
    import io

    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow(["PO ID", "Prep Date", "Created At", "Supplier", "Ingredient", "Quantity", "Unit", "Status"])
    for line in po.get("lines", []):
        writer.writerow([
            po.get("po_id", ""),
            po.get("prep_date", ""),
            po.get("created_at", ""),
            line.get("supplier", "Unassigned"),
            line.get("ingredient", ""),
            line.get("quantity", 0),
            line.get("unit", ""),
            po.get("status", "DRAFT"),
        ])
    return buffer.getvalue()


# ---------------------------------------------------------------------------
# Feature 3C: Waste & Remake Log
# ---------------------------------------------------------------------------
WASTE_REASONS = (
    "Preparation error",
    "Incorrect customization",
    "Damaged packaging",
    "Overproduction",
    "Expired ingredient",
    "Customer complaint",
    "Other",
)


def record_waste_or_remake(
    data,
    kind,
    target_id,
    quantity,
    reason,
    order_id="",
    submission_key="",
    deduct_inventory=True,
):
    """Log ingredient waste or a finished-item remake with optional safe stock deduction.

    kind: 'ingredient' or 'remake'
    Avoids double-deducting inventory when deduct_inventory=False or when submission_key repeats.
    """
    from datetime import datetime

    waste_log = data.setdefault("waste_log", {})
    cleaned_key = str(submission_key).strip()
    if cleaned_key:
        for existing in waste_log.values():
            if existing.get("submission_key") == cleaned_key:
                return False, "This waste entry was already recorded.", existing

    cleaned_reason = str(reason).strip()
    if cleaned_reason not in WASTE_REASONS:
        return False, "Select a valid reason for the waste or remake record.", None

    try:
        qty = float(quantity)
    except (TypeError, ValueError):
        return False, "Quantity must be a positive number.", None
    if qty <= 0:
        return False, "Quantity must be greater than zero.", None

    inventory = data["inventory"]
    menu = data["menu"]
    inventory_adjusted = False
    estimated_cost = None

    if kind == "ingredient":
        if target_id not in inventory:
            return False, f"Ingredient '{target_id}' is not in inventory.", None
        inv_row = inventory[target_id]
        unit = str(inv_row.get("unit", "units"))
        if deduct_inventory:
            available = float(inv_row.get("stock", 0))
            if available + 1e-9 < qty:
                return False, f"Only {available:g} {unit} of {target_id} available to write off.", None
            inv_row["stock"] = round(available - qty, 4)
            inventory_adjusted = True
        cost_val = inv_row.get("cost_per_unit")
        if cost_val is not None:
            estimated_cost = round(qty * float(cost_val), 2)
        item_label = target_id
    elif kind == "remake":
        if target_id not in menu:
            return False, f"Menu item '{target_id}' does not exist.", None
        if int(qty) != qty:
            return False, "Remake quantity must be a whole number of dishes.", None
        qty = int(qty)
        dish = menu[target_id]
        recipe = dish.get("recipe", {})
        if not recipe:
            return False, f"{dish.get('name', target_id)} has no recipe configured.", None
        unit = "portions"
        item_label = dish.get("name", target_id)

        cost_sum = 0.0
        has_all_costs = True
        if deduct_inventory:
            ok, problems = check_recipe_stock(inventory, recipe, multiplier=qty)
            if not ok:
                return False, "Cannot deduct remake stock. " + " ".join(problems), None
            for ing_name, per_dish in recipe.items():
                inventory[ing_name]["stock"] = round(
                    float(inventory[ing_name]["stock"]) - (float(per_dish) * qty), 4
                )
            inventory_adjusted = True

        for ing_name, per_dish in recipe.items():
            ing_row = inventory.get(ing_name)
            if not ing_row or ing_row.get("cost_per_unit") is None:
                has_all_costs = False
            else:
                cost_sum += float(per_dish) * qty * float(ing_row["cost_per_unit"])
        estimated_cost = round(cost_sum, 2) if has_all_costs else None
    else:
        return False, "Entry type must be 'ingredient' or 'remake'.", None

    next_num = len(waste_log) + 1
    log_id = f"W{next_num:04d}"
    while log_id in waste_log:
        next_num += 1
        log_id = f"W{next_num:04d}"

    record = {
        "log_id": log_id,
        "timestamp": datetime.now().astimezone().isoformat(timespec="seconds"),
        "kind": kind,
        "order_id": str(order_id).strip(),
        "target_id": target_id,
        "item": item_label,
        "quantity": round(float(qty), 4),
        "unit": unit,
        "reason": cleaned_reason,
        "estimated_cost": estimated_cost,
        "inventory_adjusted": inventory_adjusted,
        "submission_key": cleaned_key,
    }
    waste_log[log_id] = record
    return True, f"Recorded {log_id} ({kind}: {qty:g} {unit} of {item_label}).", record
