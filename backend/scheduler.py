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


# ---------------------------------------------------------------------------
# Per-Station Individual Priority Queues (1 active + up to 10 queued/station)
# ---------------------------------------------------------------------------
DEFAULT_MAX_QUEUE_PER_STATION = 10


def get_max_queue_per_station(settings=None):
    cfg = settings or {}
    return max(1, int(cfg.get("max_queue_per_station", DEFAULT_MAX_QUEUE_PER_STATION)))


def _station_priority_key(order):
    """Priority order inside a station queue: Express (1) -> Bulk (2) -> Standard (3), then FIFO."""
    return (
        int(order.get("priority", 3)),
        int(order.get("sequence", 0)),
        str(order.get("order_id", "")),
    )


def get_station_queue_map(orders, stations):
    """Return {station_name: [pending orders sorted by Express -> Bulk -> Standard, FIFO]}."""
    queues = {name: [] for name in stations}
    for order_id, order in orders.items():
        if order.get("status") != "Pending":
            continue
        assigned = order.get("assigned_station") or order.get("projected_station")
        if assigned in queues:
            queues[assigned].append({**order, "order_id": str(order_id)})
    for name in queues:
        queues[name].sort(key=_station_priority_key)
    return queues


def _station_active_orders(orders, station_name):
    return [
        (str(oid), o)
        for oid, o in orders.items()
        if o.get("status") == "Preparing" and o.get("station") == station_name
    ]


def _station_total_minutes(orders, queues, station_name):
    active_mins = sum(float(o.get("prep_minutes", 0)) for _, o in _station_active_orders(orders, station_name))
    queued_mins = sum(float(o.get("prep_minutes", 0)) for o in queues.get(station_name, []))
    return active_mins + queued_mins


def is_kitchen_queue_full(orders, stations, settings=None):
    """True only when every station is busy and already has >= max_queue_per_station waiting."""
    if not stations:
        return True
    cap = get_max_queue_per_station(settings)
    queues = get_station_queue_map(orders, stations)
    for name in stations:
        if not _station_active_orders(orders, name):
            return False
        if len(queues.get(name, [])) < cap:
            return False
    return True


def _pick_station_for_queue(orders, stations, queues, cap):
    """Choose the non-full station with fewest total prep minutes (tie: fewer queued, then name)."""
    candidates = [name for name in stations if len(queues.get(name, [])) < cap]
    if not candidates:
        return None
    return min(
        candidates,
        key=lambda name: (
            _station_total_minutes(orders, queues, name),
            len(queues.get(name, [])),
            name,
        ),
    )


def _start_order_on_station(orders, order_id, station_name):
    order = orders[str(order_id)]
    order["status"] = "Preparing"
    order["station"] = station_name
    order["assigned_station"] = station_name
    order["started_at"] = datetime.now().astimezone().isoformat(timespec="seconds")
    order["eta_minutes"] = max(1, math.ceil(float(order.get("prep_minutes", 0))))
    order.pop("projected_station", None)


def _recompute_station_queue_etas(orders, stations, queues):
    """Calculate each queued order's exact ETA and position within its assigned station."""
    for name in stations:
        running = sum(float(o.get("prep_minutes", 0)) for _, o in _station_active_orders(orders, name))
        for pos, entry in enumerate(queues.get(name, []), start=1):
            oid = str(entry["order_id"])
            running += float(orders[oid].get("prep_minutes", 0))
            orders[oid]["assigned_station"] = name
            orders[oid]["projected_station"] = name
            orders[oid]["queue_position"] = pos
            orders[oid]["eta_minutes"] = max(1, math.ceil(running))


