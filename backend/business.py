"""Règles métier communes à REST et MCP. Tous les montants sont en MAD entiers."""

from backend.db import check, day, rows, one, log, norm
import json, secrets, time
from datetime import date
from decimal import Decimal, ROUND_HALF_UP


def catalogue(
    db, keywords="", category="", budget=0, brand="", features="", available=False
):
    out = []
    for p in rows(db, "SELECT * FROM products JOIN stocks USING(ref) ORDER BY price"):
        if available and not p["qty"] or budget and p["price"] > budget:
            continue
        if (
            brand
            and norm(brand) != norm(p["brand"])
            or category
            and category != p["category"]
        ):
            continue
        if not all(
            w in norm(" ".join(map(str, p.values()))) for w in norm(keywords).split()
        ):
            continue
        if not all(w in norm(p["specs"]) for w in norm(features).split()):
            continue
        p["specs"] = json.loads(p["specs"])
        out.append(p)
    return out


def cart(db, uid):
    return rows(db, "SELECT ref,qty FROM carts WHERE uid=? ORDER BY ref", uid)


def quote(db, items, code="", mode="standard"):
    check(mode in ("standard", "express"), "Mode de livraison inconnu.")
    check(0 < len(items) <= 50, "Le panier doit contenir de 1 à 50 lignes.")
    lines = []
    for line in items:
        ref, qty = line["ref"], line["qty"]
        check(type(qty) == int and 1 <= qty <= 99, "Quantité attendue entre 1 et 99.")
        check(not any(x["ref"] == ref for x in lines), "Référence en double.")
        p = one(
            db,
            "SELECT price,name,qty FROM products JOIN stocks USING(ref) WHERE ref=?",
            ref,
        )
        check(p, "Produit introuvable.")
        check(p["qty"] >= qty, f"Stock insuffisant pour {ref} ({p['qty']} disponible).")
        lines.append(dict(ref=ref, qty=qty, name=p["name"], price=p["price"]))
    subtotal = sum(x["price"] * x["qty"] for x in lines)
    code = code.upper().strip()
    rate = 0
    if code:
        promo = one(db, "SELECT * FROM promos WHERE code=?", code)
        check(promo, "Code promotionnel inconnu.")
        check(promo["until"] >= day(), "Code promotionnel expiré.")
        rate = promo["percent"]
    discount = int(
        (Decimal(subtotal * rate) / 100).quantize(Decimal(1), rounding=ROUND_HALF_UP)
    )
    fee, delay = (60, 2) if mode == "standard" else (100, 1)
    return dict(
        lines=lines,
        subtotal=subtotal,
        discount=discount,
        code=code,
        shipping=fee,
        mode=mode,
        total=subtotal - discount + fee,
        eta=day(delay),
    )


def orders(db, uid, oid="", status="", since="", until=""):
    data = rows(
        db,
        """SELECT o.*,mode,eta,delivered FROM orders o JOIN deliveries d ON d.oid=o.id
        WHERE uid=? AND (?='' OR id=?) AND (?='' OR status=?) AND (?='' OR created>=?) AND (?='' OR created<=?)
        ORDER BY created DESC,o.rowid DESC""",
        uid,
        oid,
        oid,
        status,
        status,
        since,
        since,
        until,
        until,
    )
    for o in data:
        o["lines"] = rows(
            db,
            "SELECT l.*,name,category FROM lines l JOIN products USING(ref) WHERE oid=?",
            o["id"],
        )
        o["returns"] = rows(db, "SELECT * FROM returns WHERE oid=?", o["id"])
        o["eligible"] = o["status"] == "Livrée" and day(-14) <= o["delivered"] <= day()
    return data


