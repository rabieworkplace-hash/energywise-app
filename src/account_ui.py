"""Hosted account login and per-run workspace selection."""

import time

import streamlit as st

from access_ui import clear_login, demo_workspace
from account_api import AccountAPI, AccountError
from account_workspace import AccountWorkspace
from app_design import brand


def enabled():
    try:
        return bool(st.secrets.get("energy_supabase_url") and st.secrets.get("energy_supabase_publishable_key"))
    except FileNotFoundError:
        return False


def identify(account):
    return dict(account, refresh_at=time.time() + max(0, account.get("expires_in", 300) - 60))


def open_workspace(root, hosted):
    brand()
    if st.session_state.get("_anonymous_demo"):
        if st.sidebar.button("Exit demo"):
            clear_login()
            st.rerun()
        st.info("Sample household data. Changes apply to this browser session.")
        return demo_workspace(root)

    api = AccountAPI(st.secrets["energy_supabase_url"], st.secrets["energy_supabase_publishable_key"])
    account = st.session_state.get("_hosted_account")
    if account:
        st.sidebar.caption(f"Signed in as {account['user']['email']}")
        if st.sidebar.button("Sign out"):
            clear_login()
            st.rerun()
        try:
            if time.time() >= account["refresh_at"]:
                account = identify(api.refresh(account["refresh_token"]))
                st.session_state["_hosted_account"] = account
            hosted["workspace"] = AccountWorkspace(api, account)
        except AccountError as error:
            st.error(str(error))
            st.stop()
        return hosted["workspace"].path

    sign_in, demo = st.columns(2)
    with sign_in:
        st.subheader("Sign in")
        with st.form("account_sign_in", clear_on_submit=True):
            email = st.text_input("Email", max_chars=254)
            password = st.text_input("Password", type="password", max_chars=128)
            submitted = st.form_submit_button("Sign in", type="primary")
        if submitted:
            try:
                st.session_state["_hosted_account"] = identify(api.sign_in(email.strip(), password))
                st.rerun()
            except AccountError:
                st.error("Could not sign in. Check your email and password and try again.")
    with demo:
        st.subheader("Explore with sample data")
        if st.button("Try the demo"):
            clear_login()
            st.session_state["_anonymous_demo"] = True
            st.rerun()
    st.stop()
