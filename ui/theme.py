"""Shared presentation helpers and page-specific stylesheets."""
from base64 import b64encode
from html import escape
from pathlib import Path

import streamlit as st


def esc(value):
    return escape(str(value), quote=True)


def render_html(html):
    st.html(html)


def inject_theme(manager):
    folder = Path(__file__).parent
    for name in ("base.css", "ops.css" if manager else "menu.css"):
        path = folder / name
        if path.is_file():
            st.html(path)


def brand(manager):
    mark = Path(__file__).resolve().parents[1] / "static/mark.svg"
    logo = b64encode(mark.read_bytes()).decode("ascii")
    render_html(f"""
        <div class="brand">
          <img src="data:image/svg+xml;base64,{logo}" width="44" height="44" alt="">
          Tiffin Club{'<small>Operations</small>' if manager else ''}
        </div>""")
