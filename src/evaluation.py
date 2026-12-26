
import json
import subprocess
import sys
from pathlib import Path


# Chemin racine du projet
ROOT = Path(__file__).resolve().parent.parent


def run_fraud_evaluation():
    """
    Exécuter le script d'évaluation des fraudes
    et récupérer les résultats au format JSON.
    """

    script = ROOT / "eval" / "evaluate_fraud.py"

    if not script.exists():
        return {
            "success": False,
            "error": "Le fichier eval/evaluate_fraud.py est introuvable."
        }

    try:
        result = subprocess.run(
            [
                sys.executable,
                str(script),
                "--json"
            ],
            cwd=str(ROOT),
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=180
        )

        if result.returncode != 0:
            return {
                "success": False,
                "error": result.stderr or result.stdout
            }

        # Récupérer la dernière ligne JSON
        lines = result.stdout.strip().splitlines()

        json_line = next(
            (
                line for line in reversed(lines)
                if line.strip().startswith("{")
            ),
            None
        )

        if json_line is None:
            return {
                "success": False,
                "error": "Aucun résultat JSON reçu du script."
            }

        data = json.loads(json_line)

        if not data.get("success"):
            return {
                "success": False,
                "error": data.get("error", "Évaluation échouée.")
            }

        return data

    except subprocess.TimeoutExpired:
        return {
            "success": False,
            "error": "L'évaluation a dépassé 180 secondes."
        }

    except Exception as error:
        return {
            "success": False,
            "error": str(error)
        }
