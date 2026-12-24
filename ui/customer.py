"""Pickup menu, shopping cart, checkout and receipt history."""
from datetime import datetime

import streamlit as st

from backend.analytics import get_popular_dishes
from backend.media import get_dish_image_url
from backend.menu import get_portions_available
from backend.orders import calculate_bill, get_order_timeline, place_order
from backend.scheduler import estimate_pending_etas
from backend.storage import save_all_data
from ui.theme import esc, render_html


def _go(view):
    st.session_state["customer_view"] = view


def _reset_filters():
    st.session_state.update(customer_category_filter="All", dish_search="",
                            dish_sort="Recommended", available_only=False)


def _discover(data, category, query, stock_only, sort, sales):
    matches = []
    for key, item in data["menu"].items():
        if category != "All" and item.get("category", "Other") != category:
            continue
        fields = [item["name"], item.get("description", ""), item.get("category", ""), *item["recipe"]]
        if query.strip().casefold() not in " ".join(fields).casefold():
            continue
        portions = get_portions_available(item, data["inventory"])
        if stock_only and not portions:
            continue
        rank = {"Recommended": -sales.get(item["name"], 0),
                "Quickest": item["prep_time"], "Lowest price": item["price"]}[sort]
        matches.append(((not portions, rank), (key, item, portions)))
    return [dish for _, dish in sorted(matches, key=lambda row: row[0])]


def _add(key, quantity=1):
    cart = st.session_state["customer_cart"]
    cart[key] = cart.get(key, 0) + quantity


def _photo(key, item):
    url = get_dish_image_url(key)
    if url:
        return f'<img src="{esc(url)}" alt="{esc(item["name"])}" loading="lazy">'
    return f'<span class="menu-fallback">{esc(item.get("category", "Other"))}</span>'


def _plate(key, item, portions, currency, popular=False):
    label = ""
    if not portions:
        label = "Sold out"
    elif portions <= 5:
        label = f"Only {portions} left"
    elif popular:
        label = "Most ordered"
    badge = f'<span>{label}</span>' if label else ""
    render_html(
        f'<div class="plate {"sold" if not portions else ""}">'
        f'<div class="food-photo">{_photo(key, item)}{badge}</div>'
        f'<div class="dish-heading"><h2>{esc(item["name"])}</h2>'
        f'<strong>{esc(currency)}{item["price"]:g}</strong></div>'
        f'<div class="dish-info">{esc(item.get("category", "Other"))} · {item["prep_time"]} min prep</div>'
        f'<div class="dish-copy">{esc(item.get("description", ""))}</div></div>'
    )


@st.dialog("Dish details")
def _details(key, item, portions, currency):
    _plate(key, item, portions, currency)
    st.caption("Recipe ingredients")
    st.text(", ".join(item["recipe"]) or "Recipe unavailable")
    remaining = portions - st.session_state["customer_cart"].get(key, 0)
    if remaining > 0:
        qty = st.number_input("Quantity", 1, remaining, key=f"detail_quantity_{key}")
        st.caption(f"{remaining} available to add · {currency}{qty * item['price']:.2f} before tax and fees")
        if st.button("Add to cart", type="primary", width="stretch"):
            _add(key, qty)
            st.rerun()
    elif portions:
        st.info("Your cart already contains all available portions.")


def _menu(data, currency):
    menu = data["menu"]
    if not menu:
        st.info("The menu is empty. Check back later.")
        return
    sales = get_popular_dishes(data["orders"])
    categories = {}
    for item in menu.values():
        category = item.get("category", "Other")
        categories[category] = categories.get(category, 0) + sales.get(item["name"], 0)
    groups = ["All"] + sorted(categories, key=categories.get, reverse=True)
    if st.session_state.get("customer_category_filter") not in groups:
        st.session_state["customer_category_filter"] = "All"
    queued = sum(order["status"] == "Pending" for order in data["orders"].values())
    with st.container(key="menu_tools", gap="small"):
        heading, search, sort_by = st.columns([1.35, 1, .62], vertical_alignment="center")
        with heading:
            render_html(f'<div class="menu-head"><h1>Pickup menu</h1><span>{queued} in queue</span></div>')
        query = search.text_input("Search the menu", placeholder="Find a dish or ingredient",
                                  key="dish_search", icon=":material/search:", label_visibility="collapsed")
        sort = sort_by.selectbox("Sort by", ["Recommended", "Quickest", "Lowest price"],
                                 key="dish_sort", label_visibility="collapsed")
        with st.container(horizontal=True, vertical_alignment="center", horizontal_alignment="distribute"):
            group = st.radio("Browse by category", groups, key="customer_category_filter",
                             horizontal=True, label_visibility="collapsed")
            stock = st.toggle("In stock only", key="available_only")
    dishes = _discover(data, group, query, stock, sort, sales)
    if not dishes:
        st.info("No dishes match. Try another ingredient or category.")
        st.button("Clear filters", on_click=_reset_filters)
        return
    best = max((sales.get(item["name"], 0) for item in menu.values()), default=0)
    with st.container(key="menu_grid"):
        for key, item, portions in dishes:
            popular = best > 0 and sales.get(item["name"]) == best
            with st.container(key=f"plate_{key}", gap="small"):
                _plate(key, item, portions, currency, popular)
                with st.container(horizontal=True, wrap=False):
                    if st.button("Details", key=f"details_{key}", width="stretch"):
                        _details(key, item, portions, currency)
                    units = st.session_state["customer_cart"].get(key, 0)
                    label = f"Add · {units} in cart" if units else "Add"
                    st.button(label, icon=":material/add:", key=f"add_to_cart_{key}",
                              type="primary", width="stretch", disabled=units >= portions,
                              on_click=_add, args=(key,))
    with st.container(horizontal=True):
        cart = st.session_state["customer_cart"]
        if cart:
            subtotal = sum(menu[key]["price"] * qty for key, qty in cart.items())
            st.button(f"View cart · {currency}{subtotal:.2f} subtotal", key="basket_shortcut",
                      type="primary", on_click=_go, args=("Cart",))
        st.button("Refresh menu", icon=":material/refresh:", key="refresh_menu")
        if query or stock or group != "All" or sort != "Recommended":
            st.button("Clear filters", on_click=_reset_filters)


