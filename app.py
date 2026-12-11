import os
import streamlit as st
from dotenv import load_dotenv

load_dotenv()
from core import store as s
from ui import admin, citizen

st.set_page_config(
    page_title="PolicyAI · Policy discovery",
    page_icon=":material/local_library:",
    layout="wide",
)
s.init()
st.markdown(
    """<style>
.block-container{max-width:1250px;padding-top:2.2rem}
h1,h2,h3{letter-spacing:-.035em;color:#102A43}
.hero{border-top:4px solid #36b49b;background:#102A43;color:#fff;border-radius:16px;padding:clamp(22px,4vw,52px);margin-bottom:18px}
.hero h1{color:white;font-size:clamp(2.1rem,4vw,3.6rem);line-height:1.06;max-width:820px}
.hero p{max-width:700px;color:#d9e6ec;font-size:1.05rem}
.hero small,.brand small{letter-spacing:.14em;font-weight:700;color:#82ddca}
.brand{font-size:1.75rem;letter-spacing:-.06em;font-weight:750;color:#102A43}.brand span{color:#087F8C}
[data-testid="stVerticalBlockBorderWrapper"]{background:white}
.scheme-facts{list-style:none;padding:0!important;margin:.35rem 0;max-width:78ch}
.scheme-facts li{position:relative;padding:0 0 .85rem 1.35rem;line-height:1.48}
.scheme-facts li:last-child{padding-bottom:0}
.scheme-facts li::before{content:'';position:absolute;left:.12rem;top:.49rem;width:.45rem;height:.45rem;background:#087F8C;border-radius:50%}
.scheme-facts strong,.scheme-facts span,.scheme-facts small{display:block}
.scheme-facts strong{color:#102A43;font-size:1rem}
.scheme-facts small{color:#52687a;margin-top:.15rem;overflow-wrap:anywhere}
.page-guide{background:#edf6f5;border-left:3px solid #087f8c;border-radius:0 10px 10px 0;padding:12px 20px 12px 36px!important;margin:0 0 1rem;color:#244458}
.page-guide li{padding:.14rem 0;line-height:1.5}
.page-guide li::marker{color:#087f8c}
</style>""",
    unsafe_allow_html=True,
)
citizens = {
    "Home": citizen.home,
    "Find My Schemes": citizen.find,
    "Ask PolicyAI": citizen.chat,
    "Saved Policies": citizen.saved,
}
admins = {
    "Admin Dashboard": admin.dashboard,
    "Upload Documents": admin.upload,
    "Review & Publish": admin.review,
    "Policy Management": admin.manage,
    "Knowledge Base": admin.knowledge,
    "Analytics & Activity": admin.analytics,
}
with st.sidebar:
    st.markdown(
        '<div class="brand">Policy<span>AI</span></div>', unsafe_allow_html=True
    )
    st.caption("Discover. Understand. Empower.")
    st.divider()
    portal = st.selectbox("Workspace", ["Citizen Portal", "Admin Portal"])
    if portal == "Citizen Portal":
        page = st.radio("Citizen navigation", list(citizens), key="nav")
    elif st.session_state.get("admin") == s.TOKEN:
        page = st.radio("Administration", list(admins), key="admin_page")
        if st.button("Sign out"):
            st.session_state.pop("admin", None)
            st.rerun()

if "notice" in st.session_state:
    st.success(st.session_state.pop("notice"))
if portal == "Citizen Portal":
    citizens[page]()
elif st.session_state.get("admin") == s.TOKEN:
    try:
        admins[page]()
    except ValueError as exc:
        st.error(str(exc))
else:
    st.title("Administrator sign-in")
    configured = os.getenv("POLICYAI_ADMIN_PASSWORD")
    if not configured:
        try:
            configured = st.secrets.get("POLICYAI_ADMIN_PASSWORD")
        except FileNotFoundError:
            configured = None
    if configured:
        with st.form("login", clear_on_submit=True):
            password = st.text_input("Administrator password", type="password")
            if st.form_submit_button("Sign in", type="primary"):
                auth = s.login(password, configured)
                if auth:
                    st.session_state.admin = auth
                    st.rerun()
                st.error("Password was not accepted.")
    else:
        st.info(
            "Set POLICYAI_ADMIN_PASSWORD in the local .env file or Streamlit secrets, then restart the app."
        )
st.divider()
st.caption(
    "PolicyAI is an educational policy discovery and recommendation platform. It is not an official government service. Policy relevance does not guarantee eligibility, benefits or application approval. Always verify requirements with the latest official government sources."
)
