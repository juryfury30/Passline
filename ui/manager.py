"""Manager workspace. Every mutation is checked before committing a new snapshot."""

import re

import streamlit as st

from backend.analytics import (
    get_average_order_value,
    get_average_turnaround_minutes,
    get_dashboard_summary,
    get_ingredient_consumption,
    get_popular_dishes,
    get_revenue_by_day,
    get_service_mix,
)
from backend.inventory import (
    add_new_ingredient,
    add_stock,
    get_low_stock_items,
    set_stock_level,
    stock_value,
)
from backend.media import get_dish_image_path, remove_dish_image, save_dish_image
from backend.menu import (
    get_menu_status,
    get_portions_available,
    parse_recipe_text,
    recipe_to_text,
    remove_menu_item,
    save_menu_item,
)
from backend.orders import cancel_pending_order
from backend.scheduler import (
    add_workstation,
    dispatch_next_order,
    estimate_pending_etas,
    get_pending_heap,
    get_station_workloads,
    mark_order_completed,
    mark_order_ready,
    refresh_pending_etas,
    remove_workstation,
)
from backend.storage import reset_demo_data, save_all_data
from ui.theme import esc, render_html


def finish(data, result):
    success, message = result[:2]
    if not success:
        st.error(message)
        return
    if data is not None:
        refresh_pending_etas(data["orders"], data["stations"])
        save_all_data(data)
    st.session_state.manager_flash = message
    st.rerun()


def money(data, amount):
    return f"{data['settings'].get('currency_symbol', '₹')}{amount:,.2f}"


def facts(pairs):
    cells = "".join(f"<div>{esc(k)}<strong>{esc(v)}</strong></div>" for k, v in pairs)
    render_html(f'<div class="ops-facts">{cells}</div>')


def ledger(headings, rows):
    """Collapse records to labelled lines when their container is narrow."""
    if not rows:
        st.caption("No records to display.")
        return
    content = "".join(
        '<div class="ops-record">' + "".join(
            f"<div><small>{esc(label)}</small>{esc(value)}</div>"
            for label, value in zip(headings, row)
        ) + "</div>" for row in rows
    )
    head = "".join(f"<div>{esc(name)}</div>" for name in headings)
    render_html(f'<div class="ops-table" style="--cols:{len(headings)}">'
                f'<div class="ops-record ops-head">{head}</div>{content}</div>')


def bars(values, suffix="", limit=None, prefix=""):
    """Direct labels keep precise values readable without hovering."""
    scale = max([1, limit or 0, *values.values()])
    rows = []
    for name, value in values.items():
        tone = "ops-hot" if limit and value > limit else ""
        number = f"{value:,.2f}" if prefix else f"{value:g}"
        unit = suffix.removesuffix("s") if value == 1 else suffix
        rows.append(f'<div class="ops-ruler {tone}"><span>{esc(name)}</span>'
                    f'<b>{esc(prefix)}{number}{esc(unit)}</b>'
                    f'<div><i style="width:{100*value/scale:.2f}%"></i></div></div>')
    render_html('<div class="ops-bars">' + "".join(rows) + "</div>")


def capacity(data):
    loads = get_station_workloads(data["orders"], data["stations"])
    limit = data["settings"].get("bottleneck_minutes", 20)
    st.subheader("Station load")
    st.caption(f"Assigned prep time · Warning above {limit} minutes")
    labels = {}
    for station, load in loads.items():
        status = "Overloaded" if load > limit else "Busy" if load else "Idle"
        labels[f"{station} · {status}"] = load
    if loads:
        bars(labels, " min", limit)
    else:
        st.warning("Add a workstation to start dispatching.")


def history(data, orders):
    rows = [(f"#{key}", order["customer"], order["status"], order["tier"],
             order.get("created_at", "")[:16].replace("T", " "), money(data, order["total"]))
            for key, order in orders]
    ledger(["Order", "Customer", "Stage", "Service", "Placed", "Total"], rows)


