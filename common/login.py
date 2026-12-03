"""Authentication and session control.

- Credentials come from .env / st.secrets (APP_USERNAME / APP_PASSWORD).
- Login status is kept in st.session_state, so it survives reruns and
  navigation between pages for the whole browser session.
- After 5 failed attempts the form is locked for 60 seconds.
"""
import hmac
import time
from datetime import datetime

import streamlit as st

from common.config import APP_TITLE, get_setting

MAX_ATTEMPTS = 5
LOCKOUT_SECONDS = 60


def _init_state():
    defaults = {"authenticated": False, "username": None, "login_time": None,
                "failed_attempts": 0, "locked_until": 0.0}
    for k, v in defaults.items():
        st.session_state.setdefault(k, v)


def check_credentials(username: str, password: str) -> bool:
    expected_user = get_setting("APP_USERNAME", "admin")
    expected_pwd = get_setting("APP_PASSWORD", "admin")
    # constant-time comparison avoids timing attacks
    user_ok = hmac.compare_digest(username.strip().encode(), expected_user.encode())
    pwd_ok = hmac.compare_digest(password.encode(), expected_pwd.encode())
    return user_ok and pwd_ok


def is_authenticated() -> bool:
    _init_state()
    return st.session_state.authenticated


def login_form():
    """Render the login screen."""
    _init_state()
    left, centre, right = st.columns([1, 1.3, 1])
    with centre:
        st.markdown(f"## ⚽ {APP_TITLE}")
        st.caption("Master's in Advanced Python Applied to Football · Module 8")

        remaining = st.session_state.locked_until - time.time()
        if remaining > 0:
            st.error(f"Too many failed attempts. Try again in {int(remaining)} s.")
            return

        with st.form("login_form"):
            username = st.text_input("Username", placeholder="admin")
            password = st.text_input("Password", type="password", placeholder="admin")
            submitted = st.form_submit_button("Log in", type="primary", width="stretch")

        if submitted:
            if check_credentials(username, password):
                st.session_state.authenticated = True
                st.session_state.username = username.strip()
                st.session_state.login_time = datetime.now().strftime("%d/%m/%Y %H:%M")
                st.session_state.failed_attempts = 0
                st.rerun()
            else:
                st.session_state.failed_attempts += 1
                left_tries = MAX_ATTEMPTS - st.session_state.failed_attempts
                if left_tries <= 0:
                    st.session_state.locked_until = time.time() + LOCKOUT_SECONDS
                    st.session_state.failed_attempts = 0
                    st.error("Too many failed attempts. Login locked for 60 s.")
                else:
                    st.error(f"Invalid username or password ({left_tries} attempts left).")
        st.info("Demo credentials: **admin / admin**", icon="🔑")


def logout():
    for key in list(st.session_state.keys()):
        del st.session_state[key]
    st.switch_page("home.py")


def require_login():
    """Call at the top of every protected page."""
    if not is_authenticated():
        login_form()
        st.stop()
