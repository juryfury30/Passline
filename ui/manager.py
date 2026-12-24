"""Manager dashboard screens for menu, inventory, orders and analytics."""

import heapq

import streamlit as st

from backend.analytics import (
    get_dashboard_summary,
    get_ingredient_consumption,
    get_popular_dishes,
    get_revenue_by_day,
    get_station_utilisation,
)
from backend.inventory import (
    add_new_ingredient,
    add_stock,
    get_low_stock_items,
    set_stock_level,
    stock_value,
)
from backend.menu import get_menu_status, parse_recipe_text, recipe_to_text, remove_menu_item, save_menu_item
from backend.orders import cancel_pending_order
from backend.scheduler import (
    add_workstation,
    dispatch_next_order,
    get_pending_heap,
    get_station_workloads,
    mark_order_completed,
    mark_order_ready,
    remove_workstation,
    refresh_pending_etas,
)
from backend.storage import reset_demo_data, save_all_data


def _currency(data):
    return data["settings"].get("currency_symbol", "₹")


def _format_dish_option(data, item_id):
    return f"{item_id} — {data['menu'][item_id].get('name', item_id)}"


def _save(data):
    save_all_data(data)


def _render_overview(data):
    st.subheader("Kitchen Overview")
    summary = get_dashboard_summary(data)
    currency = _currency(data)
    columns = st.columns(4)
    columns[0].metric("Total orders", summary["total_orders"])
    columns[1].metric("Pending", summary["pending"])
    columns[2].metric("Preparing", summary["preparing"])
    columns[3].metric("Ready", summary["ready"])

    columns = st.columns(4)
    columns[0].metric("Completed", summary["completed"])
    columns[1].metric("Order value (not cancelled)", f"{currency}{summary['order_value_not_cancelled']:.2f}")
    columns[2].metric("Menu dishes", summary["menu_items"])
    columns[3].metric("Inventory value", f"{currency}{stock_value(data['inventory']):.2f}")

    low_stock = get_low_stock_items(data["inventory"])
    if low_stock:
        st.warning("Low-stock alert: " + ", ".join(low_stock))
    else:
        st.success("No ingredients are at or below their minimum-stock threshold.")

    status = get_menu_status(data["menu"], data["inventory"])
    unavailable = [
        data["menu"][item_id].get("name", item_id)
        for item_id, details in status.items()
        if not details["available"]
    ]
    st.write(f"**Orderable dishes:** {len(data['menu']) - len(unavailable)} / {len(data['menu'])}")
    if unavailable:
        st.caption("Currently unavailable: " + ", ".join(unavailable))

    st.caption("Order value includes all non-cancelled orders; completed order value for today is reported separately in Analytics.")


def _render_menu_management(data):
    st.subheader("Menu and Recipe Management")
    status = get_menu_status(data["menu"], data["inventory"])
    menu_rows = []
    for item_id, item in data["menu"].items():
        menu_rows.append({
            "Dish ID": item_id,
            "Dish": item.get("name", item_id),
            "Category": item.get("category", "Other"),
            "Price": item.get("price", 0),
            "Prep (min)": item.get("prep_time", 0),
            "Status": "Available" if status[item_id]["available"] else "Unavailable",
            "Availability reason": status[item_id]["message"],
        })
    st.dataframe(menu_rows, use_container_width=True, hide_index=True)

    st.markdown("#### Add or edit a dish")
    options = ["New dish"] + list(data["menu"].keys())
    selected_id = st.selectbox("Choose a dish to edit, or New dish", options, key="manager_menu_select")
    current = data["menu"].get(selected_id, {})
    default_id = "" if selected_id == "New dish" else selected_id

    with st.form(f"save_menu_item_form_{selected_id}"):
        item_id = st.text_input("Dish ID", value=default_id, disabled=(selected_id != "New dish"), key=f"menu_id_{selected_id}", help="Example: M106")
        name = st.text_input("Dish name", value=current.get("name", ""), key=f"menu_name_{selected_id}")
        category = st.text_input("Category", value=current.get("category", "Other"), key=f"menu_category_{selected_id}")
        price = st.number_input("Selling price", min_value=0.01, value=float(current.get("price", 100.0)), step=5.0, key=f"menu_price_{selected_id}")
        prep_time = st.number_input("Preparation time (minutes)", min_value=1, max_value=240, value=int(current.get("prep_time", 5)), step=1, key=f"menu_prep_{selected_id}")
        recipe_text = st.text_area(
            "Recipe — Ingredient=quantity; separate ingredients with semicolons",
            value=recipe_to_text(current.get("recipe", {})),
            help="Use the same unit as inventory. Example: Paneer=0.15; Tortilla=1",
            key=f"menu_recipe_{selected_id}",
        )
        submitted = st.form_submit_button("Save dish", type="primary")

    if submitted:
        recipe, message = parse_recipe_text(recipe_text, data["inventory"])
        if recipe is None:
            st.error(message)
        else:
            success, message = save_menu_item(data["menu"], item_id, name, category, price, prep_time, recipe)
            if success:
                _save(data)
                st.success(message)
            else:
                st.error(message)

    if data["menu"]:
        st.markdown("#### Remove a dish")

        def format_remove_option(item_id):
            return _format_dish_option(data, item_id)

        remove_id = st.selectbox(
            "Choose dish to remove",
            list(data["menu"].keys()),
            format_func=format_remove_option,
            key="remove_menu_select",
        )
        if st.button("Remove selected dish", key="remove_menu_button"):
            success, message = remove_menu_item(data["menu"], remove_id)
            if success:
                _save(data)
                st.success(message)
            else:
                st.error(message)


