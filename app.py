"""Main entry point for the Smart Cloud Kitchen Streamlit application."""

import os

import streamlit as st

from backend.storage import load_all_data
from ui.customer import render_customer_page
from ui.manager import render_manager_page


def get_manager_pin():
    """Read the manager PIN from an environment variable or Streamlit secrets."""
    environment_pin = os.environ.get("KITCHEN_MANAGER_PIN")
    if environment_pin:
        return environment_pin

    try:
        secret_pin = st.secrets.get("manager_pin")
        if secret_pin:
            return str(secret_pin)
    except Exception:
        # Streamlit secrets are optional for a local classroom demonstration.
        pass

    return "2468"  # Demo fallback; replace this before any real deployment.


def render_manager_login():
    """Display a small PIN gate before showing the manager dashboard."""
    st.title("Manager Login")
    st.write("Enter the manager PIN to open the administration dashboard.")
    pin = st.text_input("Manager PIN", type="password", key="manager_pin_input")
    if st.button("Login", type="primary"):
        if pin == get_manager_pin():
            st.session_state["manager_authenticated"] = True
            st.success("Manager access granted.")
            st.rerun()
        else:
            st.error("Incorrect PIN. Please try again.")
    st.caption("Local demo PIN: 2468. Change it using KITCHEN_MANAGER_PIN or .streamlit/secrets.toml before sharing the application.")


def main():
    st.set_page_config(
        page_title="Smart Cloud Kitchen",
        page_icon="🍽️",
        layout="wide",
        initial_sidebar_state="expanded",
    )

    data = load_all_data()

    st.sidebar.title("Smart Cloud Kitchen")
    st.sidebar.caption("Procedural Python · Streamlit · JSON storage")
    selected_portal = st.sidebar.radio(
        "Choose portal",
        ["Customer Portal", "Manager Dashboard"],
        key="selected_portal",
    )
    st.sidebar.divider()
    st.sidebar.caption("Customer access is open. Manager access requires a PIN.")

    if selected_portal == "Customer Portal":
        render_customer_page(data)
    else:
        if not st.session_state.get("manager_authenticated", False):
            render_manager_login()
        else:
            left, right = st.columns([5, 1])
            with left:
                st.success("Manager session active")
            with right:
                if st.button("Logout"):
                    st.session_state["manager_authenticated"] = False
                    st.rerun()
            render_manager_page(data)


if __name__ == "__main__":
    main()
