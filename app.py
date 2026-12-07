from datetime import datetime
from functools import wraps
from pathlib import Path
import json
import os
import sqlite3
from flask import Flask, flash, jsonify, redirect, render_template, request, session, url_for

BASE = Path(__file__).resolve().parent
DB_PATH = BASE / "diner.db"

app = Flask(__name__)
app.config["SECRET_KEY"] = os.getenv("SECRET_KEY", "dev-secret-change-in-production")
app.config["DATABASE_URL"] = os.getenv("DATABASE_URL", "")
app.config["DATABASE"] = str(DB_PATH)

try:
    import psycopg
    from psycopg.rows import dict_row
except ImportError:
    psycopg = None
    dict_row = None

class DBConnection:
    def __init__(self, raw, postgres=False):
        self.raw = raw
        self.postgres = postgres

    def _sql(self, sql):
        return sql.replace("?", "%s") if self.postgres else sql

    def execute(self, sql, params=()):
        return self.raw.execute(self._sql(sql), params)

    def executemany(self, sql, seq):
        return self.raw.executemany(self._sql(sql), seq)

    def commit(self):
        return self.raw.commit()

    def rollback(self):
        return self.raw.rollback()

    def close(self):
        return self.raw.close()

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        self.close()

def db():
    database_url = app.config.get("DATABASE_URL", "").strip()
    if database_url:
        if not psycopg:
            raise RuntimeError("DATABASE_URL está configurada, pero psycopg no está instalado.")
        raw = psycopg.connect(database_url, row_factory=dict_row)
        return DBConnection(raw, postgres=True)
    raw = sqlite3.connect(app.config["DATABASE"])
    raw.row_factory = sqlite3.Row
    raw.execute("PRAGMA foreign_keys = ON")
    return DBConnection(raw, postgres=False)

PAYMENTS = {"Efectivo", "Tarjeta", "Transferencia"}
ROLES = {"admin", "cocina"}
STATUS = {"Pendiente", "En preparación", "Lista", "Entregada"}

PRODUCTS = [
    ("burger", "Liberty Classic", "Hamburguesa", 129, "Carne de res, queso americano, lechuga, tomate, cebolla y salsa especial."),
    ("burger", "Route 66 BBQ", "Hamburguesa", 149, "Carne de res, queso cheddar, tocino y salsa BBQ."),
    ("burger", "Stars & Stripes", "Hamburguesa", 159, "Doble carne, doble queso americano, pepinillos y salsa de la casa."),
    ("burger", "Nashville Chicken", "Hamburguesa", 139, "Pollo crujiente, coleslaw y salsa picante estilo Nashville."),
    ("side", "Freedom Fries", "Complemento", 59, "Papas crujientes estilo diner."),
    ("side", "Onion Rings", "Complemento", 69, "Aros de cebolla crujientes."),
    ("side", "Coleslaw", "Complemento", 49, "Ensalada cremosa de col."),
    ("extra", "Extra de queso", "Extra", 20, "Queso americano adicional."),
    ("extra", "Extra de tocino", "Extra", 30, "Tocino crujiente adicional."),
    ("extra", "Jalapeños", "Extra", 15, "Jalapeños en rodajas."),
    ("drink", "Classic Cola", "Bebida", 39, "Refresco de cola de 355 ml."),
    ("drink", "Root Beer", "Bebida", 39, "Refresco de raíz de 355 ml."),
    ("drink", "Lemonade", "Bebida", 45, "Limonada de 355 ml."),
]