def _render_inventory(data):
    st.subheader("Inventory Management")
    inventory_rows = []
    for ingredient_name, details in data["inventory"].items():
        stock = float(details.get("stock", 0))
        minimum = float(details.get("minimum_stock", 0))
        if stock <= 0:
            status = "Out of stock"
        elif stock <= minimum:
            status = "Low stock"
        else:
            status = "Healthy"
        inventory_rows.append({
            "Ingredient": ingredient_name,
            "Available stock": stock,
            "Unit": details.get("unit", "units"),
            "Minimum stock": minimum,
            "Cost per unit": details.get("cost_per_unit", 0),
            "Status": status,
        })
    st.dataframe(inventory_rows, use_container_width=True, hide_index=True)

    left, right = st.columns(2)
    with left:
        st.markdown("#### Replenish stock")
        ingredient_names = list(data["inventory"].keys())
        if ingredient_names:
            with st.form("replenish_stock_form"):
                chosen_ingredient = st.selectbox("Ingredient", ingredient_names)
                unit = data["inventory"][chosen_ingredient].get("unit", "units")
                st.caption(f"Unit: {unit}")
                amount = st.number_input("Quantity to add", min_value=0.01, value=1.0, step=0.5)
                replenish = st.form_submit_button("Add stock")
            if replenish:
                success, message = add_stock(data["inventory"], chosen_ingredient, amount)
                if success:
                    _save(data)
                    st.success(message)
                else:
                    st.error(message)

        st.markdown("#### Correct stock count")
        if ingredient_names:
            with st.form("correct_stock_form"):
                correction_ingredient = st.selectbox("Ingredient to correct", ingredient_names)
                current_stock = float(data["inventory"][correction_ingredient].get("stock", 0))
                corrected_stock = st.number_input("Physical stock count", min_value=0.0, value=current_stock, step=0.5, key=f"physical_stock_count_{correction_ingredient}")
                correct = st.form_submit_button("Save physical count")
            if correct:
                success, message = set_stock_level(data["inventory"], correction_ingredient, corrected_stock)
                if success:
                    _save(data)
                    st.success(message)
                else:
                    st.error(message)

    with right:
        st.markdown("#### Add a new ingredient")
        with st.form("new_ingredient_form"):
            new_name = st.text_input("Ingredient name")
            new_stock = st.number_input("Opening stock", min_value=0.0, value=1.0, step=0.5)
            new_unit = st.text_input("Unit", value="kg", help="Use a consistent unit in recipes, e.g. kg, litres, pcs")
            new_minimum = st.number_input("Minimum stock alert level", min_value=0.0, value=0.25, step=0.25)
            new_cost = st.number_input("Cost per unit", min_value=0.0, value=100.0, step=5.0)
            add_ingredient = st.form_submit_button("Add ingredient")
        if add_ingredient:
            success, message = add_new_ingredient(
                data["inventory"], new_name, new_stock, new_unit, new_minimum, new_cost
            )
            if success:
                _save(data)
                st.success(message)
            else:
                st.error(message)


