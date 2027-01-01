from contextlib import asynccontextmanager
import hashlib, hmac, json, secrets, time, sqlite3
from typing import Literal
from datetime import date
from fastapi import FastAPI, Depends, HTTPException, UploadFile, Form, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse, FileResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from backend.db import (
    ROOT,
    connect,
    check,
    day,
    rows,
    one,
    identity,
    init,
    password,
    log,
)
from backend.business import catalogue, cart, orders, quote, prepare, perform
from backend.mcp_client import channel

# Ces composants seront ajoutés séparément par les deux autres membres.
# Une erreur à l'intérieur d'un module installé doit rester visible.
HAS_AI = (ROOT / "ai/agent.py").is_file() and (ROOT / "ai/rag.py").is_file()
if HAS_AI:
    from ai.agent import agent
    from ai.rag import rebuild


def require_ai():
    if not HAS_AI:
        raise HTTPException(503, "Le module IA et RAG n’est pas encore installé.")


@asynccontextmanager
async def lifespan(app):
    init()
    if HAS_AI:
        rebuild()
    yield


app = FastAPI(title="ShopSense · API", version="3.0", lifespan=lifespan)


@app.exception_handler(Exception)
async def unexpected(req, e):
    return JSONResponse(
        {"detail": "Erreur interne. Consultez les journaux locaux."}, 500
    )


async def known(req, e):
    code = (
        401
        if isinstance(e, PermissionError)
        else 503 if isinstance(e, RuntimeError) else 400
    )
    msg = (
        "Valeurs invalides. Vérifiez les champs et les quantités."
        if isinstance(e, RequestValidationError)
        else (
            "Donnée en double ou non valide."
            if isinstance(e, sqlite3.IntegrityError)
            else str(e)
        )
    )
    return JSONResponse({"detail": msg}, code)


for cls in (
    RequestValidationError,
    ValueError,
    PermissionError,
    RuntimeError,
    sqlite3.IntegrityError,
):
    app.add_exception_handler(cls, known)


bearer = HTTPBearer(
    auto_error=False,
    scheme_name="ShopSense",
    description=(
        "Exécutez POST /api/login puis collez uniquement la valeur de token, "
        "sans guillemets et sans le mot Bearer."
    ),
)