def init_db():
    conn = db()
    postgres = conn.postgres
    id_type = "BIGSERIAL PRIMARY KEY" if postgres else "INTEGER PRIMARY KEY AUTOINCREMENT"
    statements = [f"""
    CREATE TABLE IF NOT EXISTS users(
        id {id_type},
        username TEXT UNIQUE NOT NULL,
        password TEXT NOT NULL,
        role TEXT NOT NULL CHECK(role IN ('admin','cocina'))
    )
    """, f"""
    CREATE TABLE IF NOT EXISTS products(
        id {id_type},
        code TEXT UNIQUE NOT NULL,
        name TEXT NOT NULL,
        category TEXT NOT NULL,
        price REAL NOT NULL CHECK(price >= 0),
        description TEXT NOT NULL
    )
    """, f"""
    CREATE TABLE IF NOT EXISTS orders(
        id {id_type},
        folio TEXT UNIQUE NOT NULL,
        payment TEXT NOT NULL CHECK(payment IN ('Efectivo','Tarjeta','Transferencia')),
        total REAL NOT NULL CHECK(total >= 0),
        status TEXT NOT NULL CHECK(status IN ('Pendiente','En preparación','Lista','Entregada')),
        notes TEXT DEFAULT '',
        created_at TEXT NOT NULL,
        started_at TEXT,
        completed_at TEXT,
        delivered_at TEXT,
        created_by INTEGER NOT NULL,
        FOREIGN KEY(created_by) REFERENCES users(id)
    )
    """, f"""
    CREATE TABLE IF NOT EXISTS order_items(
        id {id_type},
        order_id INTEGER NOT NULL,
        product_id INTEGER NOT NULL,
        product_name TEXT NOT NULL,
        unit_price REAL NOT NULL,
        quantity INTEGER NOT NULL CHECK(quantity > 0),
        notes TEXT DEFAULT '',
        FOREIGN KEY(order_id) REFERENCES orders(id) ON DELETE CASCADE,
        FOREIGN KEY(product_id) REFERENCES products(id)
    )
    """]
    for statement in statements:
        conn.execute(statement)
    if conn.execute("SELECT COUNT(*) AS n FROM users").fetchone()["n"] == 0:
        conn.executemany("INSERT INTO users(username,password,role) VALUES(?,?,?)", [
            ("admin", "admin123", "admin"),
            ("cocina", "cocina123", "cocina"),
        ])
    if conn.execute("SELECT COUNT(*) AS n FROM products").fetchone()["n"] == 0:
        conn.executemany(
            "INSERT INTO products(code,name,category,price,description) VALUES(?,?,?,?,?)",
            PRODUCTS
        )
    conn.commit()
    conn.close()

# Inicializar tablas al arrancar (necesario para Gunicorn en Render)
init_db()

def now():
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")

def current_user():
    uid = session.get("user_id")
    if not uid:
        return None
    conn = db()
    user = conn.execute("SELECT * FROM users WHERE id=?", (uid,)).fetchone()
    conn.close()
    return user

def role_required(role):
    def decorator(fn):
        @wraps(fn)
        def wrapper(*args, **kwargs):
            user = current_user()
            if not user:
                return redirect(url_for("login"))
            if user["role"] != role:
                flash("No tienes permiso para acceder a esta interfaz.", "error")
                return redirect(url_for("dashboard"))
            return fn(*args, **kwargs)
        return wrapper
    return decorator

@app.context_processor
def inject_user():
    return {"current_user": current_user()}

@app.route("/")
def index():
    return redirect(url_for("dashboard") if current_user() else url_for("login"))

@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")
        conn = db()
        user = conn.execute(
            "SELECT * FROM users WHERE username=? AND password=?", (username, password)
        ).fetchone()
        conn.close()
        if user:
            session.clear()
            session["user_id"] = user["id"]
            return redirect(url_for("dashboard"))
        flash("Usuario o contraseña incorrectos.", "error")
    return render_template("login.html")

@app.post("/logout")
def logout():
    session.clear()
    return redirect(url_for("login"))

@app.route("/dashboard")
def dashboard():
    user = current_user()
    if not user:
        return redirect(url_for("login"))
    return redirect(url_for("admin_panel" if user["role"] == "admin" else "kitchen_panel"))

