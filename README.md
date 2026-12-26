# 🏦 Bank Fraud Detection

Plateforme de détection et d'analyse des fraudes bancaires développée avec Python, PostgreSQL, Neo4j et Streamlit.

## Présentation

Ce projet académique combine une base de données relationnelle et une base de données orientée graphe afin d'identifier des comportements bancaires suspects.

- **PostgreSQL** : stockage des clients, comptes et virements.
- **Neo4j** : analyse des relations entre clients, comptes, appareils et adresses IP.
- **Python** : génération des données, synchronisation et détection.
- **Streamlit** : interface interactive d'analyse.

## Méthodes de détection

Trois scénarios sont étudiés :

1. Chaînes rapides de virements.
2. Cycles de blanchiment.
3. Comptes mules partageant des appareils ou des adresses IP.

## Résultats de l'évaluation

Évaluation réalisée sur un jeu de données synthétique :

| Indicateur | Résultat |
|---|---:|
| Fraudes de référence | 429 |
| Rappel global | 100 % |
| Précision globale | 77,02 % |
| Faux positifs | 128 |
| Faux négatifs | 0 |

## Installation et lancement

**Prérequis :** Python 3.10+, Docker Desktop.

```powershell
git clone https://github.com/hajjarhajar/bank-fraud-detection.git
cd bank-fraud-detection

python -m venv .venv
.\.venv\Scripts\Activate.ps1

pip install -r requirements.txt
```

Configurer les variables de connexion dans un fichier `.env` local, puis lancer :

```powershell
docker compose up -d
streamlit run app.py
```

## Interface

L'application propose :
- Un tableau de bord global.
- Une page de détection des fraudes.
- Une page d'analyse des performances.
- Une présentation de l'architecture technique.

---

**Projet académique — Bank Fraud Detection**

Technologies : Python · PostgreSQL · Neo4j · Docker · Streamlit

GitHub : https://github.com/hajjarhajar/bank-fraud-detection

*Les résultats présentés sont obtenus sur des données synthétiques et ne représentent pas des performances garanties sur des données bancaires réelles.*