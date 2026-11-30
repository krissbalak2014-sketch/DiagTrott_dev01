"""DiagTrott — application de gestion et de diagnostic.

Lancement :  streamlit run app.py
"""

import streamlit as st

from core import ui
from core.db import init_db

st.set_page_config(
    page_title="DiagTrott",
    page_icon="🛴",
    layout="wide",
    initial_sidebar_state="expanded",
)

init_db()
ui.injecter_css()

with st.sidebar:
    st.markdown("### 🛴 DiagTrott")
    st.caption("Gestion d'atelier & diagnostic trottinettes / EDPM")

pages = {
    "Pilotage": [
        st.Page("views/tableau_de_bord.py", title="Tableau de bord", icon="📊", default=True),
    ],
    "Atelier": [
        st.Page("views/ordres.py", title="Ordres de réparation", icon="🧰"),
        st.Page("views/planning.py", title="Planning", icon="🗓️"),
        st.Page("views/diagnostic.py", title="Diagnostic & pannes", icon="🩺"),
    ],
    "Pièces": [
        st.Page("views/pieces.py", title="Pièces & compatibilité", icon="🔩"),
        st.Page("views/stock.py", title="Stock & commandes", icon="📦"),
    ],
    "Commercial": [
        st.Page("views/clients.py", title="Clients", icon="👥"),
        st.Page("views/vehicules.py", title="Véhicules", icon="🛴"),
        st.Page("views/documents.py", title="Devis & factures", icon="🧾"),
    ],
    "Suivi client": [
        st.Page("views/suivi.py", title="Suivi d'une réparation", icon="🔎"),
    ],
    "Réglages": [
        st.Page("views/parametres.py", title="Paramètres & sauvegarde", icon="⚙️"),
    ],
}

navigation = st.navigation(pages)
navigation.run()
