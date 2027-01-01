import hashlib, os, secrets, sqlite3, time, json, unicodedata
from contextlib import contextmanager
from datetime import date, timedelta
from pathlib import Path
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]
load_dotenv(ROOT / ".env")
DATA = (ROOT / os.getenv("SHOP_DATA", "data")).resolve()
DATA.mkdir(parents=True, exist_ok=True)


def day(offset=0):
    return (date.today() + timedelta(days=offset)).isoformat()


def norm(s):
    return "".join(
        c
        for c in unicodedata.normalize("NFKD", str(s).lower())
        if not unicodedata.combining(c)
    )


def rows(db, sql, *args):
    return [dict(x) for x in db.execute(sql, args)]


def one(db, sql, *args):
    return next(iter(rows(db, sql, *args)), None)


def check(ok, msg):
    if not ok:
        raise ValueError(msg)


def password(p, salt=None):
    salt = salt or secrets.token_hex(16)
    return (
        salt
        + ":"
        + hashlib.pbkdf2_hmac("sha256", p.encode(), salt.encode(), 600000).hex()
    )


@contextmanager
def connect(write=False):
    db = sqlite3.connect(DATA / "shop.db", timeout=10)
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA foreign_keys=ON")
    try:
        with db:
            if write:
                db.execute("BEGIN IMMEDIATE")
            yield db
    finally:
        db.close()


def identity(db, token):
    u = one(
        db,
        "SELECT u.id,name,email,role,prefs FROM users u JOIN sessions s ON s.uid=u.id WHERE active=1 AND token=? AND expires>?",
        hashlib.sha256(token.encode()).hexdigest(),
        time.time(),
    )
    if not u:
        raise PermissionError("Session expirée, reconnectez-vous.")
    u["prefs"] = json.loads(u["prefs"])
    return u


def log(db, uid, tool, summary):
    db.execute(
        "INSERT INTO journal(uid,tool,summary) VALUES(?,?,?)",
        (uid, tool, str(summary)[:350]),
    )