def sync_station_queues(orders, stations, settings=None):
    """Enforce zero-vacant stations, balanced minute-based station queues, and priority ordering.

    1. Keep every pending order mapped to a valid station (< cap, fewest total prep minutes).
    2. Fill every vacant station immediately (pulling its own #1 priority order, or stealing
       the highest-priority waiting order from any other station so no counter stays idle).
    3. Recompute per-station queue positions (Express -> Bulk -> Standard, FIFO) and ETAs.
    """
    if not stations:
        return []
    cap = get_max_queue_per_station(settings)
    dispatched = []

    # Step 1: Collect unassigned pending orders (or orders referencing a removed station)
    queues = {name: [] for name in stations}
    unassigned = []
    for oid, order in orders.items():
        if order.get("status") != "Pending":
            continue
        assigned = order.get("assigned_station")
        if assigned in stations and len(queues[assigned]) < cap:
            queues[assigned].append({**order, "order_id": str(oid)})
        else:
            unassigned.append((str(oid), order))

    # Sort each existing station queue by priority
    for name in queues:
        queues[name].sort(key=_station_priority_key)

    # Step 2: Assign unassigned pending orders in priority order to fewest-minutes station
    unassigned.sort(key=lambda pair: _station_priority_key({**pair[1], "order_id": pair[0]}))
    for oid, order in unassigned:
        target = _pick_station_for_queue(orders, stations, queues, cap)
        if target is None:
            # Overflow fallback if legacy data had > cap
            target = min(stations.keys(), key=lambda n: (_station_total_minutes(orders, queues, n), n))
        order["assigned_station"] = target
        queues[target].append({**order, "order_id": oid})
        queues[target].sort(key=_station_priority_key)

    # Step 3: Fill every vacant station immediately (never leave a counter idle if work exists)
    for name in sorted(stations.keys()):
        if _station_active_orders(orders, name):
            continue
        chosen_oid = None
        if queues[name]:
            # Pop #1 from THIS station's own priority queue (Express -> Bulk -> Standard)
            chosen_oid = str(queues[name].pop(0)["order_id"])
        else:
            # Work-steal highest-priority waiting order from the busiest non-empty station queue
            best = None
            for other in stations:
                if other == name or not queues[other]:
                    continue
                cand = queues[other][0]
                key = (_station_priority_key(cand), -len(queues[other]))
                if best is None or key < best[0]:
                    best = (key, other)
            if best is not None:
                chosen_oid = str(queues[best[1]].pop(0)["order_id"])
        if chosen_oid is not None:
            _start_order_on_station(orders, chosen_oid, name)
            dispatched.append((chosen_oid, name))

    # Step 4: Re-sort and recompute ETAs + queue_position per station
    for name in queues:
        queues[name].sort(key=_station_priority_key)
    _recompute_station_queue_etas(orders, stations, queues)
    return dispatched


# ---------------------------------------------------------------------------
# Item-Level Splitting (1 food item preparing per station, individual queues)
# ---------------------------------------------------------------------------
def ensure_order_item_tasks(order):
    """Expand an order into 1 task per individual food-item unit if not already present."""
    if isinstance(order.get("item_tasks"), list) and order["item_tasks"]:
        return order["item_tasks"]
    order_id = str(order.get("order_id", ""))
    status = order.get("status", "Pending")
    if status == "Cancelled":
        order["item_tasks"] = []
        return []
    default_task_status = "Ready" if status in ("Ready", "Completed") else "Pending"
    tasks = []
    idx = 1
    for item_id, snap in (order.get("items") or {}).items():
        qty = max(0, int(snap.get("quantity", 0)))
        prep = max(1, int(snap.get("prep_time", 5)))
        name = snap.get("name", item_id)
        for _ in range(qty):
            tasks.append({
                "task_id": f"{order_id}-{idx}",
                "order_id": order_id,
                "customer": order.get("customer", ""),
                "item_id": item_id,
                "name": name,
                "prep_minutes": prep,
                "tier": order.get("tier", "Standard"),
                "priority": int(order.get("priority", 3)),
                "sequence": int(order.get("sequence", 0)),
                "item_index": idx,
                "notes": order.get("notes", ""),
                "status": default_task_status,
                "station": order.get("station") if default_task_status == "Ready" else None,
                "assigned_station": order.get("station") if default_task_status == "Ready" else None,
                "queue_position": None,
                "eta_minutes": prep,
                "started_at": order.get("started_at") if default_task_status == "Ready" else None,
                "ready_at": order.get("ready_at") if default_task_status == "Ready" else None,
            })
            idx += 1
    # If order was already Preparing before upgrade, put its first task on its old station
    if status == "Preparing" and tasks:
        tasks[0]["status"] = "Preparing"
        tasks[0]["station"] = order.get("station")
        tasks[0]["assigned_station"] = order.get("station")
        tasks[0]["started_at"] = order.get("started_at")
    order["item_tasks"] = tasks
    return tasks


