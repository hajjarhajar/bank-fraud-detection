
import os
import psycopg
from neo4j import GraphDatabase
from dotenv import load_dotenv

# Charger les paramètres du fichier .env
load_dotenv()


# ==========================================
# 1. CONNEXION POSTGRESQL
# ==========================================

def get_postgres_connection():
    """Créer une connexion à PostgreSQL."""

    return psycopg.connect(
        
        host=os.getenv("DB_HOST", "localhost"),
        port=os.getenv("DB_PORT", "5433"),
        dbname=os.getenv("DB_NAME"),
        user=os.getenv("DB_USER"),
        password=os.getenv("DB_PASSWORD")

    )


def check_postgres():
    """Vérifier la connexion PostgreSQL."""

    try:
        with get_postgres_connection() as conn:
            with conn.cursor() as cursor:
                cursor.execute("SELECT 1;")
                cursor.fetchone()

        return {
            "connected": True,
            "message": "PostgreSQL connecté"
        }

    except Exception as error:
        return {
            "connected": False,
            "message": str(error)
        }


# ==========================================
# 2. CONNEXION NEO4J
# ==========================================

def get_neo4j_driver():
    """Créer un pilote de connexion Neo4j."""

    uri = os.getenv("NEO4J_URI", "bolt://localhost:7687")
    user = os.getenv("NEO4J_USER", "neo4j")
    password = os.getenv("NEO4J_PASSWORD", "")

    return GraphDatabase.driver(
        uri,
        auth=(user, password)
    )


def check_neo4j():
    """Vérifier la connexion Neo4j."""

    driver = None

    try:
        driver = get_neo4j_driver()

        with driver.session() as session:
            session.run("RETURN 1").single()

        return {
            "connected": True,
            "message": "Neo4j connecté"
        }

    except Exception as error:
        return {
            "connected": False,
            "message": str(error)
        }

    finally:
        if driver:
            driver.close()


# ==========================================
# 3. STATISTIQUES POSTGRESQL
# ==========================================

def get_postgres_stats():
    """Récupérer les statistiques de la banque."""

    queries = {
        "clients": "SELECT COUNT(*) FROM core.clients;",
        "comptes": "SELECT COUNT(*) FROM core.comptes;",
        "virements": "SELECT COUNT(*) FROM core.virements;",
        "fraudes": "SELECT COUNT(*) FROM core.fraude_ground_truth;"
    }

    stats = {}

    try:
        with get_postgres_connection() as conn:
            with conn.cursor() as cursor:

                for name, query in queries.items():
                    cursor.execute(query)
                    stats[name] = cursor.fetchone()[0]

        return {
            "success": True,
            "data": stats
        }

    except Exception as error:
        return {
            "success": False,
            "message": str(error)
        }


# ==========================================
# 4. STATISTIQUES NEO4J
# ==========================================

def get_neo4j_stats():
    """Récupérer le nombre de nœuds et relations."""

    driver = None

    try:
        driver = get_neo4j_driver()

        with driver.session() as session:

            nodes = session.run(
                "MATCH (n) RETURN count(n) AS total"
            ).single()["total"]

            relationships = session.run(
                "MATCH ()-[r]->() RETURN count(r) AS total"
            ).single()["total"]

        return {
            "success": True,
            "nodes": nodes,
            "relationships": relationships
        }

    except Exception as error:
        return {
            "success": False,
            "message": str(error)
        }

    finally:
        if driver:
            driver.close()
