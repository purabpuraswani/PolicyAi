"""Shared page introductions and evidence lists for both workspaces."""

from html import escape
import streamlit as st


def facts(items):
    rows = "".join(
        f"<li><strong>{escape(label)}</strong><span>{escape(body)}</span>"
        + (f"<small>{escape(note)}</small>" if note else "")
        + "</li>"
        for label, body, note in items
    )
    if rows:
        st.markdown(f'<ul class="scheme-facts">{rows}</ul>', unsafe_allow_html=True)


def page_header(title, instructions):
    st.title(title)
    bullets = "".join(f"<li>{escape(line)}</li>" for line in instructions)
    st.markdown(f'<ul class="page-guide">{bullets}</ul>', unsafe_allow_html=True)