def _change(key):
    st.session_state["customer_cart"][key] = st.session_state[f"edit_{key}"]


def _remove(key):
    st.session_state["customer_cart"].pop(key, None)


def _receipt_identity(order):
    return tuple(order.get(k) for k in ("customer", "created_at", "notes", "total", "sequence"))


def _submit(data, cart, name, service, notes):
    ok, message, order = place_order(data, name, cart, service, notes)
    if not ok:
        st.error(message)
        return
    save_all_data(data)
    state = st.session_state
    number = order["order_id"]
    state.setdefault("order_receipts", {})[number] = _receipt_identity(order)
    state.update(customer_cart={}, last_order_id=number, track_order_id=number, placed=number)
    for key in ("checkout_customer_name", "checkout_service_type", "checkout_notes"):
        state.pop(key, None)
    _go("Track")
    st.rerun()


def _row(label, value):
    return f'<div class="bill-line"><span>{esc(label)}</span><strong>{esc(value)}</strong></div>'


def _bill(bill, currency, express):
    rows = _row("Subtotal", f"{currency}{bill['subtotal']:.2f}")
    if express:
        rows += _row("Express surcharge", f"{currency}{bill['express_fee']:.2f}")
    rows += _row(f"Tax ({bill['gst_percent']:g}%)", f"{currency}{bill['tax_amount']:.2f}")
    rows += _row("Total", f"{currency}{bill['total']:.2f}")
    render_html(f'<div class="bill">{rows}</div>')


def _lines(items, currency):
    render_html("".join(
        _row(f"{item['quantity']} × {item['name']}", f"{currency}{item['quantity'] * item['unit_price']:.2f}")
        for item in items.values()
    ))


def _basket(data, cart, currency, checkout):
    st.title("Checkout" if checkout else "Your cart")
    if not cart:
        st.info("Your cart is empty. Choose a dish to start your order.")
        st.button("Browse menu", type="primary", on_click=_go, args=("Menu",))
        return
    settings = data["settings"]
    threshold = settings.get("bulk_order_threshold", 8)
    surcharge = settings.get("express_surcharge_percent", 0)
    menu = data["menu"]
    subtotal = sum(menu[key]["price"] * qty for key, qty in cart.items())
    left, right = st.columns([1.45, 1], gap="large")
    with left:
        if checkout:
            name = st.text_input("Customer name", placeholder="Name for pickup", key="checkout_customer_name", max_chars=80)
            notes = st.text_area("Special instructions (optional)", max_chars=200,
                                 key="checkout_notes", placeholder="Less spicy, no onions…")
        else:
            for key, qty in cart.items():
                item = menu[key]
                with st.container(key=f"line_{key}", gap="small"):
                    render_html(f'<div class="cart-dish">{_photo(key, item)}<div>'
                                f'<strong>{esc(item["name"])}</strong><br>{esc(currency)}{item["price"]:g} each</div>'
                                f'<b>{esc(currency)}{item["price"] * qty:.2f}</b></div>')
                    with st.container(horizontal=True, vertical_alignment="center"):
                        st.number_input(f"Quantity of {item['name']}", 1, value=qty,
                                        key=f"edit_{key}", width=150, label_visibility="collapsed",
                                        on_change=_change, args=(key,))
                        st.button("Remove", key=f"remove_{key}", on_click=_remove, args=(key,))
                    if qty > get_portions_available(item, data["inventory"]):
                        st.warning("Not enough stock. Reduce this quantity or remove the dish.")
        st.button("Edit cart" if checkout else "Add more dishes", on_click=_go, args=("Cart" if checkout else "Menu",))
    with right, st.container(border=True):
        st.subheader("Order summary")
        if checkout:
            _lines({key: dict(name=menu[key]["name"], unit_price=menu[key]["price"], quantity=qty)
                    for key, qty in cart.items()}, currency)
        service = st.radio("Service type", ["Standard", "Express"], horizontal=True, key="checkout_service_type")
        st.caption(f"Express gets first priority (+{surcharge:g}%). Standard orders of {threshold}+ items automatically get Bulk priority at no extra cost.")
        if service == "Standard" and sum(cart.values()) >= threshold:
            st.info("Bulk priority applied.")
        bill = calculate_bill(subtotal, service, settings)
        _bill(bill, currency, service == "Express")
        if checkout:
            # Do not accept a revised price or recipe on an old confirmation.
            quote = (dict(cart), [menu[k] for k in cart], bill, service, threshold)
            previous = st.session_state.get("reviewed_quote")
            st.session_state["reviewed_quote"] = quote
            if st.button("Confirm and place order", type="primary", width="stretch"):
                if quote != previous:
                    st.warning("Order details changed. Check the updated summary and confirm again.")
                else:
                    _submit(data, cart, name, service, notes)
        else:
            st.button("Checkout", key="checkout", type="primary", width="stretch", on_click=_go, args=("Checkout",))