def _render_orders(data):
    st.subheader("Order Queue and Kitchen Control")
    refresh_pending_etas(data["orders"], data["stations"])
    pending_heap = get_pending_heap(data["orders"])
    queue_rows = []
    while pending_heap:
        priority, sequence, order_id = heapq.heappop(pending_heap)
        order = data["orders"][order_id]
        item_summary = ", ".join(
            f"{item['name']} × {item['quantity']}" for item in order.get("items", {}).values()
        )
        queue_rows.append({
            "Queue": len(queue_rows) + 1,
            "Order": f"#{order_id}",
            "Customer": order.get("customer", "—"),
            "Tier": order.get("tier", "Standard"),
            "Priority": priority,
            "Items": item_summary,
            "ETA (min)": order.get("eta_minutes", "—"),
            "Total": order.get("total", 0),
        })

    st.markdown("#### Pending orders — highest priority first")
    if queue_rows:
        st.dataframe(queue_rows, use_container_width=True, hide_index=True)
        if st.button("Dispatch next order", type="primary", use_container_width=True):
            success, message, order_id = dispatch_next_order(data["orders"], data["stations"])
            if success:
                _save(data)
                st.success(message)
            else:
                st.error(message)
    else:
        st.info("No pending orders. New customer orders will appear here.")

    st.markdown("#### Orders being prepared")
    preparing_orders = [
        (order_id, order) for order_id, order in data["orders"].items()
        if order.get("status") == "Preparing"
    ]
    if preparing_orders:
        for order_id, order in preparing_orders:
            with st.container(border=True):
                st.write(f"**Order #{order_id} — {order.get('customer', 'Customer')}**")
                st.write(f"Station: {order.get('station')} · Estimated completion: {order.get('eta_minutes')} min · {order.get('tier')}")
                if st.button("Mark Ready", key=f"ready_{order_id}"):
                    success, message = mark_order_ready(data["orders"], data["stations"], order_id)
                    if success:
                        _save(data)
                        st.success(message)
                    else:
                        st.error(message)
    else:
        st.caption("No orders are currently being prepared.")

    st.markdown("#### Ready for collection")
    ready_orders = [
        (order_id, order) for order_id, order in data["orders"].items()
        if order.get("status") == "Ready"
    ]
    if ready_orders:
        for order_id, order in ready_orders:
            left, right = st.columns([4, 1])
            left.write(f"Order #{order_id} · {order.get('customer')} · { _currency(data) }{float(order.get('total', 0)):.2f}")
            if right.button("Complete", key=f"complete_{order_id}"):
                success, message = mark_order_completed(data["orders"], order_id)
                if success:
                    _save(data)
                    st.success(message)
                else:
                    st.error(message)
    else:
        st.caption("No orders are waiting for collection.")

    st.markdown("#### Cancel a pending order")
    cancellable_ids = [
        order_id for order_id, order in data["orders"].items()
        if order.get("status") == "Pending"
    ]
    if cancellable_ids:
        cancel_id = st.selectbox("Pending order", cancellable_ids, key="cancel_order_select")
        if st.button("Cancel order and return ingredients", key="cancel_order_button"):
            success, message = cancel_pending_order(data, cancel_id)
            if success:
                _save(data)
                st.success(message)
            else:
                st.error(message)
    else:
        st.caption("There are no pending orders to cancel.")


def _render_workstations(data):
    st.subheader("Generic Workstation Setup")
    workloads = get_station_workloads(data["orders"], data["stations"])
    station_rows = []
    for station_name in data["stations"]:
        active_order_count = 0
        for order in data["orders"].values():
            if order.get("status") == "Preparing" and order.get("station") == station_name:
                active_order_count += 1
        station_rows.append({
            "Workstation": station_name,
            "Current estimated workload (min)": round(workloads.get(station_name, 0), 1),
            "Active orders": active_order_count,
        })
    st.dataframe(station_rows, use_container_width=True, hide_index=True)
    st.caption("Every generic workstation can prepare any menu item. The scheduler assigns the next order to the least-loaded station.")

    with st.form("add_station_form"):
        station_name = st.text_input("New workstation name", placeholder="Station 3")
        add_station = st.form_submit_button("Add workstation")
    if add_station:
        success, message = add_workstation(data["stations"], station_name)
        if success:
            _save(data)
            st.success(message)
        else:
            st.error(message)

    if len(data["stations"]) > 1:
        station_to_remove = st.selectbox("Workstation to remove", list(data["stations"].keys()), key="remove_station_select")
        if st.button("Remove workstation", key="remove_station_button"):
            success, message = remove_workstation(data["stations"], data["orders"], station_to_remove)
            if success:
                _save(data)
                st.success(message)
            else:
                st.error(message)