def auth(
    request: Request,
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer),
):
    if not credentials:
        raise HTTPException(
            status_code=401,
            detail="Jeton absent ou mal formaté. Dans Swagger, utilisez Authorize.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    token = credentials.credentials.strip()
    if not token or any(ch.isspace() for ch in token):
        raise HTTPException(
            status_code=401,
            detail="Dans Authorize, collez uniquement le jeton, sans préfixe Bearer.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    with connect() as db:
        try:
            user = identity(db, token)
        except PermissionError as exc:
            raise HTTPException(
                status_code=401,
                detail="Jeton invalide, révoqué ou expiré. Reconnectez-vous.",
                headers={"WWW-Authenticate": "Bearer"},
            ) from exc
    request.state.token = token
    return user


def role(name):
    def dependency(u=Depends(auth)):
        if u["role"] != name:
            raise HTTPException(403, "Droits insuffisants.")
        return u

    return Depends(dependency)


client, manager, service = map(role, ["client", "catalogue", "service"])


class Login(BaseModel):
    email: str
    password: str = Field(max_length=128)


@app.post("/api/login")
def login(a: Login):
    with connect() as db:
        u = one(
            db,
            "SELECT * FROM users WHERE email=? AND active=1",
            a.email.strip().lower(),
        )
        if not u or not hmac.compare_digest(
            password(a.password, u["password"].split(":")[0]), u["password"]
        ):
            raise PermissionError("Identifiants incorrects ou compte désactivé.")
        t = secrets.token_urlsafe(32)
        db.execute("DELETE FROM sessions WHERE expires<=?", (time.time(),))
        db.execute(
            "INSERT INTO sessions VALUES(?,?,?)",
            (hashlib.sha256(t.encode()).hexdigest(), u["id"], time.time() + 28800),
        )
        return {"token": t}


@app.post("/api/logout")
def logout(request: Request, u=Depends(auth)):
    with connect() as db:
        db.execute(
            "DELETE FROM sessions WHERE token=?",
            (hashlib.sha256(request.state.token.encode()).hexdigest(),),
        )


@app.get("/api/products")
def products(
    q: str = "",
    category: str = "",
    budget: int = 0,
    brand: str = "",
    features: str = "",
    available: bool = False,
    u=Depends(auth),
):
    with connect() as db:
        return catalogue(db, q, category, budget, brand, features, available)


@app.get("/api/orders")
def history(u=client):
    with connect() as db:
        return orders(db, u["id"])


@app.get("/api/home")
def home(u=Depends(auth)):
    with connect() as db:
        data = dict(user=u, products=catalogue(db))
        if u["role"] == "client":
            data.update(
                cart=cart(db, u["id"]),
                orders=orders(db, u["id"]),
                threads=rows(
                    db,
                    "SELECT id,title FROM threads WHERE uid=? ORDER BY rowid DESC",
                    u["id"],
                ),
            )
        if u["role"] == "catalogue":
            data["promos"] = rows(db, "SELECT * FROM promos")
        if u["role"] == "service":
            data.update(
                documents=rows(
                    db,
                    "SELECT id,name,kind,category,ref,updated,trusted FROM documents",
                ),
                users=rows(db, "SELECT id,name,email,role,active FROM users"),
                returns=rows(db, "SELECT * FROM returns ORDER BY id DESC"),
                logs=rows(db, "SELECT * FROM journal ORDER BY id DESC LIMIT 100"),
                shipments=rows(
                    db,
                    "SELECT id,status FROM orders WHERE status IN ('Validée','Expédiée') ORDER BY rowid DESC",
                ),
            )
        return data


class Pref(BaseModel):
    usage: str = Field(max_length=120)
    brand: str = Field(max_length=35)
    budget: int = Field(ge=0, le=1000000)


@app.put("/api/preferences")
def preferences(a: Pref, u=client):
    with connect() as db:
        db.execute(
            "UPDATE users SET prefs=? WHERE id=?", (a.model_dump_json(), u["id"])
        )


class Qty(BaseModel):
    qty: int = Field(ge=1, le=99, strict=True)


@app.put("/api/cart/{ref}")
def update_cart(ref: str, a: Qty, u=client):
    with connect(True) as db:
        quote(db, [dict(ref=ref, qty=a.qty)])
        db.execute("INSERT OR REPLACE INTO carts VALUES(?,?,?)", (u["id"], ref, a.qty))


@app.delete("/api/cart/{ref}")
def remove(ref: str, u=client):
    with connect() as db:
        db.execute("DELETE FROM carts WHERE uid=? AND ref=?", (u["id"], ref))


class Operation(BaseModel):
    op: Literal["création", "annulation", "retour"]
    oid: str = ""
    reason: str = Field(default="", max_length=350)
    state: str = ""
    ref: str = ""
    code: str = Field(default="", max_length=40)
    mode: Literal["standard", "express"] = "standard"


@app.post("/api/quote")
def calculate(a: Operation, u=client):
    with connect() as db:
        return quote(db, cart(db, u["id"]), a.code, a.mode)


@app.post("/api/prepare")
def preview(a: Operation, u=client):
    with connect(True) as db:
        payload = a.model_dump()
        if a.op == "création":
            payload.update(items=cart(db, u["id"]), from_cart=True)
        return prepare(db, u, payload)


class Product(BaseModel):
    ref: str
    name: str = Field(max_length=70)
    price: int
    qty: int
    specs: dict[str, str | int | float]


@app.post("/api/product")
def product(a: Product, u=manager):
    with connect(True) as db:
        return prepare(db, u, dict(op="produit", **a.model_dump()))


@app.post("/api/confirm/{key}")
async def confirm(key: str, request: Request, u=Depends(auth)):
    if u["role"] == "catalogue":
        with connect(True) as db:
            return perform(db, u, key)
    if u["role"] != "client":
        raise HTTPException(403, "Accès refusé.")
    async with channel(request.state.token) as mc:
        result = await mc.call("enregistrer_operation", confirmation=key)
        return dict(**result, tools=mc.trace)


@app.delete("/api/confirm/{key}")
def discard(key: str, u=Depends(auth)):
    with connect() as db:
        db.execute("DELETE FROM proposals WHERE id=? AND uid=?", (key, u["id"]))


class Promo(BaseModel):
    code: str = Field(pattern="^[A-Za-z0-9_-]{2,20}$")
    percent: int = Field(ge=1, le=100)
    until: date


@app.put("/api/promos")
def promo(a: Promo, u=manager):
    with connect() as db:
        db.execute(
            "INSERT OR REPLACE INTO promos VALUES(?,?,?)",
            (a.code.upper(), a.percent, a.until.isoformat()),
        )


@app.post("/api/ship/{oid}")
def progress(oid: str, u=service):
    with connect(True) as db:
        o = one(db, "SELECT status FROM orders WHERE id=?", oid)
        check(o and o["status"] in ("Expédiée", "Validée"), "Transition refusée.")
        status = "Expédiée" if o["status"] == "Validée" else "Livrée"
        db.execute("UPDATE orders SET status=? WHERE id=?", (status, oid))
        if status == "Livrée":
            db.execute("UPDATE deliveries SET delivered=? WHERE oid=?", (day(), oid))
        log(db, u["id"], "Livraison", oid + " " + status)


@app.post("/api/returns/{rid}/{decision}")
def decide(rid: int, decision: Literal["Accepté", "Refusé"], u=service):
    with connect(True) as db:
        r = one(db, "SELECT * FROM returns WHERE id=? AND status='En attente'", rid)
        check(r, "Retour déjà traité ou inconnu.")
        db.execute("UPDATE returns SET status=? WHERE id=?", (decision, rid))
        if decision == "Accepté":
            db.execute(
                "UPDATE stocks SET qty=qty+(SELECT qty FROM lines WHERE oid=? AND ref=?) WHERE ref=?",
                (r["oid"], r["ref"], r["ref"]),
            )
            if not one(
                db,
                "SELECT * FROM lines l WHERE oid=? AND NOT EXISTS(SELECT 1 FROM returns r WHERE r.oid=l.oid AND r.ref=l.ref AND r.status='Accepté')",
                r["oid"],
            ):
                db.execute(
                    "UPDATE orders SET status='Retournée' WHERE id=?", (r["oid"],)
                )
        log(db, u["id"], "Retour", r["oid"] + " " + decision)


@app.post("/api/account/{uid}")
def toggle(uid: int, u=service):
    check(uid != u["id"], "Impossible de suspendre votre compte actif.")
    with connect(True) as db:
        db.execute("UPDATE users SET active=1-active WHERE id=?", (uid,))
        db.execute("DELETE FROM sessions WHERE uid=?", (uid,))
        log(db, u["id"], "Compte", "Changement de statut " + str(uid))


@app.post("/api/documents")
def upload(
    file: UploadFile,
    kind: str = Form("Conseil", max_length=60),
    category: str = Form("Toutes", max_length=60),
    ref: str = Form("", max_length=28),
    u=service,
):
    require_ai()
    name = file.filename or ""
    check(
        name.lower().endswith((".txt", ".md")) and len(name) <= 120,
        "Format accepté : .txt ou .md.",
    )
    content = file.file.read(100001)
    check(len(content) <= 100000, "Taille maximale de 100 ko.")
    text = content.decode("utf-8-sig").strip()
    check(text and len(text.split("\n#")) < 80, "Fichier vide ou trop de sections.")
    with connect(True) as db:
        db.execute(
            "INSERT INTO documents(name,kind,category,ref,updated,content,trusted) VALUES(?,?,?,?,?,?,0)",
            (name, kind, category, ref, day(), text),
        )
        log(db, u["id"], "Import", name)
    return dict(count=rebuild())


@app.post("/api/reindex")
def index(u=service):
    require_ai()
    return dict(count=rebuild())


class Chat(BaseModel):
    question: str = Field(min_length=1, max_length=600)
    thread: str = ""


@app.get("/api/messages/{thread}")
def messages(thread: str, u=client):
    with connect() as db:
        return [
            dict(question=m["question"], **json.loads(m["response"]))
            for m in rows(
                db,
                "SELECT question,response FROM messages JOIN threads t ON t.id=thread WHERE t.uid=? AND thread=? ORDER BY messages.id",
                u["id"],
                thread,
            )
        ]


@app.post("/api/chat")
async def chat(a: Chat, request: Request, u=client):
    require_ai()
    thread = a.thread or secrets.token_hex(12)
    with connect() as db:
        if not a.thread:
            db.execute(
                "INSERT INTO threads(id,uid,title) VALUES(?,?,?)",
                (thread, u["id"], a.question[:65]),
            )
        t = one(db, "SELECT * FROM threads WHERE id=? AND uid=?", thread, u["id"])
        check(t, "Conversation inconnue.")
    ctx = json.loads(t["context"])
    result = await agent.ainvoke((a.question, u, request.state.token, ctx))
    with connect(True) as db:
        if a.question.lower().strip() in ("non", "non merci", "stop", "abandonner"):
            for m in rows(db, "SELECT response FROM messages WHERE thread=?", thread):
                for action in json.loads(m["response"])["actions"]:
                    db.execute(
                        "DELETE FROM proposals WHERE id=? AND uid=?",
                        (action["id"], u["id"]),
                    )
        db.execute("UPDATE threads SET context=? WHERE id=?", (json.dumps(ctx), thread))
        db.execute(
            "INSERT INTO messages(thread,question,response) VALUES(?,?,?)",
            (thread, a.question, json.dumps(result)),
        )
        log(
            db,
            u["id"],
            "Agent",
            ", ".join(t["name"] for t in result["tools"]) or "Précision / abstention",
        )
    return dict(thread=thread, question=a.question, **result)


@app.get("/api/health")
def health():
    """Vérifier SQLite et identifier les composants déjà installés."""
    with connect() as db:
        db.execute("SELECT 1").fetchone()
    return {
        "status": "ok",
        "database": "sqlite",
        "ai": HAS_AI,
        "frontend": (ROOT / "frontend/dist/app.js").is_file()
        and (ROOT / "frontend/index.html").is_file(),
    }


@app.get("/", include_in_schema=False)
def ui():
    if (ROOT / "frontend/index.html").is_file() and (
        ROOT / "frontend/dist/app.js"
    ).is_file():
        return FileResponse(ROOT / "frontend/index.html")
    return RedirectResponse("/docs")


if (ROOT / "frontend/dist").is_dir():
    app.mount("/assets", StaticFiles(directory=ROOT / "frontend/dist"))
