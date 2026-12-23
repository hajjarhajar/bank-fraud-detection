# Détection hybride de fraude bancaire

Projet de démonstration local combinant PostgreSQL 16 pour les données
transactionnelles et Neo4j 5 pour l'analyse des relations entre comptes,
appareils, adresses IP et virements.

## Architecture

- PostgreSQL : base `bank_fraud_db`, schéma `core`; fonction atomique
  `core.sp_effectuer_virement`; vérité terrain dans `core.fraude_ground_truth`.
- Neo4j : base `neo4j`, labels `Client`, `Compte`, `Appareil`, `IP`; relations
  `POSSEDE`, `VIRE`, `UTILISE_APPAREIL`, `UTILISE_IP`.
- `etl/generate_data.py` : fabrique 5 000 clients et 100 000 virements valides,
  puis étiquette des exemples de trois scénarios de fraude.
- `etl/sync_neo4j.py` : synchronise le modèle avec des lots idempotents `UNWIND`.
- `cypher/fraud_queries.cypher` et `eval/evaluate_fraud.py` : détectent les
  motifs graphe et calculent rappel et précision à partir de la vérité terrain.

## Prérequis et démarrage

Docker Compose et Python 3.10+ sont nécessaires. Depuis la racine du projet :

```powershell
Copy-Item .env.example .env
docker compose up -d
docker compose ps
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

Le premier démarrage initialise le schéma PostgreSQL à partir de
`sql/01_schema_and_proc.sql`. Les ports publiés sont PostgreSQL `5432`,
Neo4j Bolt `7687` et Neo4j Browser `7474`. Les valeurs par défaut respectent
le contrat du projet; adaptez `.env` si ces ports sont déjà utilisés.
L'initialisation SQL du conteneur ne se relance pas sur un volume déjà créé.
Pour appliquer manuellement le schéma dans ce cas :

```powershell
Get-Content .\sql\01_schema_and_proc.sql | docker compose exec -T postgres psql -U bank_user -d bank_fraud_db
```

Neo4j Browser : <http://localhost:7474> (identifiants `neo4j` /
`bank_password` par défaut).

## Générer, synchroniser et évaluer

```powershell
python .\etl\generate_data.py
python .\etl\sync_neo4j.py
python .\eval\evaluate_fraud.py
```

Le générateur refuse de travailler si les tables du projet contiennent déjà des
données; il ne supprime ni ne remplace jamais silencieusement les données.
Utilisez une base de démonstration vide pour une nouvelle génération. Les
transactions sont exécutées via `core.sp_effectuer_virement`; les dates de
transaction planifiées sont ensuite appliquées dans la même transaction SQL
pour rendre les chaînes rapides reproductibles. Les appels sont commités par
lots de 1 000 pour limiter les verrous consultatifs simultanés. Si une panne
interrompt la génération après ces commits, utilisez une nouvelle base de
démonstration vide avant de recommencer. Les soldes calculés sont vérifiés
avant l'affichage du bilan.

## Fonction de virement et concurrence

La fonction prend un verrou consultatif par référence pour rendre les appels
concurrents idempotents, puis verrouille les deux comptes dans l'ordre UUID
croissant avec `SELECT ... FOR UPDATE`. Les contrôles et les modifications de
solde sont atomiques dans la transaction PostgreSQL appelante. Un montant
positif, deux comptes existants, un solde suffisant et une référence non vide
sont requis. Une référence déjà traitée renvoie le même identifiant de virement
sans débiter à nouveau.

Le fichier `sql/02_test_concurrency.sql` documente les tests manuels à deux
sessions pour la double dépense et les virements croisés, ainsi que les
vérifications de solde.

## Détecteurs et métriques

Les requêtes Cypher sont séparées par un en-tête `// query:` et utilisent des
bornes de temps et des limites de résultats. L'évaluateur compare les IDs de
comptes ou de virements détectés aux IDs étiquetés pour le même scénario :

- **Rappel** = vrais positifs / nombre d'éléments de vérité terrain.
- **Précision** = vrais positifs / nombre d'éléments détectés.

La fenêtre d'évaluation est de 180 jours; les chaînes rapides acceptent au plus
30 secondes entre deux virements consécutifs. Les limites de chemins réduisent
le coût des motifs cycliques et des chaînes.

## Arrêt des services

```powershell
docker compose down
```

Les données persistent dans les volumes Docker. `docker compose down -v`
supprime les volumes PostgreSQL et Neo4j associés à ce projet.
