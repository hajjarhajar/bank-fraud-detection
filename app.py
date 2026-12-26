
import streamlit as st

from src.style import apply_style
from src.database import (
    get_postgres_stats,
    get_neo4j_stats
)

# ==========================================
# 1. CONFIGURATION
# ==========================================

st.set_page_config(
    page_title="Bank Fraud Detection",
    page_icon="🏦",
    layout="wide",
    initial_sidebar_state="expanded"
)

apply_style()

# ==========================================
# 2. EN-TÊTE
# ==========================================

st.title("🏦 Bank Fraud Detection")

st.markdown(
    """
    **Plateforme intelligente d'analyse et de détection des fraudes bancaires**

    """
)

st.divider()

# ==========================================
# 3. RÉCUPÉRATION DES DONNÉES
# ==========================================

postgres_data = None
neo4j_data = None

try:
    result_pg = get_postgres_stats()

    if result_pg["success"]:
        postgres_data = result_pg["data"]

except Exception:
    st.error("Impossible de récupérer les données bancaires.")

try:
    result_neo = get_neo4j_stats()

    if result_neo["success"]:
        neo4j_data = result_neo

except Exception:
    st.error("Impossible de récupérer les données du réseau bancaire.")

# ==========================================
# 4. INDICATEURS PRINCIPAUX
# ==========================================

st.subheader("📊 Vue d'ensemble")

if postgres_data is not None:

    col1, col2, col3, col4 = st.columns(4)

    col1.metric(
        "👥 Clients",
        f'{postgres_data["clients"]:,}'
    )

    col2.metric(
        "🏦 Comptes bancaires",
        f'{postgres_data["comptes"]:,}'
    )

    col3.metric(
        "💸 Virements",
        f'{postgres_data["virements"]:,}'
    )

    col4.metric(
        "🚨 Fraudes de référence",
        f'{postgres_data["fraudes"]:,}'
    )

else:
    st.warning("Les statistiques bancaires sont indisponibles.")

st.divider()

# ==========================================
# 5. ANALYSE DU RÉSEAU BANCAIRE
# ==========================================

st.subheader("🕸️ Analyse du réseau bancaire")

st.write(
    "Représentation des relations entre les clients, "
    "les comptes, les appareils et les adresses IP."
)

if neo4j_data is not None:

    col1, col2 = st.columns(2)

    col1.metric(
        "Nœuds du réseau",
        f'{neo4j_data["nodes"]:,}'
    )

    col2.metric(
        "Relations du réseau",
        f'{neo4j_data["relationships"]:,}'
    )

else:
    st.warning("Les statistiques du réseau sont indisponibles.")

st.divider()

# ==========================================
# 6. PRÉSENTATION DES FONCTIONNALITÉS
# ==========================================

st.subheader("🛡️ Fonctionnalités de la plateforme")

col1, col2 = st.columns(2)

with col1:
    st.markdown("### 🔍 Détection des fraudes")
    st.write(
        """
        - Détection des cycles de blanchiment.
        - Identification des comptes mules.
        - Détection des chaînes rapides de virements.
        """
    )

with col2:
    st.markdown("### 📈 Évaluation des performances")
    st.write(
        """
        - Calcul de la précision et du rappel.
        - Analyse des faux positifs et faux négatifs.
        - Mesure du temps d'exécution des détecteurs.
        """
    )

st.divider()

# ==========================================
# 7. ARCHITECTURE
# ==========================================

st.subheader("⚙️ Architecture technique")

col1, col2 = st.columns(2)

with col1:
    st.markdown("**PostgreSQL**")
    st.write(
        "Stockage structuré des clients, comptes et virements."
    )

with col2:
    st.markdown("**Neo4j**")
    st.write(
        "Analyse des relations et des connexions entre les entités bancaires."
    )

st.divider()
