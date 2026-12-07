import os
import tempfile
import pytest
from app import app, init_db

@pytest.fixture()
def client(tmp_path):
    db = tmp_path / "test.db"
    app.config.update(TESTING=True, DATABASE=str(db), SECRET_KEY="test")
    init_db()
    with app.test_client() as c:
        yield c

def login(c, username, password):
    return c.post("/login", data={"username": username, "password": password}, follow_redirects=True)

def test_login_and_role_protection(client):
    r = login(client, "cocina", "cocina123")
    assert b"Cola de preparaci" in r.data
    r = client.get("/admin", follow_redirects=True)
    assert b"No tienes permiso" in r.data

def test_order_creation_total_and_ticket(client):
    login(client, "admin", "admin123")
    r = client.post("/orders", data={
        "items_json": '[{"product_id":1,"name":"Liberty Classic","price":129,"quantity":2,"notes":""}]',
        "payment": "Efectivo",
        "order_notes": ""
    }, follow_redirects=False)
    assert r.status_code == 302
    assert "/ticket/" in r.headers["Location"]
    r = client.get(r.headers["Location"])
    assert b"Ticket del Cliente" in r.data
    assert b"Ticket del Supervisor" in r.data
    assert b"$258.00" in r.data

def test_invalid_payment_rejected(client):
    login(client, "admin", "admin123")
    r = client.post("/orders", data={
        "items_json": '[{"product_id":1,"quantity":1}]',
        "payment": "Bitcoin"
    }, follow_redirects=True)
    assert b"Forma de pago inv" in r.data

def test_kitchen_state_machine(client):
    login(client, "admin", "admin123")
    client.post("/orders", data={
        "items_json": '[{"product_id":1,"quantity":1}]',
        "payment": "Tarjeta"
    })
    client.post("/logout")
    login(client, "cocina", "cocina123")
    r = client.get("/kitchen")
    assert b"Pendiente" in r.data
    client.post("/kitchen/order/1/start")
    r = client.get("/api/orders/1")
    assert r.json["status"] == "En preparaci" + "ón"
    client.post("/kitchen/order/1/complete")
    r = client.get("/api/orders/1")
    assert r.json["status"] == "Lista"

def test_delivery_requires_list(client):
    login(client, "admin", "admin123")
    client.post("/orders", data={
        "items_json": '[{"product_id":1,"quantity":1}]',
        "payment": "Transferencia"
    })
    r = client.post("/admin/order/1/deliver", follow_redirects=True)
    assert b"Solo una orden lista" in r.data

def test_persistence_after_logout(client):
    login(client, "admin", "admin123")
    client.post("/orders", data={
        "items_json": '[{"product_id":2,"quantity":1}]',
        "payment": "Efectivo"
    })
    client.post("/logout")
    login(client, "admin", "admin123")
    r = client.get("/history")
    assert b"AM-000001" in r.data
    assert b"$149.00" in r.data