def overview(data):
    summary = get_dashboard_summary(data)
    facts([(key.title(), summary[key]) for key in ("pending", "preparing", "ready", "completed")]
          + [("All orders", summary["total_orders"]),
             ("Billed", money(data, summary["order_value_not_cancelled"]))])
    left, right = st.columns([3, 2])
    with left.container(border=True):
        capacity(data)
        next_up = next(iter(estimate_pending_etas(data["orders"], data["stations"]).items()), None)
        if next_up:
            key, details = next_up
            st.caption(f"Next up · #{key} → {details['projected_station']} · ETA {details['eta_minutes']} min")
        st.button("Open kitchen", icon=":material/restaurant:", on_click=navigate,
                  args=("Orders & Kitchen",), type="primary")
    with right.container(border=True):
        status = get_menu_status(data["menu"], data["inventory"])
        count = sum(row["available"] for row in status.values())
        low = get_low_stock_items(data["inventory"])
        st.subheader("Supply check")
        st.write(f"**{count} of {len(status)}** dishes available")
        st.write(f"**{len(low)}** ingredients at or below minimum")
        if low:
            st.caption(", ".join(low))
        st.button("Review inventory", icon=":material/inventory_2:", on_click=navigate, args=("Inventory",))
    st.subheader("Latest orders")
    if data["orders"]:
        history(data, list(data["orders"].items())[-6:][::-1])
    else:
        st.info("New orders will appear here. Refresh to check for arrivals.")
    st.caption(f"{summary['cancelled']} cancelled · Billed value excludes cancellations.")


def ticket(data, key, rank, forecast):
    order = data["orders"][key]
    status = order["status"]
    items = " · ".join(f"{item['quantity']} × {item['name']}" for item in order["items"].values())
    notes = f"<mark>{esc(order['notes'])}</mark>" if order.get("notes") else ""
    location = order.get("station") or "Expected at " + forecast.get("projected_station", "unassigned station")
    eta = f" · ETA {forecast['eta_minutes']} min" if forecast else ""
    label = f"Queue {rank}" if rank else status
    with st.container(key=f"ticket_{key}", border=True):
        details, action = st.columns([4, 1], vertical_alignment="center")
        with details:
            render_html(
                f'<div class="ops-ticket" data-stage="{esc(status)}" data-tier="{esc(order["tier"])}"><div><b>{esc(label)}</b>'
                f'<span>P{esc(order["priority"])} · {esc(order["tier"])}</span>'
                f'<strong>#{esc(key)}　{esc(order["customer"])}</strong></div>'
                f'<div>{esc(items)}</div>{notes}<small>{esc(location)} · '
                f'{esc(order["prep_minutes"])} min prep{esc(eta)} · {esc(money(data, order["total"]))}'
                f' · Placed {esc(order["created_at"][:16].replace("T", " "))}</small></div>'
            )
        with action:
            if status == "Preparing" and st.button("Mark Ready", key=f"ready_{key}", width="stretch"):
                finish(data, mark_order_ready(data["orders"], data["stations"], key))
            if status == "Ready" and st.button("Complete", key=f"complete_{key}", width="stretch"):
                finish(data, mark_order_completed(data["orders"], key))
            if rank:
                with st.popover("Cancel", key=f"cancel_{key}", width="stretch"):
                    st.write(f"Cancel #{key} and return all ingredients?")
                    if st.button("Confirm cancellation", key=f"refund_{key}"):
                        finish(data, cancel_pending_order(data, key))


def kitchen(data):
    orders, stations = data["orders"], data["stations"]
    queue = [key for _, _, key in sorted(get_pending_heap(orders))]
    forecast = estimate_pending_etas(orders, stations)
    stages = {"Pending": queue}
    for stage in ["Preparing", "Ready"]:
        stages[stage] = [key for key, order in orders.items() if order["status"] == stage]
    left, right = st.columns([3, 1], vertical_alignment="center")
    with left:
        st.caption("Express first, then Bulk, then Standard. Oldest first within each tier.")
        if queue:
            st.write(f"Next dispatch  **#{queue[0]}**  →  {forecast.get(queue[0], {}).get('projected_station', 'No station')}")
    with right:
        if st.button("Dispatch next order", type="primary", width="stretch",
                     disabled=not queue or not stations, key=f"dispatch_{queue[:1]}"):
            finish(data, dispatch_next_order(orders, stations))
    view = st.radio("Stage", ["Active", *stages, "History"], key="ticket_stage", horizontal=True, label_visibility="collapsed",
                    format_func=lambda s: f"{s} ({len(stages[s])})" if s in stages else s)
    if view == "History":
        history(data, reversed(list(orders.items())))
        return
    if not any(ids for stage, ids in stages.items() if view in ("Active", stage)):
        st.info("No tickets at this stage. Refresh to check for new orders.")
    for stage, ids in stages.items():
        if view in ("Active", stage):
            for rank, key in enumerate(ids, 1):
                ticket(data, key, rank if stage == "Pending" else None, forecast.get(key, {}))
    capacity(data)


