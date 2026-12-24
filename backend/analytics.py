"""Simple management reports calculated from the saved order dictionaries."""

from datetime import date


def get_dashboard_summary(data):
    """Return headline metrics for the manager dashboard."""
    orders = data["orders"]
    inventory = data["inventory"]
    menu = data["menu"]

    counts = {"Pending": 0, "Preparing": 0, "Ready": 0, "Completed": 0, "Cancelled": 0}
    order_value = 0.0
    completed_order_value_today = 0.0
    today = date.today().isoformat()

    for order in orders.values():
        status = order.get("status", "Unknown")
        if status in counts:
            counts[status] += 1
        if status != "Cancelled":
            order_value += float(order.get("total", 0))
        if status == "Completed" and str(order.get("completed_at", "")).startswith(today):
            completed_order_value_today += float(order.get("total", 0))

    return {
        "total_orders": len(orders),
        "pending": counts["Pending"],
        "preparing": counts["Preparing"],
        "ready": counts["Ready"],
        "completed": counts["Completed"],
        "cancelled": counts["Cancelled"],
        "order_value_not_cancelled": round(order_value, 2),
        "completed_order_value_today": round(completed_order_value_today, 2),
        "menu_items": len(menu),
        "inventory_items": len(inventory),
    }


def get_dish_count(dish_entry):
    """Return the unit count from one (dish name, quantity) tuple."""
    return dish_entry[1]


def get_popular_dishes(orders):
    """Count ordered units per dish, excluding cancelled orders."""
    dish_counts = {}
    for order in orders.values():
        if order.get("status") == "Cancelled":
            continue
        for item_id, item in order.get("items", {}).items():
            dish_name = item.get("name", item_id)
            dish_counts[dish_name] = dish_counts.get(dish_name, 0) + int(item.get("quantity", 0))
    # Sort alphabetically first, then by units sold. Python's sort is stable,
    # so dishes with equal counts stay in alphabetical order.
    dish_items = sorted(dish_counts.items())
    dish_items.sort(key=get_dish_count, reverse=True)
    return dict(dish_items)


def get_revenue_by_day(orders):
    """Calculate non-cancelled billed order value grouped by order date."""
    revenue_by_day = {}
    for order in orders.values():
        if order.get("status") == "Cancelled":
            continue
        order_date = str(order.get("created_at", ""))[:10]
        if order_date:
            revenue_by_day[order_date] = revenue_by_day.get(order_date, 0.0) + float(order.get("total", 0))
    return {day: round(amount, 2) for day, amount in sorted(revenue_by_day.items())}


def get_ingredient_consumption(orders):
    """Calculate net ingredient quantities reserved by all non-cancelled orders."""
    ingredient_totals = {}
    for order in orders.values():
        if order.get("status") == "Cancelled":
            continue
        for ingredient_name, quantity in order.get("ingredients_used", {}).items():
            ingredient_totals[ingredient_name] = ingredient_totals.get(ingredient_name, 0.0) + float(quantity)
    return {name: round(quantity, 4) for name, quantity in sorted(ingredient_totals.items())}


def get_station_utilisation(orders, stations):
    """Return current estimated workload minutes per generic workstation."""
    workload = {station_name: 0 for station_name in stations}
    for order in orders.values():
        if order.get("status") == "Preparing":
            station_name = order.get("station")
            if station_name in workload:
                workload[station_name] += int(order.get("prep_minutes", 0))
    return workload