def _task_priority_key(task):
    return (
        int(task.get("priority", 3)),
        int(task.get("sequence", 0)),
        int(task.get("item_index", 0)),
        str(task.get("task_id", "")),
    )


def get_item_station_state(orders, stations, settings=None):
    """Return active item (max 1) and priority-sorted queued items per station."""
    active_by_station = {name: None for name in stations}
    queues_by_station = {name: [] for name in stations}
    workloads = {name: 0.0 for name in stations}
    cap = get_max_queue_per_station(settings)

    for order in orders.values():
        if order.get("status") in ("Completed", "Cancelled"):
            continue
        tasks = ensure_order_item_tasks(order)
        for task in tasks:
            st = task.get("status")
            if st == "Preparing":
                sname = task.get("station")
                if sname in active_by_station and active_by_station[sname] is None:
                    active_by_station[sname] = task
                    workloads[sname] += float(task.get("prep_minutes", 0))
            elif st == "Pending":
                sname = task.get("assigned_station")
                if sname in queues_by_station:
                    queues_by_station[sname].append(task)
                    workloads[sname] += float(task.get("prep_minutes", 0))

    for name in queues_by_station:
        queues_by_station[name].sort(key=_task_priority_key)

    return {
        "active_by_station": active_by_station,
        "queues_by_station": queues_by_station,
        "workloads": {k: round(v, 1) for k, v in workloads.items()},
        "max_queue_per_station": cap,
    }


def is_kitchen_item_queue_full(orders, stations, settings=None, incoming_units=1):
    """True when adding incoming_units cannot fit within 1 active + cap queued items per station."""
    if not stations:
        return True
    state = get_item_station_state(orders, stations, settings)
    cap = state["max_queue_per_station"]
    free_slots = 0
    for name in stations:
        if state["active_by_station"].get(name) is None:
            free_slots += 1
        free_slots += max(0, cap - len(state["queues_by_station"].get(name, [])))
    return free_slots < max(1, int(incoming_units))


def _sync_order_status_from_tasks(order):
    """Keep parent order status synced with its individual item tasks."""
    if order.get("status") in ("Completed", "Cancelled"):
        return
    tasks = order.get("item_tasks") or []
    if not tasks:
        return
    now_iso = datetime.now().astimezone().isoformat(timespec="seconds")
    statuses = [t.get("status") for t in tasks]
    if all(s == "Ready" for s in statuses):
        if order.get("status") != "Ready":
            order["status"] = "Ready"
            order["ready_at"] = order.get("ready_at") or now_iso
        order["eta_minutes"] = 0
    elif any(s in ("Preparing", "Ready") for s in statuses):
        order["status"] = "Preparing"
        if not order.get("started_at"):
            order["started_at"] = now_iso
        first_active = next((t for t in tasks if t.get("status") == "Preparing"), None)
        if first_active and first_active.get("station"):
            order["station"] = first_active["station"]
        remaining = [float(t.get("eta_minutes") or t.get("prep_minutes") or 1) for t in tasks if t.get("status") != "Ready"]
        order["eta_minutes"] = max(1, math.ceil(max(remaining))) if remaining else 0
    else:
        order["status"] = "Pending"
        remaining = [float(t.get("eta_minutes") or t.get("prep_minutes") or 1) for t in tasks]
        order["eta_minutes"] = max(1, math.ceil(max(remaining))) if remaining else 1


