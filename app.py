"""Tiffin Club ordering and kitchen operations."""
import os
import secrets

import streamlit as st

from backend.storage import load_all_data
from ui.customer import render_customer_page
from ui.manager import render_manager_page
from ui.theme import brand, inject_theme, render_html


def configured_pin():
    pin = os.environ.get("KITCHEN_MANAGER_PIN")
    if pin:
        return pin
    try:
        return st.secrets.get("manager_pin")
    except FileNotFoundError:
        return None


def render_manager_login():
    configured = configured_pin()
    with st.container(key="gate", width=450):
        render_html('<div class="staff">TC &nbsp; / &nbsp; STAFF ACCESS</div>')
        st.title("Manager sign in")
        st.write("Manage orders, stations and stock.")
        with st.form("access", clear_on_submit=True, border=False):
            pin = st.text_input("Manager PIN", type="password", key="manager_pin_input")
            login = st.form_submit_button("Login", type="primary", width="stretch")
        if login:
            if secrets.compare_digest(pin.encode(), str(configured or "2468").encode()):
                st.session_state.manager_authenticated = True
                st.rerun()
            st.error("Incorrect PIN. Please try again.")
        if not configured:
            st.caption("Local demo access · See README for the demo PIN. Set a private PIN before sharing.")


def navigate(view):
    state = st.session_state
    state.selected_portal = "Manager Portal" if view == "Manager" else "Customer Portal"
    if view != "Manager":
        state.customer_view = view


def logout():
    st.session_state.manager_authenticated = False
    st.session_state.pop("manager_navigation", None)


def navigation(manager):
    state = st.session_state
    view = state.get("customer_view", "Menu")
    count = sum(state.get("customer_cart", {}).values())
    with st.container(key="mast", horizontal=True, vertical_alignment="center"):
        with st.container(width="stretch", key="wordmark"):
            brand(manager)
        with st.container(horizontal=True, width="content", key="links", gap="xxsmall"):
            st.button("Menu", key="nav_customer_portal", on_click=navigate, args=("Menu",),
                      type="secondary" if not manager and view == "Menu" else "tertiary")
            if manager:
                if state.get("manager_authenticated"):
                    st.button("Logout", on_click=logout, icon=":material/logout:")
            else:
                st.button("Track", key="nav_track", on_click=navigate, args=("Track",),
                          type="secondary" if view == "Track" else "tertiary")
                st.button("Manager", key="nav_manager_portal", type="tertiary",
                          on_click=navigate, args=("Manager",))
                st.button(f"Cart ({count})", key="nav_cart", icon=":material/shopping_bag:",
                          type="primary", on_click=navigate, args=("Cart",))


def main():
    st.set_page_config(page_title="Tiffin Club · Smart Cloud Kitchen", layout="wide",
                       page_icon=":material/lunch_dining:", initial_sidebar_state="collapsed")
    state = st.session_state
    state.setdefault("customer_view", "Menu")
    manager = state.setdefault("selected_portal", "Customer Portal") == "Manager Portal"
    inject_theme(manager)
    # Streamlit cleans up widget state when its page is no longer rendered.
    for key in ("dish_search", "dish_sort", "customer_category_filter", "available_only",
                "checkout_customer_name", "checkout_notes", "checkout_service_type", "track_order_id"):
        if key in state:
            state[key] = state[key]
    navigation(manager)
    try:
        if manager and not state.get("manager_authenticated"):
            render_manager_login()
        elif manager:
            render_manager_page(load_all_data())
        else:
            render_customer_page(load_all_data())
    except (ValueError, RuntimeError, OSError) as error:
        st.error(f"Kitchen data unavailable. {error}" if manager and state.get("manager_authenticated")
                 else "Kitchen data changed or could not be read. Refresh and review your order before trying again.")
        st.button("Refresh data")
    render_html('<div class="colophon"><b>Tiffin Club</b> Smart Cloud Kitchen</div>')


if __name__ == "__main__":
    main()