def _render_settings(data):
    st.subheader("Pricing and Queue Settings")
    settings = data["settings"]
    st.caption("These percentages are configurable project settings for demonstration. Confirm applicable tax rules separately before using a real business system.")
    with st.form("settings_form"):
        gst_percent = st.number_input("Tax / GST percentage", min_value=0.0, max_value=100.0, value=float(settings.get("gst_percent", 5.0)), step=0.5)
        express_surcharge = st.number_input("Express surcharge percentage", min_value=0.0, max_value=100.0, value=float(settings.get("express_surcharge_percent", 10.0)), step=1.0)
        bulk_threshold = st.number_input("Bulk order threshold (total food units)", min_value=2, max_value=100, value=int(settings.get("bulk_order_threshold", 8)), step=1)
        bottleneck_minutes = st.number_input("Bottleneck warning threshold (minutes)", min_value=1, max_value=240, value=int(settings.get("bottleneck_minutes", 20)), step=1)
        save_settings = st.form_submit_button("Save settings")
    if save_settings:
        settings["gst_percent"] = float(gst_percent)
        settings["express_surcharge_percent"] = float(express_surcharge)
        settings["bulk_order_threshold"] = int(bulk_threshold)
        settings["bottleneck_minutes"] = int(bottleneck_minutes)
        _save(data)
        st.success("Settings saved.")

    st.markdown("#### Current priority rules")
    st.write("1. Express — priority 1")
    st.write(f"2. Bulk — priority 2 (at least {settings.get('bulk_order_threshold', 8)} food units)")
    st.write("3. Standard — priority 3")
    st.caption("Orders in the same tier are handled in arrival order (FIFO).")


def _render_analytics(data):
    st.subheader("Management Analytics")
    summary = get_dashboard_summary(data)
    currency = _currency(data)
    a, b, c = st.columns(3)
    a.metric("Non-cancelled order value", f"{currency}{summary['order_value_not_cancelled']:.2f}")
    b.metric("Completed orders (total)", summary["completed"])
    c.metric("Completed order value today", f"{currency}{summary['completed_order_value_today']:.2f}")

    popular = get_popular_dishes(data["orders"])
    st.markdown("#### Best-selling dishes — units ordered")
    if popular:
        st.bar_chart({"Units ordered": popular})
    else:
        st.info("Place sample orders to populate the sales chart.")

    revenue_by_day = get_revenue_by_day(data["orders"])
    st.markdown("#### Order value by order date")
    if revenue_by_day:
        st.line_chart({"Order value": revenue_by_day})
    else:
        st.info("Order-value history will appear after orders are placed.")

    consumption = get_ingredient_consumption(data["orders"])
    st.markdown("#### Ingredient consumption from non-cancelled orders")
    if consumption:
        consumption_rows = []
        for ingredient_name, quantity in consumption.items():
            unit = data["inventory"].get(ingredient_name, {}).get("unit", "units")
            consumption_rows.append({"Ingredient": ingredient_name, "Quantity reserved": quantity, "Unit": unit})
        st.dataframe(consumption_rows, use_container_width=True, hide_index=True)
    else:
        st.info("Ingredient consumption will appear after orders are placed.")

    workload = get_station_utilisation(data["orders"], data["stations"])
    st.markdown("#### Current workstation workload")
    if workload:
        st.bar_chart({"Workload minutes": workload})
    else:
        st.caption("No workstations have been configured yet.")

    bottleneck_limit = int(data["settings"].get("bottleneck_minutes", 20))
    overloaded = []
    for station_name, minutes in workload.items():
        if minutes > bottleneck_limit:
            overloaded.append(station_name)
    if overloaded:
        st.warning(
            f"Bottleneck warning: {', '.join(overloaded)} exceed the configured "
            f"{bottleneck_limit}-minute workload threshold."
        )


def _render_data_tools(data):
    st.subheader("Demo Data and Reset")
    st.write("The application stores menu, stock, workstation, settings and order data in JSON files inside the project's `data/` folder.")
    st.warning("Resetting restores the original sample menu and stock and permanently removes all demo order history.")
    confirmation = st.checkbox("I understand that resetting deletes the current demo changes and order history.")
    if st.button("Reset all demo data", disabled=not confirmation, type="primary"):
        new_data = reset_demo_data()
        st.session_state["customer_cart"] = {}
        st.session_state.pop("last_order_id", None)
        st.success("Sample data restored. Refresh the page to see the reset values.")
        st.rerun()


def render_manager_page(data):
    """Render the selected manager dashboard section."""
    st.title("Manager Dashboard")
    st.caption("Operations control centre for menu, stock, orders, workstations and analytics.")

    page = st.radio(
        "Manager section",
        ["Overview", "Menu & Recipes", "Inventory", "Orders & Kitchen", "Workstations", "Settings", "Analytics", "Demo Data"],
        horizontal=True,
        label_visibility="collapsed",
        key="manager_navigation",
    )
    st.divider()

    if page == "Overview":
        _render_overview(data)
    elif page == "Menu & Recipes":
        _render_menu_management(data)
    elif page == "Inventory":
        _render_inventory(data)
    elif page == "Orders & Kitchen":
        _render_orders(data)
    elif page == "Workstations":
        _render_workstations(data)
    elif page == "Settings":
        _render_settings(data)
    elif page == "Analytics":
        _render_analytics(data)
    elif page == "Demo Data":
        _render_data_tools(data)
