import streamlit as st

from src.config import APP_TITLE
from src.state import init_session_state, require_authenticated_user


st.set_page_config(
    page_title=f"招聘数据看板 | {APP_TITLE}",
    page_icon="📊",
    layout="wide",
    initial_sidebar_state="expanded",
)

init_session_state()
require_authenticated_user({"hr", "manager", "admin"})
st.switch_page("app.py")
