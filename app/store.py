"""Mock store database (SQLite): products, orders, shipments.

Seeded on first use with realistic Indonesian shop data for the demo.
This is a demo database, not a real marketplace integration (non-goal).
"""
import json
import os
import sqlite3

DB_PATH = os.environ.get("STORE_DB", os.path.join(os.path.dirname(__file__), "store.db"))

PRODUCTS = [
    ("Kaos Oversize Hitam", 129000, 42, "Kaos oversize bahan cotton combed 30s, warna hitam."),
    ("Sepatu Sneakers Putih", 459000, 15, "Sneakers kasual putih, sol karet anti-slip."),
    ("Tas Selempang Kanvas", 189000, 0, "Tas selempang kanvas 14 inch, warna krem."),
    ("Kemeja Linen Lengan Panjang", 279000, 23, "Kemeja linen breathable, warna sage."),
    ("Celana Cargo Hitam", 249000, 8, "Celana cargo 6 kantong, bahan ripstop."),
    ("Topi Bucket Denim", 99000, 31, "Topi bucket denim washed, all size."),
]

ORDERS = [
    # order_id, customer, items, status, courier, tracking
    ("ORD-1001", "Rina", [("Kaos Oversize Hitam", 2)], "dikirim",
     "JNE REG", "JNE1234567890"),
    ("ORD-1002", "Budi", [("Sepatu Sneakers Putih", 1)], "diproses",
     "J&T Express", "-"),
    ("ORD-1003", "Sari", [("Tas Selempang Kanvas", 1)], "sampai",
     "AnterAja", "ANJ9876543210"),
    ("ORD-1004", "Dewi", [("Kemeja Linen Lengan Panjang", 1), ("Topi Bucket Denim", 1)],
     "dikirim", "SiCepat", "SCP1122334455"),
]


def _connect():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    conn = _connect()
    conn.execute(
        "CREATE TABLE IF NOT EXISTS products "
        "(id INTEGER PRIMARY KEY, name TEXT, price INTEGER, stock INTEGER, description TEXT)"
    )
    conn.execute(
        "CREATE TABLE IF NOT EXISTS orders "
        "(id TEXT PRIMARY KEY, customer TEXT, items TEXT, status TEXT, courier TEXT, tracking TEXT)"
    )
    if conn.execute("SELECT COUNT(*) FROM products").fetchone()[0] == 0:
        conn.executemany(
            "INSERT INTO products (name, price, stock, description) VALUES (?, ?, ?, ?)",
            PRODUCTS,
        )
    if conn.execute("SELECT COUNT(*) FROM orders").fetchone()[0] == 0:
        conn.executemany(
            "INSERT INTO orders (id, customer, items, status, courier, tracking) VALUES (?, ?, ?, ?, ?, ?)",
            [(o[0], o[1], json.dumps(o[2]), o[3], o[4], o[5]) for o in ORDERS],
        )
    conn.commit()
    conn.close()


def search_products(query):
    """Case-insensitive substring search over product names."""
    init_db()
    conn = _connect()
    rows = conn.execute(
        "SELECT name, price, stock, description FROM products WHERE name LIKE ?",
        ("%" + query + "%",),
    ).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def get_order(order_id):
    init_db()
    conn = _connect()
    row = conn.execute(
        "SELECT id, customer, items, status, courier, tracking FROM orders WHERE id = ?",
        (order_id.strip().upper(),),
    ).fetchone()
    conn.close()
    if not row:
        return None
    d = dict(row)
    d["items"] = json.loads(d["items"])
    return d


def order_total(order_id):
    """Order + total rupiah (sum of product price x qty). None if unknown."""
    order = get_order(order_id)
    if order is None:
        return None
    init_db()
    conn = _connect()
    total = 0
    lines = []
    for name, qty in order["items"]:
        row = conn.execute(
            "SELECT price FROM products WHERE name = ?", (name,)
        ).fetchone()
        price = row[0] if row else 0
        total += price * qty
        lines.append({"name": name, "qty": qty, "price": price})
    conn.close()
    order["lines"] = lines
    order["total"] = total
    return order