def workstations(data):
    stations, orders = data["stations"], data["orders"]
    capacity(data)
    active = [(f"#{key}", row["station"], row["customer"], f"{row['prep_minutes']} min")
              for key, row in orders.items() if row["status"] == "Preparing"]
    if active:
        ledger(["Active order", "Station", "Customer", "Prep"], active)
    st.caption("Every station can prepare any dish. The shortest workload wins, then alphabetical order.")
    left, right = st.columns(2)
    with left.form("station_add", clear_on_submit=True):
        name = st.text_input("New workstation name", placeholder="Station 3", max_chars=60)
        if st.form_submit_button("Add workstation", type="primary"):
            finish(data, add_workstation(stations, name))
    idle = [s for s, mins in get_station_workloads(orders, stations).items() if not mins]
    if idle and len(stations) > 1:
        with right.container(border=True):
            target = st.selectbox("Idle workstation to remove", idle)
            confirmed = st.checkbox("Confirm removal", key=f"remove_ws_{target}")
            if st.button("Remove workstation", disabled=not confirmed):
                finish(data, remove_workstation(stations, orders, target))
    else:
        right.info("Keep at least one station. Only idle stations can be removed.")


def edit_stock(data):
    stock = data["inventory"]
    if stock:
        name = st.selectbox("Ingredient", sorted(stock))
        item = stock[name]
        unit = item["unit"]
        st.caption(f"On hand · {item['stock']:g} {unit}")
        with st.form(f"receive_{name}", clear_on_submit=True):
            extra = st.number_input(f"Quantity to add ({unit})", 0.0001, value=1.0, step=0.5, format="%.4f")
            if st.form_submit_button("Add stock", type="primary"):
                finish(data, add_stock(stock, name, extra))
        with st.expander("Correct physical count"):
            with st.form(f"correct_{name}_{item['stock']}"):
                actual = st.number_input(f"Physical count ({unit})", 0.0, value=float(item["stock"]), format="%.4f")
                confirm = st.checkbox("Replace the current quantity")
                if st.form_submit_button("Save physical count"):
                    if confirm:
                        finish(data, set_stock_level(stock, name, actual))
                    else:
                        st.error("Confirm the replacement first.")
    with st.expander("New ingredient", expanded=not stock):
        with st.form("ingredient"):
            new = st.text_input("Ingredient name", max_chars=60)
            unit = st.text_input("Unit", "kg", max_chars=20)
            start = st.number_input("Opening quantity", 0.0, format="%.4f")
            low = st.number_input("Minimum quantity", 0.0, format="%.4f")
            cost = st.number_input("Cost per unit", 0.0)
            if st.form_submit_button("Add ingredient"):
                if ";" in new or "=" in new:
                    st.error("Ingredient names cannot include recipe separators.")
                else:
                    finish(data, add_new_ingredient(stock, new, start, unit, low, cost))