def _clock(timestamp):
    if not timestamp:
        return "Awaiting update"
    try:
        return datetime.fromisoformat(timestamp).strftime("%d %b · %I:%M %p")
    except (TypeError, ValueError):
        return "Time unavailable"


def _select_order(number):
    st.session_state.track_order_id = number


def _track(data, currency):
    state = st.session_state
    placed = state.pop("placed", None)
    if placed:
        st.success(f"Order #{placed} confirmed. Keep this number for pickup.")
    st.title("Order tracking")
    controls, refresh = st.columns([2, 1], vertical_alignment="bottom")
    number = controls.text_input("Order number", key="track_order_id", placeholder="Enter your pickup number").strip()
    refresh.button("Refresh order status", key="refresh_tracking")
    receipts = state.get("order_receipts", {})
    recent = [key for key in reversed(receipts) if key in data["orders"]
              and receipts[key] == _receipt_identity(data["orders"][key])][:3]
    if recent and (len(recent) > 1 or number not in recent):
        with st.container(horizontal=True, vertical_alignment="center", gap="small"):
            st.caption("Recent orders")
            for key in recent:
                st.button(f"#{key}", key=f"recent_{key}", disabled=key == number,
                          on_click=_select_order, args=(key,))
    if not number:
        st.info("Your order number appears after checkout.")
        return
    order = data["orders"].get(number)
    if not order:
        st.warning("No order found with that number.")
        return

    status = order["status"]
    progress, receipt = st.columns([1.25, 1], gap="large")
    with progress:
        stages = ("Pending", "Preparing", "Ready", "Completed")
        steps = ""
        if status in stages:
            current = stages.index(status)
            for index, stage in enumerate(stages):
                marker = ' aria-current="step"' if index == current else ""
                prefix = "✓ " if index < current else ""
                steps += f'<li{marker}>{prefix}{stage}</li>'
            steps = f'<ol aria-label="Pickup progress">{steps}</ol>'
        render_html(f'<div class="pickup-status" data-stage="{esc(status)}" role="status">'
                    f'<small>#{esc(number)} · {esc(order["tier"])}</small>'
                    f'<h2>{esc(status)}</h2>{steps}</div>')
        if status == "Pending":
            estimate = estimate_pending_etas(data["orders"], data["stations"]).get(number)
            if estimate:
                st.write(f"About {estimate['eta_minutes']} min including the queue. Wait for Ready before collecting.")
            else:
                st.write("Awaiting a workstation. Check again shortly.")
        elif status == "Preparing":
            st.write(f"Estimated {order['eta_minutes']} min from dispatch. Wait for Ready before collecting.")
        elif status == "Ready":
            st.success("Show your pickup number at the counter to collect your order.")
        elif status == "Completed":
            st.write("Collected. Thank you for ordering!")
        elif status == "Cancelled":
            st.warning("The kitchen cancelled this order and returned the reserved ingredients.")
        render_html("".join(_row(label, _clock(time)) for label, time in get_order_timeline(order)))
    with receipt:
        if state.get("order_receipts", {}).get(number) == _receipt_identity(order):
            with st.container(border=True):
                st.subheader("Your receipt")
                st.text(order["customer"])
                _lines(order["items"], currency)
                _bill(order, currency, order["tier"] == "Express")
                if order.get("notes"):
                    st.text(order["notes"])
        else:
            st.caption("Open your original ordering session to see personal details and the receipt.")
        st.button("Browse menu", on_click=_go, args=("Menu",), type="primary")


def render_customer_page(data):
    state = st.session_state
    state.setdefault("customer_view", "Menu")
    cart = state.setdefault("customer_cart", {})
    currency = data["settings"].get("currency_symbol", "₹")
    removed = cart.keys() - data["menu"].keys()
    if removed:
        for key in removed:
            del cart[key]
        st.warning("A dish left the menu and was removed. Please review your cart.")
        if state["customer_view"] == "Checkout":
            _go("Cart")
    view = state["customer_view"]
    if view == "Track":
        _track(data, currency)
    elif view in ("Cart", "Checkout"):
        _basket(data, cart, currency, view == "Checkout")
    else:
        _menu(data, currency)