def init():
    with connect() as db:
        db.execute("PRAGMA journal_mode=WAL")
        db.executescript((ROOT / "backend/schema.sql").read_text("utf8"))
        db.execute("BEGIN IMMEDIATE")
        # Importer aussi les documents ajoutés après le premier lancement.
        for path in sorted((ROOT / "corpus").glob("*_*_*.*")):
            if path.suffix.lower() not in (".txt", ".md"):
                continue
            kind, category, ref = path.stem.split("_", 2)
            db.execute(
                "INSERT OR IGNORE INTO documents(name,kind,category,ref,updated,content,trusted) VALUES(?,?,?,?,?,?,1)",
                (
                    path.name,
                    kind,
                    category,
                    ref if ref != "global" else "",
                    day(),
                    path.read_text("utf8"),
                ),
            )
        if one(db, "SELECT id FROM users LIMIT 1"):
            return
        for i, name in enumerate(
            "Sara Hamza Leïla Inès Adam Lina Amine Salma Aya Yassine Rayan Nora".split(),
            1,
        ):
            role = "client" if i <= 10 else ("catalogue" if i == 11 else "service")
            email = (norm(name) if i <= 10 else role) + "@shop.test"
            db.execute(
                "INSERT INTO users(id,name,email,password,role) VALUES(?,?,?,?,?)",
                (i, name, email, password("DemoShop!27"), role),
            )
        for cat in ["Ordinateurs", "Smartphones", "Audio", "Tablettes", "Accessoires"]:
            db.execute("INSERT INTO categories VALUES(?)", (cat,))
        for code, rate, offset in [
            ("CAMPUS10", 10, 365),
            ("BIENVENUE", 5, 60),
            ("SON15", 15, 90),
            ("EXPIRE", 20, -1),
        ]:
            db.execute("INSERT INTO promos VALUES(?,?,?)", (code, rate, day(offset)))
        for i in range(10):
            brand = ["Aster", "Oria", "Noma", "Vela", "Kora"][i % 5]

            def add(prefix, cat, label, price, specs):
                ref = f"{prefix}-{i+1:02}"
                db.execute(
                    "INSERT INTO products VALUES(?,?,?,?,?,?)",
                    (
                        ref,
                        brand + " " + label,
                        brand,
                        cat,
                        price,
                        json.dumps(specs, ensure_ascii=False),
                    ),
                )
                db.execute(
                    "INSERT INTO stocks VALUES(?,?)", (ref, 0 if i == 9 else 4 + i)
                )

            add(
                "PC",
                "Ordinateurs",
                [
                    "Air 14",
                    "Slim 13",
                    "Note 14",
                    "Studio 16",
                    "Pro 15",
                    "Mini 13",
                    "Max 16",
                    "Book 14",
                    "Vision 15",
                    "Go 14",
                ][i],
                [7200, 6450, 5800, 9200, 8500, 4250, 11300, 4900, 9800, 3800][i],
                {
                    "RAM": [16, 16, 16, 32, 16, 8, 32, 8, 32, 8][i],
                    "SSD": [1024, 512, 512, 1024, 1024, 256, 2048, 512, 1024, 256][i],
                    "Poids": [1.25, 1.32, 1.45, 2.1, 1.8, 1.1, 2.3, 1.4, 1.9, 1.3][i],
                    "GPU": "dédié" if i in [3, 4, 6, 8] else "intégré",
                },
            )
            add(
                "SP",
                "Smartphones",
                "Pulse " + str(i + 1),
                1550 + i * 425,
                {
                    "RAM": 4 + i % 4 * 2,
                    "Stockage": 128 if i < 4 else 256,
                    "Réseau": "5G" if i > 1 else "4G",
                },
            )
            add(
                "AU",
                "Audio",
                "Wave " + str(i + 1),
                290 + i * 110,
                {
                    "Type": "casque",
                    "Format": "compact" if i % 2 else "standard",
                    "Micro": "directionnel" if i > 0 else "simple",
                    "Connexion": "sans fil",
                },
            )
            add(
                "TB",
                "Tablettes",
                "Tab " + str(i + 1),
                1900 + i * 380,
                {
                    "RAM": 4 + i % 3 * 2,
                    "Écran": str(10 + i % 3) + " pouces",
                    "Stylet": "oui" if i % 2 else "non",
                },
            )
            add(
                "AC",
                "Accessoires",
                ("Keys " if i % 2 else "Click ") + str(i + 1),
                145 + i * 55,
                {
                    "Type": "clavier" if i % 2 else "souris",
                    "Connexion": "sans fil" if i < 6 else "USB",
                    "Couleur": "sable" if i % 3 else "noir",
                },
            )
        for i in range(20):
            uid, ref, status, age = {
                0: (1, "SP-01", "Expédiée", 1),
                1: (2, "AU-01", "Livrée", 7),
                2: (3, "TB-03", "Validée", 0),
                3: (1, "AU-02", "Livrée", 30),
                4: (1, "TB-02", "Livrée", 8),
                5: (2, "AU-03", "Livrée", 35),
                6: (1, "PC-03", "Validée", 0),
            }.get(
                i,
                (
                    4 + i % 7,
                    "SP-0" + str(i % 8 + 1),
                    ["Validée", "Expédiée", "Livrée", "Annulée"][i % 4],
                    i,
                ),
            )
            oid = "CMD-" + str(2045 + i)
            price = one(db, "SELECT price FROM products WHERE ref=?", ref)["price"]
            db.execute(
                "INSERT INTO orders VALUES(?,?,?,?,?,?,?,?,?)",
                (oid, uid, status, day(-age), price, 0, 60, price + 60, ""),
            )
            db.execute("INSERT INTO lines VALUES(?,?,1,?)", (oid, ref, price))
            db.execute(
                "INSERT INTO deliveries VALUES(?,?,?,?)",
                (
                    oid,
                    "standard",
                    day(2 - age),
                    day(2 - age) if status == "Livrée" else None,
                ),
            )


if __name__ == "__main__":
    init()
