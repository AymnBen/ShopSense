"""Processus stdio privé. La session est injectée par FastAPI hors des arguments des outils."""

import os
from typing import Annotated
from pydantic import BaseModel, Field
from mcp.server.fastmcp import FastMCP
from backend.db import connect, identity, check, log
from backend.business import catalogue, orders, quote, perform

mcp = FastMCP("ShopSense")
TOKEN = os.environ.pop("SHOP_SESSION", "")


def invoke(name, fn):
    try:
        with connect(True) as db:
            user = identity(db, TOKEN)
            check(user["role"] == "client", "Outil réservé au client.")
            result = fn(db, user)
            log(
                db,
                user["id"],
                "MCP · " + name,
                f"{len(result)} résultat(s)" if type(result) == list else str(result),
            )
            return {"data": result}
    except (ValueError, PermissionError) as e:
        return {"error": str(e)}


@mcp.tool()
def rechercher_produits(
    mots_cles: str = "",
    categorie: str = "",
    budget: Annotated[int, Field(ge=0)] = 0,
    marque: str = "",
    caracteristiques: str = "",
    disponible: bool = True,
) -> dict:
    """Catalogue. mots_cles: texte ou référence, categorie: libellé exact, budget: plafond MAD (0 libre), marque: nom, caracteristiques: termes requis, disponible: stock positif."""
    return invoke(
        "rechercher_produits",
        lambda db, u: catalogue(
            db, mots_cles, categorie, budget, marque, caracteristiques, disponible
        ),
    )


@mcp.tool()
def consulter_commandes(
    numero: str = "", statut: str = "", debut: str = "", fin: str = ""
) -> dict:
    """Commandes du compte actif. Filtres facultatifs: numero CMD-…, statut et période inclusive debut/fin AAAA-MM-JJ."""
    from datetime import date

    for d in (debut, fin):
        if d:
            date.fromisoformat(d)
    return invoke(
        "consulter_commandes",
        lambda db, u: orders(db, u["id"], numero, statut, debut, fin),
    )


class Ligne(BaseModel):
    ref: str
    qty: int = Field(strict=True, ge=1, le=99)


@mcp.tool()
def calculer_panier(
    articles: list[Ligne], code: str = "", mode: str = "standard"
) -> dict:
    """articles: liste ref et qty. code: remise éventuelle. mode: standard ou express. Recalcule les prix en base."""
    return invoke(
        "calculer_panier",
        lambda db, u: quote(db, [x.model_dump() for x in articles], code, mode),
    )


@mcp.tool()
def enregistrer_operation(confirmation: str) -> dict:
    """Exécute le devis confirmé (création, annulation, retour). confirmation: identifiant opaque, lié à la session utilisateur et au contenu, à usage unique."""
    return invoke("enregistrer_operation", lambda db, u: perform(db, u, confirmation))


if __name__ == "__main__":
    mcp.run(transport="stdio")