@app.get("/admin")
@role_required("admin")
def admin_panel():
    conn = db()
    products = conn.execute("SELECT * FROM products ORDER BY category, name").fetchall()
    recent = conn.execute("SELECT * FROM orders ORDER BY id DESC LIMIT 20").fetchall()
    conn.close()
    return render_template("admin.html", products=products, recent=recent)

@app.post("/orders")
@role_required("admin")
def create_order():
    try:
        raw_items = json.loads(request.form.get("items_json", "[]"))
    except json.JSONDecodeError:
        raw_items = []

    if not raw_items:
        flash("La orden debe contener al menos un producto.", "error")
        return redirect(url_for("admin_panel"))

    payment = request.form.get("payment", "")
    if payment not in PAYMENTS:
        flash("Forma de pago inválida.", "error")
        return redirect(url_for("admin_panel"))

    conn = db()
    clean = []
    total = 0.0
    try:
        for item in raw_items:
            product_id = int(item["product_id"])
            qty = int(item["quantity"])
            if qty < 1 or qty > 99:
                raise ValueError("Cantidad fuera de rango.")
            p = conn.execute("SELECT * FROM products WHERE id=?", (product_id,)).fetchone()
            if not p:
                raise ValueError("Producto inexistente.")
            line_total = round(p["price"] * qty, 2)
            total += line_total
            clean.append((p, qty, str(item.get("notes", "")).strip()[:200]))

        next_num = conn.execute("SELECT COALESCE(MAX(id),0)+1 AS next_id FROM orders").fetchone()["next_id"]
        folio = "AM-%06d" % next_num
        params = (
            folio, payment, round(total, 2), "Pendiente",
            request.form.get("order_notes", "").strip()[:300], now(), session["user_id"]
        )
        if conn.postgres:
            row = conn.execute(
                """INSERT INTO orders(folio,payment,total,status,notes,created_at,created_by)
                   VALUES(?,?,?,?,?,?,?) RETURNING id""",
                params
            ).fetchone()
            order_id = row["id"]
        else:
            cursor = conn.execute(
                """INSERT INTO orders(folio,payment,total,status,notes,created_at,created_by)
                   VALUES(?,?,?,?,?,?,?)""",
                params
            )
            order_id = cursor.lastrowid

        conn.executemany(
            """INSERT INTO order_items(order_id,product_id,product_name,unit_price,quantity,notes)
               VALUES(?,?,?,?,?,?)""",
            [(order_id, p["id"], p["name"], p["price"], qty, notes) for p, qty, notes in clean]
        )
        conn.commit()
        return redirect(url_for("ticket", order_id=order_id))
    except (ValueError, KeyError, TypeError) as exc:
        conn.rollback()
        flash(f"No se pudo registrar la orden: {exc}", "error")
        return redirect(url_for("admin_panel"))
    finally:
        conn.close()

@app.get("/ticket/<int:order_id>")
@role_required("admin")
def ticket(order_id):
    conn = db()
    order = conn.execute("SELECT * FROM orders WHERE id=?", (order_id,)).fetchone()
    items = conn.execute("SELECT * FROM order_items WHERE order_id=?", (order_id,)).fetchall()
    conn.close()
    if not order:
        return "Orden no encontrada", 404
    return render_template("tickets.html", order=order, items=items)

@app.get("/kitchen")
@role_required("cocina")
def kitchen_panel():
    conn = db()
    orders = conn.execute(
        """SELECT * FROM orders
           WHERE status IN ('Pendiente','En preparación')
           ORDER BY id ASC"""
    ).fetchall()
    conn.close()
    return render_template("kitchen.html", orders=orders)

@app.get("/api/orders/<int:order_id>")
def order_api(order_id):
    user = current_user()
    if not user:
        return jsonify({"error": "No autenticado"}), 401
    conn = db()
    order = conn.execute("SELECT * FROM orders WHERE id=?", (order_id,)).fetchone()
    items = conn.execute("SELECT * FROM order_items WHERE order_id=?", (order_id,)).fetchall()
    conn.close()
    if not order:
        return jsonify({"error": "Orden no encontrada"}), 404
    return jsonify({
        "id": order["id"], "folio": order["folio"], "payment": order["payment"],
        "total": order["total"], "status": order["status"],
        "created_at": order["created_at"],
        "items": [dict(i) for i in items]
    })

