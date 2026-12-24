"""Priority queue and generic workstation scheduling using heapq and tuples."""

import heapq
import math
from datetime import datetime


def get_pending_heap(orders):
    """Build a heap of pending orders: priority, arrival sequence, order ID."""
    pending_heap = []
    for order_id, order_details in orders.items():
        if order_details.get("status") == "Pending":
            heapq.heappush(
                pending_heap,
                (
                    int(order_details.get("priority", 3)),
                    int(order_details.get("sequence", 0)),
                    str(order_id),
                ),
            )
    return pending_heap


def get_station_workloads(orders, stations):
    """Calculate workload from orders currently marked as Preparing."""
    workloads = {}
    for station_name in stations:
        workloads[station_name] = 0.0

    for order_details in orders.values():
        if order_details.get("status") == "Preparing":
            station_name = order_details.get("station")
            if station_name in workloads:
                workloads[station_name] += float(order_details.get("prep_minutes", 0))

    return workloads


def choose_least_loaded_station(workloads):
    """Return the least-loaded station; alphabetic name breaks workload ties."""
    chosen_station = None
    for station_name in workloads:
        if chosen_station is None:
            chosen_station = station_name
        elif workloads[station_name] < workloads[chosen_station]:
            chosen_station = station_name
        elif workloads[station_name] == workloads[chosen_station] and station_name < chosen_station:
            chosen_station = station_name
    return chosen_station


def estimate_pending_etas(orders, stations):
    """Simulate the queue in priority order to estimate each pending order's ETA."""
    if not stations:
        return {}

    projected_workloads = get_station_workloads(orders, stations)
    pending_heap = get_pending_heap(orders)
    estimates = {}

    while pending_heap:
        priority, sequence, order_id = heapq.heappop(pending_heap)
        order_details = orders[order_id]
        station_name = choose_least_loaded_station(projected_workloads)
        preparation_minutes = float(order_details.get("prep_minutes", 0))
        estimated_minutes = projected_workloads[station_name] + preparation_minutes
        estimates[order_id] = {
            "eta_minutes": max(1, math.ceil(estimated_minutes)),
            "projected_station": station_name,
            "priority": priority,
        }
        projected_workloads[station_name] += preparation_minutes

    return estimates


def refresh_pending_etas(orders, stations):
    """Store newly calculated ETA estimates on all pending orders."""
    estimates = estimate_pending_etas(orders, stations)
    for order_id, estimate in estimates.items():
        orders[order_id]["eta_minutes"] = estimate["eta_minutes"]
        orders[order_id]["projected_station"] = estimate["projected_station"]
    return estimates


def dispatch_next_order(orders, stations):
    """Dispatch the highest-priority pending order to the least-loaded station."""
    if not stations:
        return False, "Create at least one workstation before dispatching orders.", None

    pending_heap = get_pending_heap(orders)
    if not pending_heap:
        return False, "There are no pending orders to dispatch.", None

    priority, sequence, order_id = heapq.heappop(pending_heap)
    current_workloads = get_station_workloads(orders, stations)
    station_name = choose_least_loaded_station(current_workloads)
    order_details = orders[order_id]

    estimated_minutes = current_workloads[station_name] + float(
        order_details.get("prep_minutes", 0)
    )
    order_details["status"] = "Preparing"
    order_details["station"] = station_name
    order_details["eta_minutes"] = max(1, math.ceil(estimated_minutes))
    order_details["started_at"] = datetime.now().astimezone().isoformat(timespec="seconds")
    order_details.pop("projected_station", None)

    refresh_pending_etas(orders, stations)
    message = f"Order #{order_id} dispatched to {station_name}. Estimated station completion: {order_details['eta_minutes']} minutes."
    return True, message, order_id


def mark_order_ready(orders, stations, order_id):
    """Mark a preparing order as ready and free its station workload."""
    order_key = str(order_id)
    if order_key not in orders:
        return False, "Order not found."
    if orders[order_key].get("status") != "Preparing":
        return False, "Only an order being prepared can be marked Ready."

    orders[order_key]["status"] = "Ready"
    orders[order_key]["ready_at"] = datetime.now().astimezone().isoformat(timespec="seconds")
    refresh_pending_etas(orders, stations)
    return True, f"Order #{order_key} is now Ready."


def mark_order_completed(orders, order_id):
    """Mark a ready order as handed over to the customer."""
    order_key = str(order_id)
    if order_key not in orders:
        return False, "Order not found."
    if orders[order_key].get("status") != "Ready":
        return False, "Only a Ready order can be completed."

    orders[order_key]["status"] = "Completed"
    orders[order_key]["completed_at"] = datetime.now().astimezone().isoformat(timespec="seconds")
    return True, f"Order #{order_key} marked Completed."


def add_workstation(stations, station_name):
    """Add a generic workstation."""
    cleaned_name = station_name.strip()
    if not cleaned_name:
        return False, "Enter a workstation name."
    if cleaned_name in stations:
        return False, "A workstation with that name already exists."
    stations[cleaned_name] = {"name": cleaned_name}
    return True, f"{cleaned_name} added."


def remove_workstation(stations, orders, station_name):
    """Remove a workstation only when it has no active preparation order."""
    if station_name not in stations:
        return False, "Workstation not found."
    if len(stations) <= 1:
        return False, "At least one workstation must remain."

    for order_details in orders.values():
        if order_details.get("status") == "Preparing" and order_details.get("station") == station_name:
            return False, "This workstation has an active order. Mark that order Ready first."

    del stations[station_name]
    return True, f"{station_name} removed."