def validate(db, u, a):
    op = a["op"]
    uid = u["id"]
    if op == "produit":
        check(u["role"] == "catalogue", "Accès catalogue requis.")
        p = one(
            db,
            "SELECT price,qty,name,specs FROM products JOIN stocks USING(ref) WHERE ref=?",
            a["ref"],
        )
        check(p, "Référence inconnue.")
        check(
            0 < a["price"] <= 999999 and 0 <= a["qty"] <= 100000,
            "Prix ou stock hors limites.",
        )
        check(
            a.get("name", "").strip()
            and a.get("specs")
            and all(isinstance(v, (str, int, float)) for v in a["specs"].values()),
            "Vérifiez le nom et les caractéristiques.",
        )
        old = json.loads(p["specs"])
        check(
            old.keys() == a["specs"].keys(),
            "Conservez toutes les caractéristiques de la fiche.",
        )
        for k, v in a["specs"].items():
            check(
                (
                    isinstance(old[k], str)
                    and isinstance(v, str)
                    and 0 < len(v.strip()) <= 100
                )
                or (
                    not isinstance(old[k], str)
                    and isinstance(v, (int, float))
                    and 0 < v <= 1000000
                ),
                "Valeur incorrecte pour " + k,
            )
        return dict(a, previous=p)
    check(u["role"] == "client", "Compte client requis.")
    if op == "création":
        return dict(
            a, quote=quote(db, a["items"], a.get("code", ""), a.get("mode", "standard"))
        )
    check(op in ("annulation", "retour"), "Action inconnue.")
    data = orders(db, uid, a["oid"])
    check(a["oid"] and data, "Commande introuvable dans votre compte.")
    o = data[0]
    amount = o["total"]
    if op == "annulation":
        check(
            o["status"] == "Validée",
            "Annulation impossible après expédition ou clôture. Après livraison, consultez la politique de retour.",
        )
    else:
        check(o["status"] == "Livrée", "Seule une commande livrée peut être retournée.")
        check(o["eligible"], "Le délai de retour de 14 jours est dépassé.")
        line = next((x for x in o["lines"] if x["ref"] == a["ref"]), None)
        check(line, "Cet article ne figure pas dans cette commande.")
        check(
            not any(x["ref"] == a["ref"] for x in o["returns"]),
            "Un retour existe déjà pour cet article.",
        )
        check(
            a["state"] in ("intact", "ouvert complet"),
            "Article incomplet ou endommagé. Contactez le service client.",
        )
        check(a["reason"].strip(), "Indiquez le motif du retour.")
        amount = round(
            line["price"]
            * line["qty"]
            * (o["subtotal"] - o["discount"])
            / o["subtotal"]
        )
    return dict(a, amount=amount)


def prepare(db, u, a):
    """Aucun effet métier avant restitution explicite du jeton, lié au compte."""
    a = validate(db, u, a)
    token = secrets.token_urlsafe(24)
    db.execute("DELETE FROM proposals WHERE expires<=?", (time.time(),))
    db.execute(
        "INSERT INTO proposals VALUES(?,?,?,?)",
        (token, u["id"], json.dumps(a), time.time() + 900),
    )
    return dict(id=token, **a)


def perform(db, u, token):
    # L'appelant ouvre BEGIN IMMEDIATE avant lecture, y compris lors de deux validations concurrentes.
    r = one(
        db,
        "SELECT payload FROM proposals WHERE id=? AND uid=? AND expires>?",
        token,
        u["id"],
        time.time(),
    )
    check(r, "Confirmation expirée ou déjà utilisée.")
    a = json.loads(r["payload"])
    check(
        a == validate(db, u, a),
        "Le devis ou le stock a changé. Préparez une nouvelle confirmation.",
    )
    db.execute("DELETE FROM proposals WHERE id=?", (token,))
    op = a["op"]
    oid = a.get("oid", "")
    if op == "création":
        oid = "CMD-" + str(
            db.execute(
                "SELECT max(cast(substr(id,5) AS INTEGER))+1 FROM orders"
            ).fetchone()[0]
        )
        q = a["quote"]
        db.execute(
            "INSERT INTO orders VALUES(?,?,?,?,?,?,?,?,?)",
            (
                oid,
                u["id"],
                "Validée",
                day(),
                q["subtotal"],
                q["discount"],
                q["shipping"],
                q["total"],
                q["code"],
            ),
        )
        db.execute(
            "INSERT INTO deliveries VALUES(?,?,?,NULL)", (oid, q["mode"], q["eta"])
        )
        for line in q["lines"]:
            db.execute(
                "INSERT INTO lines VALUES(?,?,?,?)",
                (oid, line["ref"], line["qty"], line["price"]),
            )
            db.execute(
                "UPDATE stocks SET qty=qty-? WHERE ref=?", (line["qty"], line["ref"])
            )
        if a.get("from_cart") and cart(db, u["id"]) == a["items"]:
            db.execute("DELETE FROM carts WHERE uid=?", (u["id"],))
        status, amount = "Validée", q["total"]
    elif op == "annulation":
        db.execute("UPDATE orders SET status='Annulée' WHERE id=?", (oid,))
        for line in rows(db, "SELECT * FROM lines WHERE oid=?", oid):
            db.execute(
                "UPDATE stocks SET qty=qty+? WHERE ref=?", (line["qty"], line["ref"])
            )
        status, amount = "Annulée", a["amount"]
    elif op == "retour":
        db.execute(
            "INSERT INTO returns(oid,ref,reason,state,created) VALUES(?,?,?,?,?)",
            (oid, a["ref"], a["reason"], a["state"], day()),
        )
        status, amount = "Retour en attente", a["amount"]
    else:
        db.execute(
            "UPDATE products SET name=?,price=?,specs=? WHERE ref=?",
            (
                a["name"].strip(),
                a["price"],
                json.dumps(a["specs"], ensure_ascii=False),
                a["ref"],
            ),
        )
        db.execute("UPDATE stocks SET qty=? WHERE ref=?", (a["qty"], a["ref"]))
        oid, status, amount = a["ref"], "Produit mis à jour", a["price"]
    result = dict(operation=token[:10], id=oid, status=status, amount=amount)
    log(db, u["id"], "enregistrer_operation", result)
    return result