def inventory(data):
    stock = data["inventory"]
    low = get_low_stock_items(stock)
    empty = sum(row["stock"] <= 0 for row in stock.values())
    facts([("Ingredients", len(stock)), ("Low stock", len(low)-empty),
           ("Out of stock", empty), ("Stock value", money(data, stock_value(stock)))])
    book, editor = st.columns([2, 1])
    with book:
        query = st.text_input("Find an ingredient", placeholder="Search stock").casefold().strip()
        view = st.radio("Show ingredients", ["All", "Needs attention", "Healthy"],
                        horizontal=True, key="inventory_filter", label_visibility="collapsed")
        rows = []
        for name in sorted(stock, key=lambda n: (n not in low, n.casefold())):
            if query not in name.casefold() or (view != "All" and (view == "Needs attention") != (name in low)):
                continue
            item = stock[name]
            amount, unit = item["stock"], item["unit"]
            status = "Out of stock" if not amount else "Low stock" if name in low else "Healthy"
            dishes = []
            for dish in data["menu"].values():
                need = dish["recipe"].get(name)
                if need:
                    dishes.append(dish["name"] + (" (short)" if need > amount + 1e-9 else ""))
            rows.append((name, status, f"{amount:g} {unit}", f"{item['minimum_stock']:g} {unit}",
                         money(data, item["cost_per_unit"]), ", ".join(dishes) or "—"))
        with st.container(height=530):
            ledger(["Ingredient", "Status", "On hand", "Minimum", "Unit cost", "Recipes"], rows)
    with editor:
        edit_stock(data)


def photo(key):
    path = get_dish_image_path(key)
    if path:
        st.image(str(path), width=220)
    upload = st.file_uploader("Upload photo", type=["jpg", "jpeg", "png", "webp"], key=f"upload_{key}")
    if upload and st.button("Save photo"):
        finish(None, save_dish_image(key, upload.getvalue(), upload.name))
    if path:
        with st.popover("Remove photo"):
            if st.button("Confirm photo removal"):
                removed = remove_dish_image(key)
                finish(None, (removed, "Photo removed." if removed else "No photo found."))


def menu_editor(data):
    menu = data["menu"]
    editor, list_area = st.columns([1, 1])
    with editor:
        key = st.selectbox("Dish editor", ["New dish", *menu], key="manager_menu_select")
        item = menu.get(key, {})
        with st.form(f"editor_{key}"):
            a, b = st.columns([1, 2])
            code = a.text_input("Dish ID", key if item else "", disabled=bool(item), key=f"menu_id_{key}")
            name = b.text_input("Dish name", item.get("name", ""), key=f"menu_name_{key}")
            category = st.text_input("Category", item.get("category", "Other"))
            a, b = st.columns(2)
            price = a.number_input("Selling price", 0.01, value=float(item.get("price", 100)))
            minutes = b.number_input("Prep minutes", 1, 240, int(item.get("prep_time", 5)))
            desc = st.text_area("Description", item.get("description", ""), max_chars=240, key=f"menu_description_{key}")
            text = st.text_area("Recipe per portion", recipe_to_text(item.get("recipe", {})),
                                placeholder="Bread=2; Butter=0.02", key=f"menu_recipe_{key}")
            st.caption("Use inventory units. Separate ingredients with semicolons.")
            if st.form_submit_button("Save dish", type="primary"):
                code = code.strip().upper()
                recipe, message = parse_recipe_text(text, data["inventory"])
                if not re.fullmatch(r"[\w-]+", code):
                    st.error("Use letters, numbers, underscores or hyphens for the ID.")
                elif not item and code in menu:
                    st.error("That ID already exists. Select the dish to edit it.")
                elif recipe is None:
                    st.error(message)
                else:
                    finish(data, save_menu_item(menu, code, name, category, price, minutes, recipe, desc))
        if item:
            photo(key)
            with st.popover("Remove dish"):
                st.write(f"Remove {item['name']} from the menu? Its photo will stay on disk.")
                if st.button("Confirm dish removal", key=f"delete_{key}"):
                    finish(data, remove_menu_item(menu, key))
        else:
            st.caption("After saving, select your new dish above to upload a photo.")
    with list_area:
        query = st.text_input("Search menu", placeholder="Dish, ID or category").casefold().strip()
        rows = []
        for code, dish in menu.items():
            if query in f"{code} {dish['name']} {dish['category']}".casefold():
                portions = get_portions_available(dish, data["inventory"])
                rows.append((f"{code} · {dish['name']}", dish["category"], money(data, dish["price"]),
                             f"{dish['prep_time']} min", portions or "Unavailable"))
        ledger(["Dish", "Category", "Price", "Prep", "Portions"], rows)
        with st.expander("Ingredient reference"):
            ledger(["Name", "Unit"], [(k, v["unit"]) for k, v in data["inventory"].items()])


