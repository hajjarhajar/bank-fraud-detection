
import streamlit as st
import pandas as pd

from src.style import apply_style


# ==========================================
# 1. CONFIGURATION
# ==========================================

st.set_page_config(
    page_title="Performances",
    page_icon="📊",
    layout="wide"
)

apply_style()

st.title("📊 Analyse des performances")
st.markdown(
    """
    Tableau de bord d'évaluation et de comparaison
    des méthodes de détection des fraudes bancaires.
    """
)

st.divider()


# ==========================================
# 2. RECUPERATION DES RESULTATS
# ==========================================

evaluation = st.session_state.get("fraud_evaluation")

if not evaluation:
    st.info(
        "Aucune évaluation disponible. "
        "Lance d'abord une analyse depuis la page Détection."
    )
    st.stop()

metrics = evaluation.get("metrics", {})
global_result = metrics.get("GLOBAL")

if not global_result:
    st.error("Les résultats globaux sont indisponibles.")
    st.stop()


# ==========================================
# 3. PREPARATION DES DONNEES
# ==========================================

names = {
    "cycle_blanchiment": "Cycle de blanchiment",
    "mules_appareil_ip": "Mules financières",
    "chaine_rapide": "Chaîne rapide"
}

rows = []

for key, name in names.items():

    result = metrics.get(key)

    if result is None:
        continue

    tp = result["tp"]
    detected = result["detected"]
    truth = result["truth"]

    rows.append({
        "Méthode": name,
        "Rappel (%)": result["rappel"],
        "Précision (%)": result["precision"],
        "Détections": detected,
        "Fraudes de référence": truth,
        "Vrais positifs": tp,
        "Faux positifs": max(0, detected - tp),
        "Faux négatifs": max(0, truth - tp),
        "Temps (s)": result["time_seconds"]
    })

if not rows:
    st.warning("Aucun résultat de détecteur disponible.")
    st.stop()

df = pd.DataFrame(rows)

false_positives = max(
    0,
    global_result["detected"] - global_result["tp"]
)

false_negatives = max(
    0,
    global_result["truth"] - global_result["tp"]
)


# ==========================================
# 4. INDICATEURS GLOBAUX
# ==========================================

st.subheader("Vue globale")

col1, col2, col3, col4 = st.columns(4)

with col1:
    st.metric(
        "🎯 Rappel global",
        f'{global_result["rappel"]:.2f}%'
    )

with col2:
    st.metric(
        "📌 Précision globale",
        f'{global_result["precision"]:.2f}%'
    )

with col3:
    st.metric(
        "🚨 Fraudes identifiées",
        f'{global_result["tp"]:,}'
    )

with col4:
    st.metric(
        "⏱️ Temps total",
        f'{global_result["time_seconds"]:.2f} s'
    )

col1, col2, col3 = st.columns(3)

col1.metric(
    "Fraudes de référence",
    f'{global_result["truth"]:,}'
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
    f'Période d’analyse : {evaluation.get("window_days", "Non précisée")} jours'
)

st.divider()


# ==========================================
# 5. TABLEAU COMPARATIF
# ==========================================

st.subheader("Comparaison des trois détecteurs")

st.dataframe(
    df,
    use_container_width=True,
    hide_index=True,
    column_config={
        "Rappel (%)": st.column_config.ProgressColumn(
            "Rappel",
            min_value=0,
            max_value=100,
            format="%.2f%%"
        ),
        "Précision (%)": st.column_config.ProgressColumn(
            "Précision",
            min_value=0,
            max_value=100,
            format="%.2f%%"
        ),
        "Temps (s)": st.column_config.NumberColumn(
            "Temps",
            format="%.2f s"
        )
    }
)

st.divider()


# ==========================================
# 6. GRAPHIQUE RAPPEL ET PRECISION
# ==========================================

st.subheader("🎯 Efficacité des détecteurs")

chart_metrics = df.set_index("Méthode")[
    ["Rappel (%)", "Précision (%)"]
]

st.bar_chart(
    chart_metrics,
    y_label="Pourcentage"
)

st.caption(
    "Le rappel mesure les fraudes de référence retrouvées. "
    "La précision mesure la fiabilité des alertes générées."
)

st.divider()


# ==========================================
# 7. TEMPS D'EXECUTION
# ==========================================

st.subheader("⚡ Performance temporelle")

time_data = df.set_index("Méthode")[["Temps (s)"]]

st.bar_chart(
    time_data,
    y_label="Secondes"
)

fastest = df.loc[df["Temps (s)"].idxmin()]

st.info(
    f'Le détecteur le plus rapide est **{fastest["Méthode"]}**, '
    f'avec un temps de {fastest["Temps (s)"]:.2f} secondes.'
)

st.divider()


# ==========================================
# 8. ANALYSE DES ERREURS
# ==========================================

st.subheader("⚠️ Analyse des erreurs")

col1, col2 = st.columns(2)

with col1:
    st.markdown("#### Faux positifs")
    st.metric(
        "Alertes supplémentaires",
        f"{false_positives:,}"
    )
    st.write(
        "Alertes générées par les détecteurs qui ne correspondent "
        "pas aux fraudes présentes dans le jeu de référence."
    )

with col2:
    st.markdown("#### Faux négatifs")
    st.metric(
        "Fraudes manquées",
        f"{false_negatives:,}"
    )
    st.write(
        "Fraudes présentes dans le jeu de référence "
        "qui n'ont pas été identifiées."
    )

st.divider()


# ==========================================
# 9. INTERPRETATION
# ==========================================

st.subheader("💡 Interprétation des résultats")

precision = global_result["precision"]
recall = global_result["rappel"]

if recall == 100:
    st.success(
        "Toutes les fraudes présentes dans le jeu de référence "
        "ont été détectées."
    )
elif recall >= 80:
    st.info(
        "La majorité des fraudes de référence ont été détectées."
    )
else:
    st.warning(
        "Une partie importante des fraudes de référence "
        "n'a pas été détectée."
    )

if precision < 100:
    st.warning(
        f"La précision globale est de {precision:.2f} %. "
        f"Les {false_positives} faux positifs indiquent "
        "que certaines règles de détection peuvent être affinées."
    )
else:
    st.success(
        "Toutes les détections correspondent aux fraudes de référence."
    )

# Méthode ayant la meilleure précision
best_precision = df.loc[df["Précision (%)"].idxmax()]

st.write(
    f'**Meilleure précision :** {best_precision["Méthode"]} '
    f'({best_precision["Précision (%)"]:.2f} %).'
)

st.divider()


# ==========================================
# 10. METHODOLOGIE
# ==========================================

st.subheader("📝 Méthodologie d'évaluation")

st.markdown(
    """
    Les performances sont calculées par comparaison entre
    les résultats des détecteurs et les fraudes de référence
    enregistrées dans PostgreSQL.

    - **Rappel :** proportion des fraudes de référence détectées.
    - **Précision :** proportion des alertes correspondant à une fraude de référence.
    - **Faux positifs :** alertes incorrectes par rapport à la référence.
    - **Faux négatifs :** fraudes de référence non détectées.
    """
)



