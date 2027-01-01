"""Orchestration du dialogue. Toute écriture métier attend une confirmation REST."""

import re
from datetime import date, timedelta
from langchain_core.runnables import RunnableLambda
from backend.db import day, norm, connect
from backend.business import prepare
from ai.client import channel
from ai.rag import retrieve
from ai.planner import plan

CATEGORIES = {
    "Ordinateurs": r"ordinateur|portable|\bpc\b|programm|coder|montage|video|laptop",
    "Audio": r"audio|casque|ecouteur",
    "Tablettes": "tablette",
    "Smartphones": "smartphone|telephone",
    "Accessoires": "souris|clavier|accessoire",
}


def category(s):
    return next((k for k, v in CATEGORIES.items() if re.search(v, s)), "")


def advice(p):
    sp = p["specs"]
    if "GPU" in sp:
        plus = f"{sp['RAM']} Go de RAM et {sp['SSD']} Go de SSD"
        minus = (
            "GPU intégré, moins adapté au montage lourd"
            if sp["GPU"] == "intégré"
            else f"Poids de {sp['Poids']} kg"
        )
    elif "Micro" in sp:
        plus = "Micro " + sp["Micro"] + ", format " + sp["Format"]
        minus = (
            "Encombrement standard"
            if sp["Format"] == "standard"
            else "Autonomie non renseignée"
        )
    else:
        plus = " · ".join(f"{k} {v}" for k, v in list(sp.items())[:2])
        minus = {
            "Tablettes": "Clavier non documenté",
            "Accessoires": "Compatibilité à vérifier",
        }.get(p["category"], "Qualité photo non renseignée")
    return dict(**p, strong=plus, limit=minus)