def sync_item_station_queues(orders, stations, settings=None):
    """Split orders into 1-unit item tasks, keep 1 active item/station, balance by fewest minutes.

    - Strictly ONE food item is Preparing per workstation at a time.
    - No station stays idle while any Pending item task exists (own queue first, else work-steal).
    - Express (1) -> Bulk (2) -> Standard (3), FIFO within tier inside every station queue.
    """
    if not stations:
        return []
    cap = get_max_queue_per_station(settings)
    active = {name: None for name in stations}
    queues = {name: [] for name in stations}
    unassigned = []
    dispatched = []

    # 1. Gather current active (max 1 per station) and queued item tasks
    for order in orders.values():
        if order.get("status") in ("Completed", "Cancelled"):
            continue
        tasks = ensure_order_item_tasks(order)
        for task in tasks:
            # Refresh order metadata on task
            task["tier"] = order.get("tier", "Standard")
            task["priority"] = int(order.get("priority", 3))
            task["sequence"] = int(order.get("sequence", 0))
            st = task.get("status")
            if st == "Ready":
                continue
            if st == "Preparing":
                sname = task.get("station")
                if sname in active and active[sname] is None:
                    active[sname] = task
                else:
                    # Demote overflow active task so strictly 1 item cooks per station
                    task["status"] = "Pending"
                    task["station"] = None
                    task["assigned_station"] = None
                    unassigned.append(task)
            else:
                sname = task.get("assigned_station")
                if sname in queues and len(queues[sname]) < cap:
                    queues[sname].append(task)
                else:
                    unassigned.append(task)

    for name in queues:
        queues[name].sort(key=_task_priority_key)

    def station_total_mins(sname):
        a = float(active[sname].get("prep_minutes", 0)) if active[sname] else 0.0
        q = sum(float(t.get("prep_minutes", 0)) for t in queues[sname])
        return a + q

    # 2. First fill any completely vacant stations immediately (in priority order)
    unassigned.sort(key=_task_priority_key)
    now_iso = datetime.now().astimezone().isoformat(timespec="seconds")

    for name in sorted(stations.keys()):
        if active[name] is not None:
            continue
        chosen = None
        if queues[name]:
            chosen = queues[name].pop(0)
        elif unassigned:
            chosen = unassigned.pop(0)
        if chosen is not None:
            chosen["status"] = "Preparing"
            chosen["station"] = name
            chosen["assigned_station"] = name
            chosen["started_at"] = chosen.get("started_at") or now_iso
            chosen["queue_position"] = 0
            chosen["eta_minutes"] = max(1, math.ceil(float(chosen.get("prep_minutes", 1))))
            active[name] = chosen
            dispatched.append((chosen["task_id"], name))

    # 3. Distribute remaining unassigned item tasks to station with fewest total prep minutes
    for task in unassigned:
        candidates = [n for n in stations if len(queues[n]) < cap]
        if not candidates:
            candidates = list(stations.keys())
        target = min(candidates, key=lambda n: (station_total_mins(n), len(queues[n]), n))
        task["assigned_station"] = target
        task["station"] = None
        queues[target].append(task)
        queues[target].sort(key=_task_priority_key)

    # 4. Work-steal if any station is still idle while another station has waiting items
    for name in sorted(stations.keys()):
        if active[name] is not None:
            continue
        best = None
        for other in stations:
            if other == name or not queues[other]:
                continue
            cand = queues[other][0]
            key = (_task_priority_key(cand), -len(queues[other]))
            if best is None or key < best[0]:
                best = (key, other)
        if best is not None:
            stolen = queues[best[1]].pop(0)
            stolen["status"] = "Preparing"
            stolen["station"] = name
            stolen["assigned_station"] = name
            stolen["started_at"] = stolen.get("started_at") or now_iso
            stolen["queue_position"] = 0
            stolen["eta_minutes"] = max(1, math.ceil(float(stolen.get("prep_minutes", 1))))
            active[name] = stolen
            dispatched.append((stolen["task_id"], name))

    # 5. Recompute per-station queue positions & cumulative ETAs
    for name in stations:
        queues[name].sort(key=_task_priority_key)
        running = float(active[name].get("prep_minutes", 0)) if active[name] else 0.0
        if active[name]:
            active[name]["queue_position"] = 0
            active[name]["eta_minutes"] = max(1, math.ceil(running))
        for pos, task in enumerate(queues[name], start=1):
            running += float(task.get("prep_minutes", 0))
            task["assigned_station"] = name
            task["queue_position"] = pos
            task["eta_minutes"] = max(1, math.ceil(running))

    # 6. Sync every active parent order's status & ETA from its item tasks
    for order in orders.values():
        if order.get("status") not in ("Completed", "Cancelled"):
            _sync_order_status_from_tasks(order)

    return dispatched


