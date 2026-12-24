"""Simple management reports calculated from the saved order dictionaries."""

from datetime import date, datetime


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


def get_service_mix(orders):
    """Count non-cancelled orders per service tier (Express / Bulk / Standard)."""
    mix = {"Express": 0, "Bulk": 0, "Standard": 0}
    for order in orders.values():
        if order.get("status") == "Cancelled":
            continue
        tier = order.get("tier", "Standard")
        mix[tier] = mix.get(tier, 0) + 1
    return mix


def get_average_order_value(orders):
    """Average billed value of non-cancelled orders (0 when there are none)."""
    totals = [float(o.get("total", 0)) for o in orders.values() if o.get("status") != "Cancelled"]
    if not totals:
        return 0.0
    return round(sum(totals) / len(totals), 2)


def get_average_turnaround_minutes(orders):
    """Average minutes from order placed to Ready, for orders that reached Ready."""
    durations = []
    for order in orders.values():
        if not order.get("ready_at") or not order.get("created_at"):
            continue
        try:
            started = datetime.fromisoformat(order["created_at"])
            finished = datetime.fromisoformat(order["ready_at"])
        except ValueError:
            continue
        durations.append((finished - started).total_seconds() / 60)
    if not durations:
        return None
    return round(sum(durations) / len(durations), 1)


def get_recent_activity(orders, limit=8):
    """Latest order events (placed, sent to kitchen, ready, completed, cancelled), newest first.

    Built only from timestamps already stored on each order, so nothing is invented.
    """
    events = []
    for order_id, order in orders.items():
        customer = order.get("customer", "Customer")
        station = order.get("station") or "a workstation"
        milestones = [
            ("created_at", f"Order #{order_id} placed by {customer}"),
            ("started_at", f"Order #{order_id} sent to {station}"),
            ("ready_at", f"Order #{order_id} is ready for pickup"),
            ("completed_at", f"Order #{order_id} completed"),
            ("cancelled_at", f"Order #{order_id} cancelled"),
        ]
        for field_name, text in milestones:
            if order.get(field_name):
                events.append({"time": order[field_name], "order_id": order_id, "text": text})
    events.sort(key=lambda event: event["time"], reverse=True)
    return events[:limit]


def get_waste_summary(waste_log):
    """Aggregate waste/remake records without combining incompatible units."""
    by_unit = {}
    by_reason = {}
    item_counts = {}
    remake_count = 0
    total_cost = 0.0
    cost_known_count = 0

    for entry in (waste_log or {}).values():
        unit = str(entry.get("unit", "units")).strip() or "units"
        qty = float(entry.get("quantity", 0))
        by_unit[unit] = round(by_unit.get(unit, 0.0) + qty, 4)

        reason = str(entry.get("reason", "Other"))
        by_reason[reason] = by_reason.get(reason, 0) + 1

        item_name = str(entry.get("item", entry.get("target_id", "Unknown")))
        item_counts[item_name] = item_counts.get(item_name, 0) + 1

        if entry.get("kind") == "remake":
            remake_count += 1
        if entry.get("estimated_cost") is not None:
            total_cost += float(entry["estimated_cost"])
            cost_known_count += 1

    most_wasted = sorted(item_counts.items(), key=lambda pair: (-pair[1], pair[0]))
    return {
        "total_records": len(waste_log or {}),
        "remake_count": remake_count,
        "by_unit": by_unit,
        "by_reason": by_reason,
        "estimated_waste_cost": round(total_cost, 2) if cost_known_count > 0 else None,
        "cost_known_count": cost_known_count,
        "most_wasted_items": most_wasted,
    }


def get_channel_revenue_summary(orders, settings=None, start_date=None, end_date=None):
    """Aggregate completed order revenue and commissions per channel using Decimal math."""
    from decimal import Decimal, ROUND_HALF_UP

    from backend.orders import calculate_channel_commission, get_channel_settings

    channels_cfg = get_channel_settings(settings or {})
    by_channel = {}
    total_gross = Decimal("0.00")
    total_commission = Decimal("0.00")
    total_net = Decimal("0.00")
    direct_revenue = Decimal("0.00")

    for order in (orders or {}).values():
        if order.get("status") != "Completed":
            continue
        order_date = str(order.get("completed_at") or order.get("created_at") or "")[:10]
        if start_date and order_date and order_date < str(start_date):
            continue
        if end_date and order_date and order_date > str(end_date):
            continue

        channel = str(order.get("channel") or "Direct")
        gross = Decimal(str(order.get("total", 0))).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)

        if order.get("commission_finalized") and order.get("commission_amount") is not None:
            commission = Decimal(str(order["commission_amount"])).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
            net = Decimal(str(order.get("net_revenue", gross - commission))).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        else:
            rate = float(channels_cfg.get(channel, {}).get("commission_percent", 0.0))
            comm_f, net_f = calculate_channel_commission(float(gross), rate)
            commission = Decimal(str(comm_f))
            net = Decimal(str(net_f))

        row = by_channel.setdefault(channel, {
            "channel": channel,
            "completed_orders": 0,
            "gross_revenue": Decimal("0.00"),
            "commission": Decimal("0.00"),
            "net_revenue": Decimal("0.00"),
        })
        row["completed_orders"] += 1
        row["gross_revenue"] += gross
        row["commission"] += commission
        row["net_revenue"] += net

        total_gross += gross
        total_commission += commission
        total_net += net
        if channel == "Direct":
            direct_revenue += net

    rows = []
    for channel, row in sorted(by_channel.items()):
        rows.append({
            "Channel": channel,
            "Completed Orders": row["completed_orders"],
            "Gross Revenue": float(row["gross_revenue"]),
            "Commission": float(row["commission"]),
            "Net Revenue": float(row["net_revenue"]),
        })

    return {
        "rows": rows,
        "total_gross": float(total_gross),
        "total_commission": float(total_commission),
        "total_net": float(total_net),
        "direct_revenue": float(direct_revenue),
        "commission_lost": float(total_commission),
    }
