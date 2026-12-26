
import streamlit as st

from src.style import apply_style
from src.evaluation import run_fraud_evaluation


# ==========================================
# 1. CONFIGURATION
# ==========================================

st.set_page_config(
    page_title="Détection des fraudes",
    page_icon="🔍",
    layout="wide"
)

apply_style()

st.title("🔍 Centre de détection des fraudes")

st.markdown(
    """
    Analyse des comportements suspects à travers trois scénarios
    de fraude bancaire et évaluation des résultats obtenus.
    """
)

st.divider()


# ==========================================
# 2. METHODES DE DETECTION
# ==========================================

st.subheader("Méthodes de détection")

col1, col2, col3 = st.columns(3)

with col1:
    st.markdown("### 🔄 Cycle de blanchiment")
    st.write(
        "Détecte les transferts entre plusieurs comptes "
        "qui forment un cycle financier suspect."
    )

with col2:
    st.markdown("### 🕸️ Mules financières")
    st.write(
        "Identifie les comptes qui utilisent un même "
        "appareil ou une même adresse IP."
    )

with col3:
    st.markdown("### ⚡ Chaîne rapide")
    st.write(
        "Repère les séries de virements successifs "
        "effectués dans un intervalle de temps court."
    )

st.divider()


# ==========================================
# 3. LANCEMENT DE L'ANALYSE
# ==========================================

st.subheader("Exécution de l'analyse")

st.write(
    "Lancer les trois détecteurs pour comparer leurs résultats "
    "aux fraudes de référence enregistrées dans PostgreSQL."
)

if st.button(
    "▶ Lancer l'analyse antifraude",
    type="primary",
    use_container_width=True
):

    with st.spinner(
        "Analyse des données bancaires en cours..."
    ):
        result = run_fraud_evaluation()

    if result.get("success"):

        st.session_state["fraud_evaluation"] = result

        st.success(
            "L'analyse est terminée. Les résultats sont disponibles ci-dessous."
        )

    else:
        st.error("L'analyse n'a pas pu être terminée.")
        st.code(result.get("error", "Erreur inconnue."))


# ==========================================
# 4. AFFICHAGE DES RESULTATS
# ==========================================

evaluation = st.session_state.get("fraud_evaluation")

if evaluation:

    metrics = evaluation.get("metrics", {})
    global_data = metrics.get("GLOBAL")

    st.divider()
    st.subheader("📊 Résultats globaux")

    if global_data:

        col1, col2, col3, col4 = st.columns(4)

        col1.metric(
            "Rappel global",
            f'{global_data["rappel"]:.2f}%'
        )

        col2.metric(
            "Précision globale",
            f'{global_data["precision"]:.2f}%'
        )

        col3.metric(
            "Fraudes identifiées",
            f'{global_data["tp"]:,}'
        )

        col4.metric(
            "Détections totales",
            f'{global_data["detected"]:,}'
        )

        false_positives = max(
            0,
            global_data["detected"] - global_data["tp"]
        )

        false_negatives = max(
            0,
            global_data["truth"] - global_data["tp"]
        )

        col1, col2, col3 = st.columns(3)

        col1.metric(
            "Fraudes de référence",
            f'{global_data["truth"]:,}'
        )

        col2.metric(
            "Faux positifs",
            f'{false_positives:,}'
        )

        col3.metric(
            "Faux négatifs",
            f'{false_negatives:,}'
        )

        st.caption(
            f'Période analysée : {evaluation.get("window_days", "Non précisée")} jours '
            f'| Temps total : {global_data["time_seconds"]:.2f} secondes'
        )

    st.divider()

    # ======================================
    # 5. RESULTATS PAR DETECTEUR
    # ======================================

    st.subheader("Résultats par méthode")

    scenarios = [
        ("cycle_blanchiment", "🔄 Cycle de blanchiment"),
        ("mules_appareil_ip", "🕸️ Mules financières"),
        ("chaine_rapide", "⚡ Chaîne rapide")
    ]

    for scenario, title in scenarios:

        data = metrics.get(scenario)

        if not data:
            continue

        with st.container():

            st.markdown(f"### {title}")

            col1, col2, col3, col4 = st.columns(4)

            col1.metric(
                "Rappel",
                f'{data["rappel"]:.2f}%'
            )

            col2.metric(
                "Précision",
                f'{data["precision"]:.2f}%'
            )

            col3.metric(
                "Détections",
                f'{data["detected"]:,}'
            )

            col4.metric(
                "Temps d'exécution",
                f'{data["time_seconds"]:.2f} s'
            )

            st.caption(
                f'Fraudes de référence : {data["truth"]:,} | '
                f'Vrais positifs : {data["tp"]:,} | '
                f'Faux positifs : {max(0, data["detected"] - data["tp"]):,} | '
                f'Faux négatifs : {max(0, data["truth"] - data["tp"]):,}'
            )

            st.divider()

    # ======================================
    # 6. INTERPRETATION
    # ======================================

    st.subheader("💡 Interprétation des résultats")

    if global_data:

        precision = global_data["precision"]
        recall = global_data["rappel"]

        st.write(
            f"""
            - **Rappel : {recall:.2f}%** — proportion des fraudes de référence
              qui ont été identifiées.
            - **Précision : {precision:.2f}%** — proportion des détections
              qui correspondent réellement aux fraudes de référence.
            """
        )

        if precision < 100:
            st.warning(
                "Certaines détections sont des faux positifs : "
                "elles ont été signalées par le système sans correspondre "
                "à une fraude de référence."
            )

        if recall == 100:
            st.success(
                "Toutes les fraudes présentes dans le jeu de référence "
                "ont été détectées lors de cette évaluation."
            )

    # ======================================
    # 7. DETAILS TECHNIQUES
    # ======================================

    with st.expander("Afficher les résultats techniques complets"):
        st.json(evaluation)

else:

    st.info(
        "Aucune évaluation disponible. Lance l'analyse pour afficher "
        "les résultats des détecteurs."
    )