async def run(inp):
    q, u, token, ctx = inp
    s = norm(q).strip()
    found = lambda pat: re.search(pat, s)
    r = dict(text="", sources=[], tools=[], products=[], actions=[])

    def say(t):
        r["text"] = (r["text"] + " " + t).strip()
        return r

    def cite(sec=None):
        p = retrieve(q, sec)
        if p and p not in r["sources"]:
            r["sources"].append(p)
            r["tools"].append(dict(name="Recherche RAG", result=p["section"]))
        return p

    def propose(**kw):
        with connect(True) as db:
            r["actions"].append(prepare(db, u, kw))

    if s in ("non", "non merci", "abandonner", "stop"):
        return say("D’accord, aucune opération effectuée.")
    if found("sold|mois prochain|promotion future|baisse de prix"):
        return say(
            "Cette information est absente du corpus. Contactez le service client pour les futures promotions."
        )
    if s in ("oui", "ok", "confirme", "je confirme"):
        return say(
            "Utilisez le bouton de confirmation du récapitulatif pour valider une opération."
        )
    follow = found("moins cher|plus economique|plus abordable")
    if follow and not ctx.get("search"):
        return say("Quel type de produit recherchez-vous et avec quel budget ?")
    need = ctx.get("search", {}) if follow else {}
    pref = u["prefs"]
    num = found(r"(\d{1,3}(?:[ \u202f\xa0]\d{3})+|\d{3,6})(?:\s*mad|\s*dh|\b)")
    budget = int(re.sub(r"\s", "", num[1])) if num and not found("cmd-") else 0
    info = await plan("analyse", q, u, ctx, budget or pref.get("budget", 0), r)
    cat = need.get("category") or category(s) or info.get("categorie", "")
    oid = found(r"cmd-\d+")
    refs = [x.upper() for x in re.findall(r"\b(?:au|ac|sp|pc|tb)-\d{2}\b", s)]
    cancel = found(r"annul|pas partie")
    returning = found("retourn|renvoy|rendre|retour|rembours")
    order = oid or found(
        r"ma (derniere )?commande|mes commandes|commande precedente|mon colis|dernier achat|derniere commande|mon achat"
    )
    pending = ctx.get("return")
    if pending and found("intact|complet|ouvert|abime|endommage|motif"):
        returning = order = True
    else:
        pending = None
    if (
        returning
        and not order
        and found(r"je veux|je souhaite|mon article|lancer|demander un")
    ):
        return say(
            "Quelle commande, quelle référence et quel motif ? Précisez aussi si l’article est intact ou ouvert et complet."
        )
    if (
        refs
        and not order
        and found("notice|appair|caracteristique|fiche technique")
        and refs[0] in ("PC-01", "AU-02")
    ):
        p = cite("N1" if refs[0] == "PC-01" else "N2")
        return say(p["text"])
    if not order and not refs and not follow:
        sec = None
        if (
            found(r"micro|casque")
            and found(r"reunions? a distance|visioconference|appels? video")
            and found(r"quel|comment|critere")
        ):
            sec = "A1"
        elif found(r"garantie|ecran casse"):
            sec = "G1"
        elif returning:
            sec = "R2" if found("procedure|comment") else "R1"
        elif cancel:
            sec = "C1"
        elif found(r"nettoyer|entretien"):
            sec = "E1"
        elif found(
            "quels criteres|expliqu|signifie|difference|definition|c.est quoi|comment choisir|quoi regarder"
        ):
            sec = (
                "P3"
                if found(r"ram|ssd|memoire")
                else {
                    "Audio": "A1",
                    "Ordinateurs": "P1",
                    "Smartphones": "S1",
                    "Tablettes": "T1",
                }.get(cat)
            )
        elif found("delai.*livraison|livraison.*delai"):
            sec = "L1"
        if (
            sec
            or (not cat and info.get("route") != "historique")
            or info.get("route") == "document"
        ):
            if sec in ("G1", "C1", "R1", "R2", "L1"):
                options = [sec] if sec not in ("R1", "R2") else ["R1", "R2"]
                clauses = [retrieve(q, k) for k in options]
                choice = await plan(
                    "sav",
                    q,
                    u,
                    [(k, p["text"]) for k, p in zip(options, clauses)],
                    budget,
                    r,
                )
                if choice.get("identifiant") in options and not found(
                    "delai|ouvert|combien"
                ):
                    sec = choice["identifiant"]
            p = cite(sec)
            if p:
                return say(p["text"])
            return say(
                "Je ne trouve pas cette information dans le corpus. Précisez le produit ou contactez le service client."
            )
    try:
        async with channel(token) as mc:

            async def search(**filters):
                return await mc.call("rechercher_produits", **filters)

            async def checkout(products, code="", mode="standard"):
                qty = found(r"(?:quantite|qt[eé])\s*[:=]?\s*(-?\d+)")
                amount = int(qty[1]) if qty else 1
                if not 1 <= amount <= 99:
                    raise ValueError("Quantité attendue entre 1 et 99.")
                lines = [dict(ref=p["ref"], qty=amount) for p in products]
                z = await mc.call(
                    "calculer_panier", articles=lines, code=code, mode=mode
                )
                propose(op="création", items=lines, code=code, mode=mode)
                if r["actions"][-1]["quote"] != z:
                    r["actions"].pop()
                    raise ValueError("Le devis a changé. Relancez le calcul.")
                say(
                    f"Total {z['total']} MAD, livraison incluse. Confirmez uniquement si vous souhaitez commander."
                )

            try:
                if order or (info.get("route") == "historique" and not follow):
                    number = oid[0].upper() if oid else (pending or {}).get("oid", "")
                    history = await mc.call("consulter_commandes", numero=number)
                    if not history:
                        return say("Commande introuvable dans votre compte.")
                    if not number and cat:
                        history = [
                            o
                            for o in history
                            if any(x["category"] == cat for x in o["lines"])
                        ]
                        if not history:
                            return say("Aucune commande de cette catégorie.")
                    o = history[0]
                    line = next(
                        (
                            x
                            for x in o["lines"]
                            if (not cat or x["category"] == cat)
                            and (not refs or x["ref"] in refs)
                        ),
                        None,
                    )
                    if not line:
                        return say("Précisez une référence de cette commande.")
                    if (
                        cancel
                        and not number
                        and len(history) > 1
                        and not found("derniere")
                    ):
                        return say(
                            "Quelle commande souhaitez-vous annuler ? Indiquez son numéro CMD."
                        )
                    say(f"{o['id']} · {o['status']} · {o['total']} MAD.")
                    if o["status"] in ("Expédiée", "Validée"):
                        say("Livraison estimée le " + o["eta"] + ".")
                    if o["delivered"]:
                        say("Livrée le " + o["delivered"] + ".")
                    if cancel:
                        cite("C1")
                        if o["status"] != "Validée":
                            cite("R1")
                            return say(
                                "Annulation impossible. Un retour peut être demandé après livraison si les conditions sont réunies."
                            )
                        propose(op="annulation", oid=o["id"], reason=q)
                        say("Annulation possible avant expédition.")
                        if found("equivalent|remplac|samedi"):
                            cite("L1")
                            choices = [
                                x
                                for x in await search(categorie=line["category"])
                                if x["ref"] != line["ref"]
                            ]
                            choices.sort(key=lambda x: abs(x["price"] - line["price"]))
                            if not choices:
                                return say("Aucun équivalent disponible.")
                            sat = date.today() + timedelta(
                                days=(5 - date.today().weekday()) % 7 or 7
                            )
                            if found("avant samedi") and day(1) >= sat.isoformat():
                                return say(
                                    "Aucune livraison estimée avant samedi. Je ne propose pas de nouvelle commande."
                                )
                            r["products"] = [advice(choices[0])]
                            say(
                                "Deux confirmations indépendantes. Le délai express est indicatif."
                            )
                            await checkout(choices[:1], mode="express")
                    elif returning:
                        cite("R1")
                        if not o["eligible"]:
                            return say(
                                "Retour impossible. "
                                + (
                                    "Délai de 14 jours dépassé."
                                    if o["delivered"]
                                    else "La commande doit être livrée."
                                )
                            )
                        if len(o["lines"]) > 1 and not refs and not pending:
                            return say("Quelle référence voulez-vous retourner ?")
                        reason = (pending or {}).get("reason", "") or (
                            "Trop encombrant"
                            if found("compact|encombrant")
                            else "Ne convient pas" if found("convient") else ""
                        )
                        if found(r"motif\s*[:=]"):
                            reason = re.split(r"motif\s*[:=]", q, flags=re.I)[
                                -1
                            ].strip()
                        if found("compact|remplac") and not pending:
                            r["products"] = [
                                advice(p)
                                for p in await search(
                                    categorie=line["category"],
                                    caracteristiques="compact",
                                )
                                if p["ref"] != line["ref"]
                            ][:3]
                            say("Voici les alternatives compactes disponibles.")
                        if found("incomplet|abime|endommage"):
                            return say(
                                "Article exclu du retour standard. Contactez le service client."
                            )
                        state = (
                            "ouvert complet"
                            if found("ouvert") and found("complet")
                            else ("intact" if found("intact") else "")
                        )
                        if not reason or not state:
                            ctx["return"] = dict(
                                oid=o["id"], ref=line["ref"], reason=reason
                            )
                            return say(
                                "Précisez son état (« intact » ou « ouvert complet ») et le motif sous la forme « motif : trop grand »."
                            )
                        ctx.pop("return", None)
                        propose(
                            op="retour",
                            oid=o["id"],
                            ref=(pending or line)["ref"],
                            state=state,
                            reason=reason,
                        )
                        say(
                            "Retour admissible sous réserve du contrôle par le service client."
                        )
                    elif found("meme|rachet|recommande"):
                        ps = await search(mots_cles=line["ref"])
                        r["products"] = [advice(p) for p in ps]
                        say(
                            "Référence disponible."
                            if ps
                            else "Cette référence est en rupture."
                        )
                    else:
                        r["orders"] = history if found("mes commandes") else [o]
                    return r
                code = found(
                    r"\b(campus10|son15|bienvenue|expire)\b|\bcode(?: promo)?\s+([a-z0-9_-]+)"
                )
                promo = (
                    next(x.upper() for x in code.groups() if x)
                    if code
                    else need.get("code", "")
                )
                if found("souris") and found("clavier"):
                    cite("F1")
                    picks = []
                    for term in ("souris", "clavier"):
                        ps = await search(
                            categorie="Accessoires", caracteristiques=term + " sans fil"
                        )
                        if not ps:
                            return say("Aucun article disponible pour " + term)
                        picks.append(ps[0])
                    r["products"] = list(map(advice, picks))
                    await checkout(picks, promo)
                    return r
                use = need.get("use") or (
                    "montage"
                    if found("video|montage")
                    else (
                        "programmation"
                        if found("programm|etudes|coder|developp")
                        else (
                            "teletravail"
                            if found("teletravail")
                            else info.get("usage", "")
                        )
                    )
                )
                if not cat and use:
                    cat = "Audio" if use == "teletravail" else "Ordinateurs"
                if not use and cat == "Ordinateurs":
                    use = (
                        "programmation"
                        if "programm" in norm(pref.get("usage", ""))
                        else ""
                    )
                sec = {"montage": "P2", "programmation": "P1", "teletravail": "A1"}.get(
                    use
                )
                if sec:
                    cite(sec)
                brand = next(
                    (
                        b
                        for b in ["Aster", "Oria", "Noma", "Vela", "Kora"]
                        if norm(b) in s
                    ),
                    need.get("brand", ""),
                )
                ceiling = (
                    need.get("next")
                    if follow
                    else (budget or info.get("plafond") or pref.get("budget") or 0)
                )
                if budget and found("moins de|sous "):
                    ceiling = budget - 1
                feat = need.get("features") or " ".join(
                    x
                    for x in ["compact", "sans fil", "5g", "clavier", "souris"]
                    if x in s
                )
                if refs:
                    ps = []
                    for ref in refs[:3]:
                        ps.extend(await search(mots_cles=ref))
                else:
                    ps = await search(
                        categorie=cat,
                        budget=ceiling,
                        marque=brand,
                        caracteristiques=feat,
                    )
                if use == "montage":
                    ps = [
                        p
                        for p in ps
                        if p["specs"].get("GPU") == "dédié"
                        and p["specs"]["RAM"] >= 16
                        and p["specs"]["SSD"] >= 1024
                    ]
                if use == "programmation":
                    ps = [
                        p
                        for p in ps
                        if p["specs"].get("RAM", 0) >= 16
                        and p["specs"].get("SSD", 0) >= 512
                        and p["specs"].get("Poids", 9) <= 1.5
                    ]
                if use == "teletravail":
                    ps = [p for p in ps if p["specs"].get("Micro") == "directionnel"]
                if not ps:
                    return say(
                        "Aucun modèle en stock ne correspond à ces critères. Souhaitez-vous ajuster le budget ?"
                    )
                if not refs:
                    ps.sort(
                        key=lambda p: (
                            p["brand"].lower() != pref.get("brand", "").lower(),
                            -p["price"] if ceiling else p["price"],
                        )
                    )
                    if not ceiling and not follow and len(ps) > 2 and not use:
                        ps[:3] = ps[:3][::-1]
                sel = ps[:3]
                choice = await plan("conseil", q, u, sel, ceiling, r)
                sel.sort(key=lambda p: p["ref"] != choice.get("identifiant"))
                ctx["search"] = dict(
                    category=cat or sel[0]["category"],
                    use=use,
                    brand=brand,
                    features=feat,
                    next=sel[0]["price"] - 1,
                    code=promo,
                )
                r["products"] = list(map(advice, sel))
                say(
                    f"Je propose {sel[0]['name']} pour ces caractéristiques : {r['products'][0]['strong']}."
                )
                if promo or found("panier|command|achete|total|devis"):
                    await checkout(
                        sel[:1], promo, "express" if "express" in s else "standard"
                    )
                return r
            finally:
                r["tools"].extend(mc.trace)
    except (ValueError, RuntimeError) as e:
        return say(str(e))


agent = RunnableLambda(run)
