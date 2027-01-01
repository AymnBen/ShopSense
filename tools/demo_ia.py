"""Démonstration isolée avec la vraie API et MCP, sans clé ni compte personnel."""

import os
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

from fastapi.testclient import TestClient


def main():
    root = Path(__file__).resolve().parents[1]
    sys.path.insert(0, str(root))
    with TemporaryDirectory(prefix="shopsense-") as folder:
        os.environ.update(
            SHOP_DATA=folder,
            LLM_MODEL="",
            LANGSMITH_TRACING="false",
            LANGCHAIN_TRACING_V2="false",
        )
        from backend.main import app

        with TestClient(app) as api:

            def post(path, **payload):
                response = api.post("/api/" + path, json=payload)
                response.raise_for_status()
                return response.json()

            token = post("login", email="sara@shop.test", password="DemoShop!27")[
                "token"
            ]
            api.headers["Authorization"] = "Bearer " + token

            def ask(question, thread=""):
                answer = post("chat", question=question, thread=thread)
                print("\n>", question, "\n", answer["text"])
                for source in answer["sources"]:
                    print("  Source", source["name"], "/", source["section"])
                for product in answer["products"]:
                    print(" ", product["ref"], product["name"], product["price"], "MAD")
                for tool in answer["tools"]:
                    print(" ", tool["name"], "-", tool["result"])
                return answer

            ask("Quel est le délai pour retourner un article déjà ouvert ?")
            first = ask("Montre-moi les smartphones en stock à moins de 3 000 MAD.")
            ask("Et en moins cher ?", first["thread"])
            ask("Ce modèle sera-t-il soldé le mois prochain ?")
            proposal = ask(
                "Je cherche un portable pour programmer, léger, à moins de 8 000 MAD, avec mon code CAMPUS10."
            )
            if (
                not proposal["actions"]
                or proposal["actions"][0]["quote"]["total"] != 6540
            ):
                raise SystemExit(
                    "Devis inattendu. Vérifiez le catalogue et le serveur MCP."
                )
            ask("non", proposal["thread"])
            post("logout")
            print("\nDémonstration terminée. Aucune commande validée.")


if __name__ == "__main__":
    main()
