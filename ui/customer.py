"""Customer-facing menu, cart, checkout and order tracking screens."""

import streamlit as st

from backend.menu import get_dish_availability
from backend.orders import calculate_bill, place_order
from backend.scheduler import refresh_pending_etas
from backend.storage import save_all_data


def _get_currency(data):
    return data["settings"].get("currency_symbol", "₹")


def _show_customer_menu(data):
    st.subheader("Live Menu")
    st.caption("Unavailable dishes remain visible, but cannot be added to your cart. Stock is checked again at checkout.")

    menu = data["menu"]
    inventory = data["inventory"]
    currency = _get_currency(data)

    if not menu:
        st.info("The restaurant menu is currently empty. Please check again later.")
        return

    menu_items = list(menu.items())
    for start_index in range(0, len(menu_items), 3):
        columns = st.columns(3)
        for column_index, column in enumerate(columns):
            item_index = start_index + column_index
            if item_index >= len(menu_items):
                continue

            item_id, item = menu_items[item_index]
            available, problems = get_dish_availability(item, inventory)
            with column:
                with st.container(border=True):
                    st.markdown(f"**{item.get('name', item_id)}**")
                    st.caption(f"{item.get('category', 'Other')} · {item_id}")
                    st.markdown(f"### {currency}{float(item.get('price', 0)):.2f}")
                    st.write(f"Estimated preparation: {item.get('prep_time', 0)} min")
                    if available:
                        st.success("Available")
                    else:
                        st.error("Currently unavailable")
                        st.caption("Reason: " + "; ".join(problems))

                    quantity = st.number_input(
                        "Quantity",
                        min_value=1,
                        max_value=50,
                        value=1,
                        step=1,
                        key=f"customer_qty_{item_id}",
                        disabled=not available,
                    )
                    if st.button(
                        "Add to cart",
                        key=f"add_to_cart_{item_id}",
                        use_container_width=True,
                        disabled=not available,
                    ):
                        cart = st.session_state.get("customer_cart", {})
                        cart[item_id] = int(cart.get(item_id, 0)) + int(quantity)
                        st.session_state["customer_cart"] = cart
                        st.toast(f"Added {quantity} × {item.get('name', item_id)}")


def _show_cart_and_checkout(data):
    st.subheader("Your Cart")
    cart = st.session_state.get("customer_cart", {})
    menu = data["menu"]
    currency = _get_currency(data)

    # Remove deleted menu items from a stale browser session.
    cleaned_cart = {}
    for item_id, quantity in cart.items():
        if item_id in menu:
            cleaned_cart[item_id] = quantity
    cart = cleaned_cart
    st.session_state["customer_cart"] = cart

    if not cart:
        st.info("Your cart is empty. Add dishes from the menu above.")
        return

    subtotal = 0.0
    for item_id, quantity in list(cart.items()):
        item = menu[item_id]
        line_total = float(item.get("price", 0)) * int(quantity)
        subtotal += line_total
        left, middle, right = st.columns([4, 2, 1])
        left.write(f"**{item.get('name', item_id)}** × {quantity}")
        middle.write(f"{currency}{line_total:.2f}")
        if right.button("Remove", key=f"remove_cart_{item_id}"):
            del cart[item_id]
            st.session_state["customer_cart"] = cart
            st.rerun()

    customer_name = st.text_input("Customer name", key="checkout_customer_name")
    requested_service = st.radio(
        "Service type",
        ["Standard", "Express"],
        horizontal=True,
        key="checkout_service_type",
        help="Express receives the highest queue priority and may include a configurable surcharge.",
    )
    bill_preview = calculate_bill(subtotal, requested_service, data["settings"])
    st.divider()
    st.write(f"Subtotal: **{currency}{bill_preview['subtotal']:.2f}**")
    if requested_service == "Express":
        st.write(f"Express surcharge: {currency}{bill_preview['express_fee']:.2f}")
    st.write(
        f"Tax ({bill_preview['gst_percent']:g}% project setting): "
        f"{currency}{bill_preview['tax_amount']:.2f}"
    )
    st.markdown(f"### Total: {currency}{bill_preview['total']:.2f}")

    if st.button("Confirm and place order", type="primary", use_container_width=True):
        success, message, order_details = place_order(
            data, customer_name, cart, requested_service
        )
        if success:
            save_all_data(data)
            st.session_state["customer_cart"] = {}
            st.session_state["last_order_id"] = order_details["order_id"]
            st.session_state["track_order_id"] = order_details["order_id"]
            st.session_state["last_customer_name"] = customer_name.strip()
            st.success(message)
            st.rerun()
        else:
            st.error(message)


def _show_order_tracking(data):
    st.subheader("Track an Order")
    default_order_id = st.session_state.get("last_order_id", "")
    order_id = st.text_input("Enter your order number", value=str(default_order_id), key="track_order_id")

    if not order_id.strip():
        st.caption("Your order number appears after checkout.")
        return

    order = data["orders"].get(order_id.strip())
    if not order:
        st.warning("No order found with that number.")
        return

    status = order.get("status", "Unknown")
    st.markdown(f"**Order #{order_id.strip()} — {status}**")
    st.write(f"Customer: {order.get('customer', 'Customer')}")
    st.write(f"Order category: {order.get('tier', 'Standard')}")
    st.write(f"Total bill: {_get_currency(data)}{float(order.get('total', 0)):.2f}")

    if status == "Pending":
        refresh_pending_etas(data["orders"], data["stations"])
        eta = order.get("eta_minutes")
        if eta is not None:
            st.info(f"Estimated preparation time: about {eta} minutes. This is a queue-based estimate.")
        st.caption("Your order is waiting for the kitchen manager to dispatch it.")
    elif status == "Preparing":
        st.info(f"Your order is being prepared at {order.get('station', 'a workstation')}.")
        st.caption(f"Estimated station completion: about {order.get('eta_minutes', '—')} minutes from dispatch.")
    elif status == "Ready":
        st.success("Your order is ready for collection.")
    elif status == "Completed":
        st.success("Your order has been completed. Thank you!")
    elif status == "Cancelled":
        st.error("This order was cancelled. Reserved ingredients were returned to inventory.")


def render_customer_page(data):
    """Render the entire customer portal."""
    st.title("Customer Portal")
    title_column, refresh_column = st.columns([5, 1])
    with title_column:
        st.write("Browse the live menu, build your cart and track your order.")
    with refresh_column:
        if st.button("Refresh menu", use_container_width=True):
            st.rerun()

    _show_customer_menu(data)
    st.divider()
    _show_cart_and_checkout(data)
    st.divider()
    _show_order_tracking(data)
