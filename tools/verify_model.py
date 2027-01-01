"""Test réel du contrat de tool calling. Aucune donnée client transmise."""

import asyncio, os, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from ai.planner import plan


async def main():
    if not os.getenv("LLM_MODEL"):
        raise SystemExit("Configurez LLM_MODEL dans .env pour exécuter ce contrôle.")
    trace = {"tools": []}
    u = {"prefs": {}}
    tasks = [
        ("analyse", "Je cherche un ordinateur pour coder.", {}, "route", "catalogue"),
        (
            "conseil",
            "Choisis la seule référence disponible.",
            [{"ref": "PC-01", "stock": 3}],
            "identifiant",
            "PC-01",
        ),
        (
            "sav",
            "Quelle clause parle du délai de retour ?",
            [("R1", "Retour dans les 14 jours")],
            "identifiant",
            "R1",
        ),
    ]
    for stage, q, data, key, want in tasks:
        result = await plan(stage, q, u, data, 8000, trace)
        print(stage, trace["tools"][-1]["result"], result)
        if result.get(key) != want:
            raise SystemExit(
                "Échec du contrôle. Vérifiez le modèle, l’URL et la prise en charge des appels d’outils."
            )
    print("Trois appels typés vérifiés.")


if __name__ == "__main__":
    asyncio.run(main())
