"""DiagTrott — application de gestion et de diagnostic.

Lancement :  streamlit run app.py
"""

import sys
import traceback as _traceback

import streamlit as st

from core import errors, i18n, ui
from core.db import init_db

init_db()

def _excepthook(type_exc, value, tb):
    try:
        errors.log_erreur("application", str(value), "".join(_traceback.format_tb(tb)))
    except Exception:
        pass
    sys.__excepthook__(type_exc, value, tb)

sys.excepthook = _excepthook

st.set_page_config(
    page_title=i18n.t("app_titre"),
    page_icon="assets/icon.svg",
    layout="wide",
    initial_sidebar_state="expanded",
)

ui.injecter_css()

with st.sidebar:
    st.image("assets/logo.svg", use_container_width=True)
    st.caption("Gestion d'atelier & diagnostic trottinettes / EDPM")

pages = {
    i18n.t("pilotage"): [
        st.Page("views/tableau_de_bord.py", title=i18n.t("tableau_de_bord"), icon="📊", default=True),
    ],
    i18n.t("atelier"): [
        st.Page("views/ordres.py", title=i18n.t("ordres"), icon="🧰"),
        st.Page("views/planning.py", title=i18n.t("planning"), icon="🗓️"),
        st.Page("views/diagnostic.py", title=i18n.t("diagnostic"), icon="🩺"),
    ],
    i18n.t("pieces"): [
        st.Page("views/pieces.py", title=i18n.t("pieces"), icon="🔩"),
        st.Page("views/stock.py", title=i18n.t("stock"), icon="📦"),
    ],
    i18n.t("commercial"): [
        st.Page("views/clients.py", title=i18n.t("clients"), icon="👥"),
        st.Page("views/vehicules.py", title=i18n.t("vehicules"), icon="🛴"),
        st.Page("views/documents.py", title=i18n.t("documents"), icon="🧾"),
        st.Page("views/ventes.py", title=i18n.t("ventes"), icon="🛒"),
    ],
    i18n.t("suivi_client"): [
        st.Page("views/suivi.py", title=i18n.t("suivi"), icon="🔎"),
    ],
    i18n.t("reglages"): [
        st.Page("views/parametres.py", title=i18n.t("parametres"), icon="⚙️"),
    ],
}

navigation = st.navigation(pages)
navigation.run()