def mark_item_task_ready(orders, stations, task_id, settings=None):
    """Mark one food-item task Ready, update parent order, and auto-pull the next item on that station."""
    target_order = None
    target_task = None
    for order in orders.values():
        if order.get("status") in ("Completed", "Cancelled"):
            continue
        tasks = ensure_order_item_tasks(order)
        for task in tasks:
            if task.get("task_id") == str(task_id):
                target_order = order
                target_task = task
                break
        if target_task is not None:
            break
    if target_task is None:
        return False, "Food item task not found.", None
    if target_task.get("status") != "Preparing":
        return False, "Only an item currently being prepared can be marked Ready.", None

    target_task["status"] = "Ready"
    target_task["ready_at"] = datetime.now().astimezone().isoformat(timespec="seconds")
    target_task["eta_minutes"] = 0
    _sync_order_status_from_tasks(target_order)
    dispatched = sync_item_station_queues(orders, stations, settings)
    order_done = target_order.get("status") == "Ready"
    msg = f"{target_task['name']} (#{target_order['order_id']}) is Ready!"
    if order_done:
        msg += f" All items done — Order #{target_order['order_id']} moved to Pickup Pass!"
    elif dispatched:
        next_tid, next_st = dispatched[0]
        next_name = next_tid
        for o in orders.values():
            for t in o.get("item_tasks") or []:
                if t.get("task_id") == next_tid:
                    next_name = f"{t['name']} (#{t['order_id']})"
                    break
        msg += f" {next_st} picked up {next_name}!"
    return True, msg, {
        "order_id": str(target_order["order_id"]),
        "order_ready": order_done,
        "auto_assigned": dispatched,
    }


def get_surge_status(orders, stations, settings, additional_minutes=0.0):
    """Evaluate active kitchen workload and surge state using existing heapq scheduling."""
    enabled = bool(settings.get("surge_protection_enabled", True))
    station_limit = max(1.0, float(settings.get("bottleneck_minutes", 20)))
    station_count = max(1, len(stations))
    total_capacity = round(station_limit * station_count, 2)
    busy_ratio = float(settings.get("surge_busy_ratio", 0.6))
    overload_ratio = float(settings.get("surge_overload_ratio", 1.0))

    active_orders = [
        o for o in orders.values()
        if o.get("status") in ("Pending", "Preparing")
    ]
    active_count = len(active_orders)

    projected_workloads = get_station_workloads(orders, stations) if stations else {"Main": 0.0}
    queued_workload = 0.0
    pending_heap = get_pending_heap(orders)
    while pending_heap:
        _, _, order_id = heapq.heappop(pending_heap)
        prep = float(orders[order_id].get("prep_minutes", 0))
        queued_workload += prep
        target_station = choose_least_loaded_station(projected_workloads)
        if target_station is not None:
            projected_workloads[target_station] += prep

    current_total_work = sum(projected_workloads.values())
    extra_work = max(0.0, float(additional_minutes))
    next_station = choose_least_loaded_station(projected_workloads)
    base_eta = (projected_workloads.get(next_station, 0.0) if next_station else 0.0) + extra_work
    projected_total = current_total_work + extra_work
    ratio = projected_total / total_capacity if total_capacity > 0 else 1.0

    if not enabled:
        state = "Normal"
    elif ratio > overload_ratio:
        state = "Overloaded"
    elif ratio >= busy_ratio:
        state = "Busy"
    else:
        state = "Normal"

    eta_minutes = max(1, math.ceil(base_eta)) if base_eta > 0 else 0
    if state == "Busy" and eta_minutes > 0:
        eta_minutes = math.ceil(eta_minutes * 1.25)

    return {
        "enabled": enabled,
        "state": state,
        "active_order_count": active_count,
        "queued_workload_minutes": round(queued_workload, 2),
        "current_total_workload": round(current_total_work, 2),
        "total_capacity_minutes": total_capacity,
        "available_capacity_minutes": round(max(0.0, total_capacity - current_total_work), 2),
        "utilization_percent": round(min(999.0, (current_total_work / total_capacity) * 100.0), 1),
        "estimated_eta_minutes": eta_minutes,
    }
