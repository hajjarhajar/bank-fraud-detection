
import streamlit as st


def apply_style():
    """Style global de la plateforme Bank Fraud Detection."""

    st.markdown(
        """
        <style>

        /* Fond général */
        .stApp {
            background-color: #F5F7FA;
            color: #172B4D;
        }

        /* Zone principale */
        .block-container {
            padding-top: 2rem;
            padding-bottom: 3rem;
            max-width: 1200px;
        }

        /* Titres */
        h1 {
            color: #123047 !important;
            font-weight: 750 !important;
            letter-spacing: -0.8px;
        }

        h2, h3 {
            color: #176B87 !important;
            font-weight: 650 !important;
        }

        /* Textes */
        p, label, li {
            color: #354B60;
        }

        /* Cartes des indicateurs */
        [data-testid="stMetric"] {
            background-color: #FFFFFF;
            padding: 20px;
            border-radius: 12px;
            border: 1px solid #E4EAF0;
            box-shadow: 0 2px 8px rgba(20, 50, 70, 0.04);
        }

        /* Valeurs des indicateurs */
        [data-testid="stMetricValue"] {
            color: #123047 !important;
        }

        /* Boutons : bleu pétrole et texte blanc */
        .stButton > button {
            background-color: #176B87 !important;
            color: #FFFFFF !important;
            border: 1px solid #176B87 !important;
            border-radius: 8px;
            padding: 0.6rem 1.2rem;
            font-weight: 700 !important;
        }

        .stButton > button p,
        .stButton > button span,
        .stButton > button div {
            color: #FFFFFF !important;
        }

        .stButton > button:hover {
            background-color: #104F65 !important;
            color: #FFFFFF !important;
            border-color: #104F65 !important;
        }

        .stButton > button:focus {
            color: #FFFFFF !important;
            box-shadow: 0 0 0 2px #8BC5D5 !important;
        }

        /* Barre latérale */
        [data-testid="stSidebar"] {
            background-color: #FFFFFF;
            border-right: 1px solid #E4EAF0;
        }

        /* Tableaux */
        [data-testid="stDataFrame"] {
            border: 1px solid #E4EAF0;
            border-radius: 10px;
        }

        /* Séparateurs */
        hr {
            border-color: #DCE5EC;
        }

        </style>
        """,
        unsafe_allow_html=True
    )