def analytics(data):
    orders = data["orders"]
    summary = get_dashboard_summary(data)
    turnaround = get_average_turnaround_minutes(orders)
    facts([("Billed", money(data, summary["order_value_not_cancelled"])),
           ("Mean order", money(data, get_average_order_value(orders))),
           ("Collected today", money(data, summary["completed_order_value_today"])),
           ("Mean time to Ready", "—" if turnaround is None else f"{turnaround:g} min")])
    st.caption("All dates unless specified · Excludes cancelled orders")
    if not sum(get_service_mix(orders).values()):
        st.info("Daily sales, service mix and ingredient usage appear after the first order.")
    else:
        left, right = st.columns(2)
        with left.container(border=True):
            st.subheader("Popular dishes")
            bars(get_popular_dishes(orders), " units")
        with right.container(border=True):
            st.subheader("Service mix")
            bars(get_service_mix(orders), " orders")
        st.subheader("Billed by order date")
        bars(get_revenue_by_day(orders), prefix=data["settings"].get("currency_symbol", "₹"))
        st.subheader("Ingredient usage")
        ledger(["Ingredient", "Reserved", "Unit"], [
            (name, amount, data["inventory"].get(name, {}).get("unit", "—"))
            for name, amount in get_ingredient_consumption(orders).items()])
    capacity(data)


def settings(data):
    config = data["settings"]
    with st.form("rules"):
        left, right = st.columns(2)
        left.subheader("Pricing")
        tax = left.number_input("Tax / GST (%)", 0.0, 100.0, float(config.get("gst_percent", 5)))
        fee = left.number_input("Express surcharge (%)", 0.0, 100.0, float(config.get("express_surcharge_percent", 10)))
        right.subheader("Scheduling")
        bulk = right.number_input("Bulk threshold (units)", 2, 100, int(config.get("bulk_order_threshold", 8)))
        limit = right.number_input("Workload warning (minutes)", 1, 240, int(config.get("bottleneck_minutes", 20)))
        if st.form_submit_button("Save settings", type="primary"):
            config.update(gst_percent=tax, express_surcharge_percent=fee,
                          bulk_order_threshold=bulk, bottleneck_minutes=limit)
            finish(data, (True, "Settings saved."))
    st.caption("Only new orders use updated pricing and priority rules. Express takes priority over Bulk.")


def reset(data):
    st.warning("Restoring sample data replaces menu, inventory, stations and settings and deletes all order history. Photos stay on disk.")
    confirm = st.checkbox("I understand this cannot be undone.")
    if st.button("Reset all demo data", disabled=not confirm):
        reset_demo_data()
        for key in ["last_order_id", "order_receipts", "track_order_id", "customer_cart",
                    "placed", "reviewed_quote", "checkout_customer_name", "checkout_notes",
                    "checkout_service_type", "dish_search", "customer_category_filter", "available_only"]:
            st.session_state.pop(key, None)
        finish(None, (True, "Sample data restored."))


def navigate(page):
    st.session_state.manager_navigation = page


def render_manager_page(data):
    pages = {"Overview": overview, "Orders & Kitchen": kitchen, "Workstations": workstations,
             "Inventory": inventory, "Menu & Recipes": menu_editor, "Analytics": analytics,
             "Settings": settings, "Demo Data": reset}
    with st.container(key="operations"):
        rail, main = st.columns([1, 5], gap="medium")
        with rail:
            render_html('<div class="ops-label">Operations</div>')
            page = st.radio("Manager section", list(pages), key="manager_navigation",
                            width="stretch", label_visibility="collapsed")
        with main:
            with st.container(horizontal=True, vertical_alignment="center"):
                st.title(page)
                st.button("Refresh", icon=":material/refresh:", key="ops_refresh")
            flash = st.session_state.pop("manager_flash", None)
            if flash:
                st.success(flash)
            pages[page](data)