@app.post("/kitchen/order/<int:order_id>/start")
@role_required("cocina")
def start_order(order_id):
    conn = db()
    cur = conn.execute(
        "UPDATE orders SET status='En preparación', started_at=? "
        "WHERE id=? AND status='Pendiente'", (now(), order_id)
    )
    conn.commit()
    conn.close()
    if cur.rowcount == 0:
        flash("La orden no está disponible para iniciar.", "error")
    return redirect(url_for("kitchen_panel"))

@app.post("/kitchen/order/<int:order_id>/complete")
@role_required("cocina")
def complete_order(order_id):
    conn = db()
    cur = conn.execute(
        "UPDATE orders SET status='Lista', completed_at=? "
        "WHERE id=? AND status='En preparación'", (now(), order_id)
    )
    conn.commit()
    conn.close()
    if cur.rowcount == 0:
        flash("Solo una orden en preparación puede marcarse como lista.", "error")
    return redirect(url_for("kitchen_panel"))

@app.post("/admin/order/<int:order_id>/deliver")
@role_required("admin")
def deliver_order(order_id):
    conn = db()
    cur = conn.execute(
        "UPDATE orders SET status='Entregada', delivered_at=? "
        "WHERE id=? AND status='Lista'", (now(), order_id)
    )
    conn.commit()
    conn.close()
    if cur.rowcount == 0:
        flash("Solo una orden lista puede marcarse como entregada.", "error")
    return redirect(url_for("admin_panel"))

@app.get("/history")
@role_required("admin")
def history():
    start = request.args.get("start", "").strip()
    end = request.args.get("end", "").strip()
    conn = db()
    query = "SELECT * FROM orders WHERE 1=1"
    params = []
    if start:
        query += (" AND DATE(created_at::timestamp) >= DATE(%s)" if conn.postgres else " AND date(created_at) >= date(?)")
        params.append(start)
    if end:
        query += (" AND DATE(created_at::timestamp) <= DATE(%s)" if conn.postgres else " AND date(created_at) <= date(?)")
        params.append(end)
    query += " ORDER BY id DESC"
    orders = conn.execute(query, params).fetchall()
    total = sum(row["total"] for row in orders)
    day_expr = "DATE(created_at::timestamp)" if conn.postgres else "date(created_at)"
    sum_expr = "ROUND(SUM(total)::numeric, 2)" if conn.postgres else "ROUND(SUM(total),2)"
    by_day = conn.execute(
        f"""SELECT {day_expr} day, COUNT(*) orders, {sum_expr} total
           FROM orders WHERE 1=1""" +
        ((" AND DATE(created_at::timestamp)>=DATE(%s)" if conn.postgres else " AND date(created_at)>=date(?)") if start else "") +
        ((" AND DATE(created_at::timestamp)<=DATE(%s)" if conn.postgres else " AND date(created_at)<=date(?)") if end else "") +
        f" GROUP BY {day_expr} ORDER BY day DESC",
        ([start] if start else []) + ([end] if end else [])
    ).fetchall()
    conn.close()
    return render_template("history.html", orders=orders, total=round(total,2), by_day=by_day,
                           start=start, end=end)

@app.get("/health")
def health():
    conn = db()
    conn.execute("SELECT 1").fetchone()
    conn.close()
    return {"status": "ok", "database": "postgresql" if app.config.get("DATABASE_URL", "").strip() else "sqlite"}

if __name__ == "__main__":
    init_db()
    app.run(debug=os.getenv("FLASK_DEBUG", "0") == "1", host="0.0.0.0", port=int(os.getenv("PORT", "5000")))