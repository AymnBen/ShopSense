"""Contrôles de la partie 1 sur une copie temporaire du jeu de démonstration."""

import asyncio
import shutil

import pytest
from fastapi.testclient import TestClient

from backend import db, mcp_client
from backend.main import app, HAS_AI


@pytest.fixture(scope="module")
def demo(tmp_path_factory):
    path = tmp_path_factory.mktemp("seed")
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(db, "DATA", path)
        db.init()
    return path / "shop.db"


@pytest.fixture()
def api(tmp_path, monkeypatch, demo):
    shutil.copyfile(demo, tmp_path / "shop.db")
    monkeypatch.setattr(db, "DATA", tmp_path)
    monkeypatch.setattr(mcp_client, "DATA", tmp_path)
    with TestClient(app) as client:
        yield client


def login(api, name="sara"):
    res = api.post(
        "/api/login", json={"email": name + "@shop.test", "password": "DemoShop!27"}
    )
    assert res.status_code == 200, res.text
    token = res.json()["token"]
    api.headers["Authorization"] = "Bearer " + token
    return token


def test_startup(api):
    assert api.get("/api/health").json()["status"] == "ok"
    assert api.get("/docs").status_code == 200
    assert api.get("/api/orders").status_code == 401
    login(api)
    assert len(api.get("/api/products").json()) == 50
    if not HAS_AI:
        assert api.post("/api/chat", json={"question": "Bonjour"}).status_code == 503
    api.post("/api/logout")
    assert api.get("/api/products").status_code == 401


def test_mcp_discovery_and_reads(api):
    token = login(api)

    async def scenario():
        async with mcp_client.channel(token) as mc:
            assert set(mc.tools) == {
                "rechercher_produits",
                "consulter_commandes",
                "calculer_panier",
                "enregistrer_operation",
            }
            products = await mc.call(
                "rechercher_produits", categorie="Ordinateurs", budget=8000
            )
            assert products and all(
                x["qty"] > 0 and x["price"] <= 8000 for x in products
            )
            orders = await mc.call("consulter_commandes", numero="CMD-2045")
            assert orders[0]["status"] == "Expédiée"
            assert await mc.call("consulter_commandes", numero="CMD-2046") == []
            q = await mc.call(
                "calculer_panier",
                articles=[{"ref": "PC-01", "qty": 1}],
                code="CAMPUS10",
            )
            assert q["total"] == 6540

    asyncio.run(scenario())


def test_order_confirm_once(api):
    login(api)
    api.put("/api/cart/PC-01", json={"qty": 1}).raise_for_status()
    a = api.post("/api/prepare", json={"op": "création", "code": "CAMPUS10"}).json()
    assert a["quote"]["total"] == 6540

    def stock():
        return api.get("/api/products", params={"q": "PC-01"}).json()[0]["qty"]

    assert stock() == 4
    url = "/api/confirm/" + a["id"]
    result = api.post(url).json()
    assert result["status"] == "Validée"
    assert result["tools"][0]["name"] == "enregistrer_operation"
    assert api.post(url).status_code == 400
    assert stock() == 3
    assert api.get("/api/orders").json()[0]["id"] == result["id"]


def test_cancel_and_ownership(api):
    login(api)
    assert (
        api.post(
            "/api/prepare", json={"op": "annulation", "oid": "CMD-2045"}
        ).status_code
        == 400
    )
    assert (
        api.post(
            "/api/prepare", json={"op": "annulation", "oid": "CMD-2047"}
        ).status_code
        == 400
    )
    key = api.post("/api/prepare", json={"op": "annulation", "oid": "CMD-2051"}).json()[
        "id"
    ]
    login(api, "hamza")
    assert api.post("/api/confirm/" + key).status_code == 400
    login(api)
    assert api.post("/api/confirm/" + key).json()["status"] == "Annulée"


@pytest.mark.parametrize("days,expected", [(14, 200), (15, 400)])
def test_return_deadline(api, days, expected):
    login(api, "hamza")
    with db.connect(True) as cn:
        cn.execute(
            "UPDATE deliveries SET delivered=? WHERE oid='CMD-2046'", (db.day(-days),)
        )
    payload = dict(
        op="retour",
        oid="CMD-2046",
        ref="AU-01",
        state="intact",
        reason="Trop encombrant",
    )
    res = api.post("/api/prepare", json=payload)
    assert res.status_code == expected
    if expected == 200:
        key = res.json()["id"]
        assert api.post("/api/confirm/" + key).json()["status"] == "Retour en attente"
        login(api, "service")
        rid = api.get("/api/home").json()["returns"][0]["id"]
        path = f"/api/returns/{rid}/Accepté"
        assert api.post(path).status_code == 200
        assert api.post(path).status_code == 400
    else:
        assert "14 jours" in res.json()["detail"]
        with db.connect() as cn:
            assert not db.rows(cn, "SELECT * FROM returns")
            assert not db.rows(cn, "SELECT * FROM proposals")


def test_cart_errors(api):
    login(api)
    assert api.put("/api/cart/PC-01", json={"qty": -1}).status_code == 400
    assert api.put("/api/cart/PC-10", json={"qty": 1}).status_code == 400
    api.put("/api/cart/PC-01", json={"qty": 1})
    assert (
        "expiré"
        in api.post("/api/quote", json={"op": "création", "code": "EXPIRE"}).json()[
            "detail"
        ]
    )


def test_manager_and_changed_price(api):
    login(api)
    p = api.get("/api/products", params={"q": "PC-01"}).json()[0]
    api.put("/api/cart/PC-01", json={"qty": 1})
    key = api.post("/api/prepare", json={"op": "création"}).json()["id"]
    p["price"] = 7300
    assert api.post("/api/product", json=p).status_code == 403
    login(api, "catalogue")
    edit = api.post("/api/product", json=p).json()["id"]
    assert api.get("/api/products", params={"q": "PC-01"}).json()[0]["price"] == 7200
    assert api.post("/api/confirm/" + edit).status_code == 200
    login(api)
    assert api.post("/api/confirm/" + key).status_code == 400


def test_mcp_unavailable(api, monkeypatch, tmp_path):
    login(api)
    key = api.post("/api/prepare", json={"op": "annulation", "oid": "CMD-2051"}).json()[
        "id"
    ]
    monkeypatch.setenv("MCP_PYTHON", str(tmp_path / "absent"))
    assert api.post("/api/confirm/" + key).status_code == 503
