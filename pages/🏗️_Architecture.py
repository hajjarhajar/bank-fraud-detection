
import streamlit as st
from src.style import apply_style

st.set_page_config(
    page_title="Architecture",
    page_icon="🏗️",
    layout="wide"
)
apply_style()

st.title("🏗️ Architecture du système")
st.caption("Organisation et complémentarité de PostgreSQL et Neo4j.")

st.divider()

# Présentation générale
st.subheader("Architecture globale")

st.markdown("""
Notre plateforme utilise deux bases de données complémentaires :

- **PostgreSQL** : stockage des données bancaires et gestion des transactions.
- **Neo4j** : représentation des relations entre clients, comptes, appareils et adresses IP.
""")

st.divider()

# PostgreSQL
st.subheader("1. PostgreSQL — Base relationnelle")

col1, col2 = st.columns([2, 1])

with col1:
    st.write("""
    PostgreSQL est utilisé pour gérer les données structurées de la banque.

    **Principales tables :**
    - clients
    - comptes
    - virements
    - appareils
    - adresses_ip
    - fraude_ground_truth

    **Responsabilités :**
    - Enregistrer les clients et leurs comptes.
    - Gérer les virements de manière transactionnelle.
    - Garantir la cohérence des soldes.
    - Conserver les fraudes de référence pour l'évaluation.
    """)

with col2:
    st.info("PostgreSQL : intégrité et transactions ACID")

st.divider()

# Neo4j
st.subheader("2. Neo4j — Base orientée graphe")

col1, col2 = st.columns([2, 1])

with col1:
    st.write("""
    Neo4j représente les liens entre les différentes entités bancaires.

    **Nœuds :**
    - Client
    - Compte
    - Appareil
    - IP

    **Relations :**
    - POSSEDE
    - VIRE
    - UTILISE_APPAREIL
    - UTILISE_IP

    **Responsabilités :**
    - Explorer les transferts entre comptes.
    - Identifier les appareils partagés.
    - Rechercher les cycles de transferts.
    - Détecter les chaînes de transactions rapides.
    """)

with col2:
    st.info("Neo4j : exploration des relations et détection de réseaux")

st.divider()

# Synchronisation
st.subheader("3. Synchronisation des données")

st.write("""
Le script `etl/sync_neo4j.py` synchronise les données de PostgreSQL vers Neo4j.

Les identifiants communs permettent de retrouver les mêmes entités dans les deux bases.

La synchronisation utilise MERGE pour éviter de créer des doublons lors d'une synchronisation répétée.
""")

st.warning(
    "La synchronisation n'est pas une transaction distribuée : "
    "une erreur peut nécessiter une nouvelle synchronisation."
)

st.divider()

# Pourquoi deux bases
st.subheader("4. Pourquoi utiliser deux bases de données ?")

st.markdown("""
| PostgreSQL | Neo4j |
|---|---|
| Données structurées | Relations complexes |
| Transactions ACID | Parcours du graphe |
| Gestion des soldes | Analyse des réseaux |
| Cohérence bancaire | Détection de comportements suspects |

**Conclusion :** les deux bases répondent à des besoins différents et complémentaires.
""")

st.divider()

st.subheader("5. Volumétrie du projet")

col1, col2, col3 = st.columns(3)

col1.metric("Clients", "5 000")
col2.metric("Virements", "100 000")
col3.metric("Fraudes injectées", "429")

col1, col2 = st.columns(2)

col1.metric("Nœuds Neo4j", "19 800")
col2.metric("Relations Neo4j", "115 000")
