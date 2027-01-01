"""Le LLM propose une intention ou une sélection. Les faits sont rendus par le serveur."""

import os
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.runnables import RunnableLambda
from pydantic import BaseModel, Field
from typing import Literal
from backend.db import day


class Besoin(BaseModel):
    """Proposer une lecture. Les écritures sont exclues de cet outil."""

    route: Literal["catalogue", "historique", "document"]
    categorie: Literal[
        "", "Ordinateurs", "Smartphones", "Audio", "Tablettes", "Accessoires"
    ] = ""
    usage: Literal["", "montage", "programmation", "teletravail"] = ""
    plafond: int = Field(default=0, ge=0, le=1000000)


class Choix(BaseModel):
    """Choisir une référence déjà proposée ou une section documentaire existante."""

    identifiant: str


base = "Date {date}. Préférences {prefs}. Budget MAD {budget}. Ne crée aucun fait. Réponds uniquement par appel de l’outil. "
prompts = {
    "analyse": ChatPromptTemplate.from_messages(
        [
            (
                "system",
                base
                + "Identifie le besoin, le type de lecture et les contraintes. Contexte {data}",
            ),
            ("human", "{question}"),
        ]
    ),
    "conseil": ChatPromptTemplate.from_messages(
        [
            (
                "system",
                base
                + "Sélectionne la référence qui répond le mieux au besoin en t’appuyant sur les caractéristiques. L’application justifiera le choix avec ces faits. Candidats {data}",
            ),
            ("human", "{question}"),
        ]
    ),
    "sav": ChatPromptTemplate.from_messages(
        [
            (
                "system",
                base
                + "Choisis le code de la clause qui répond le plus directement à la question après-vente. Clauses autorisées {data}",
            ),
            ("human", "{question}"),
        ]
    ),
}


async def plan(stage, q, u, data, budget, result):
    if not os.getenv("LLM_MODEL"):
        return {}
    try:
        from langchain_openai import ChatOpenAI

        model = ChatOpenAI(
            model=os.environ["LLM_MODEL"],
            base_url=os.getenv("LLM_BASE_URL") or "http://127.0.0.1:11434/v1",
            api_key=os.getenv("LLM_API_KEY") or "local",
            timeout=18,
            max_retries=0,
            temperature=0,
        )
        schema = Besoin if stage == "analyse" else Choix

        def parse(msg):
            call = msg.tool_calls[0]
            if call["name"] != schema.__name__:
                raise ValueError()
            return schema.model_validate(call["args"]).model_dump()

        chain = (
            prompts[stage]
            | model.bind_tools([schema], tool_choice="required")
            | RunnableLambda(parse)
        )
        data = await chain.ainvoke(
            dict(date=day(), prefs=u["prefs"], budget=budget, data=data, question=q)
        )
        result["tools"].append(
            dict(name="LangChain · " + stage, result="Appel structuré validé")
        )
        return data
    except Exception:
        result["tools"].append(
            dict(
                name="LangChain · " + stage,
                result="Modèle indisponible ou appel invalide, règles locales utilisées",
            )
        )
        return {}
