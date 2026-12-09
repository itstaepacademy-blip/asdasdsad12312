"""Flask backend for SHOP.CO. Products, accounts, carts and orders use SQLite."""

import json
import os
import re
import sqlite3
import uuid
from datetime import timedelta
from pathlib import Path

from flask import Flask, abort, jsonify, request, send_from_directory, session
from werkzeug.security import check_password_hash, generate_password_hash

from database import DATABASE_PATH, get_connection, init_db, product_to_dict

BASE_DIR = Path(__file__).resolve().parent
app = Flask(__name__, static_folder="assets", static_url_path="/assets")
app.config.update(
    SECRET_KEY=os.environ.get("SHOPCO_SECRET_KEY", "shopco-local-development-key-change-before-deploy"),
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE="Lax",
    SESSION_COOKIE_SECURE=os.environ.get("SHOPCO_HTTPS", "0") == "1",
    PERMANENT_SESSION_LIFETIME=timedelta(days=14),
    MAX_CONTENT_LENGTH=1 * 1024 * 1024,
)


# ---------- Shared database helpers ----------


def json_error(message, status=400):
    return jsonify({"error": message}), status


@app.errorhandler(413)
def request_too_large(_error):
    return json_error("The submitted data is too large.", 413)


@app.errorhandler(404)
def page_not_found(_error):
    if request.path.startswith("/api/"):
        return json_error("API endpoint not found.", 404)
    return "Page not found", 404


def get_owner(connection):
    """Return the current cart/wishlist owner (registered user or guest)."""
    user_id = session.get("user_id")
    if user_id:
        user = connection.execute("SELECT id FROM users WHERE id = ?", (user_id,)).fetchone()
        if user:
            return "user_id", user["id"]
        session.pop("user_id", None)

    guest_id = session.get("guest_id")
    if not guest_id:
        guest_id = str(uuid.uuid4())
        session["guest_id"] = guest_id
    session.permanent = True
    return "guest_id", guest_id


def owner_where(owner_column):
    """Build a WHERE clause for one of the two supported cart owners."""
    if owner_column == "user_id":
        return "user_id = ? AND guest_id IS NULL"
    if owner_column == "guest_id":
        return "guest_id = ? AND user_id IS NULL"
    raise ValueError("Unsupported owner column")


def get_user(connection):
    user_id = session.get("user_id")
    if not user_id:
        return None
    row = connection.execute(
        "SELECT id, name, email, created_at FROM users WHERE id = ?", (user_id,)
    ).fetchone()
    if not row:
        session.pop("user_id", None)
        return None
    return dict(row)


def get_products(connection):
    rows = connection.execute("SELECT * FROM products ORDER BY rowid").fetchall()
    return [product_to_dict(row) for row in rows]


def get_cart(connection, owner_column, owner_id):
    rows = connection.execute(
        f"""
        SELECT cart_items.id AS cart_item_id, cart_items.product_id AS id,
               cart_items.quantity AS qty, cart_items.size, cart_items.color
        FROM cart_items
        WHERE {owner_where(owner_column)}
        ORDER BY cart_items.id
        """,
        (owner_id,),
    ).fetchall()
    return [dict(row) for row in rows]


def get_wishlist(connection, owner_column, owner_id):
    rows = connection.execute(
        f"SELECT product_id FROM wishlist_items WHERE {owner_where(owner_column)} ORDER BY id",
        (owner_id,),
    ).fetchall()
    return [row["product_id"] for row in rows]


def order_to_dict(connection, order_row):
    if not order_row:
        return None
    order = dict(order_row)
    rows = connection.execute(
        """SELECT product_id AS id, product_name AS name, price, image,
                  quantity AS qty, size, color
           FROM order_items WHERE order_id = ? ORDER BY id""",
        (order["id"],),
    ).fetchall()
    order["items"] = [dict(row) for row in rows]
    order["date"] = order.pop("created_at")
    order["customer"] = {"name": order.pop("customer_name"), "email": order["email"]}
    return order


def get_user_orders(connection, user_id):
    if not user_id:
        return []
    rows = connection.execute(
        "SELECT * FROM orders WHERE user_id = ? ORDER BY created_at DESC, rowid DESC",
        (user_id,),
    ).fetchall()
    return [order_to_dict(connection, row) for row in rows]


def merge_guest_data(connection, user_id, guest_id):
    """Move a visitor's cart and wishlist into their account after sign-in."""
    if not guest_id:
        return

    guest_cart = connection.execute(
        "SELECT * FROM cart_items WHERE guest_id = ? AND user_id IS NULL", (guest_id,)
    ).fetchall()
    for item in guest_cart:
        saved = connection.execute(
            """SELECT id, quantity FROM cart_items
               WHERE user_id = ? AND guest_id IS NULL AND product_id = ? AND size = ? AND color = ?""",
            (user_id, item["product_id"], item["size"], item["color"]),
        ).fetchone()
        if saved:
            connection.execute(
                "UPDATE cart_items SET quantity = ? WHERE id = ?",
                (min(saved["quantity"] + item["quantity"], 99), saved["id"]),
            )
            connection.execute("DELETE FROM cart_items WHERE id = ?", (item["id"],))
        else:
            connection.execute(
                "UPDATE cart_items SET user_id = ?, guest_id = NULL WHERE id = ?",
                (user_id, item["id"]),
            )

    guest_wishlist = connection.execute(
        "SELECT product_id FROM wishlist_items WHERE guest_id = ? AND user_id IS NULL",
        (guest_id,),
    ).fetchall()
    for item in guest_wishlist:
        exists = connection.execute(
            "SELECT id FROM wishlist_items WHERE user_id = ? AND product_id = ?",
            (user_id, item["product_id"]),
        ).fetchone()
        if not exists:
            connection.execute(
                "INSERT INTO wishlist_items (user_id, guest_id, product_id) VALUES (?, NULL, ?)",
                (user_id, item["product_id"]),
            )

    connection.execute("DELETE FROM wishlist_items WHERE guest_id = ?", (guest_id,))
    connection.commit()
    session.pop("guest_id", None)


# ---------- Basic pages ----------


@app.get("/")
def home():
    return send_from_directory(BASE_DIR, "index.html")


@app.get("/health")
def health():
    return jsonify({"status": "ok", "database": DATABASE_PATH.name})


@app.get("/<path:filename>")
def pages(filename):
    # Only public frontend files are served. The SQLite database is never exposed.
    allowed = {"style.css", "app.js", "README.md"}
    if filename in allowed or (filename.endswith(".html") and "/" not in filename):
        file_path = BASE_DIR / filename
        if file_path.is_file():
            return send_from_directory(BASE_DIR, filename)
    abort(404)


# ---------- Store data API ----------


@app.get("/api/state")
def api_state():
    connection = get_connection()
    owner_column, owner_id = get_owner(connection)
    user = get_user(connection)
    orders = get_user_orders(connection, user["id"] if user else None)
    last_order = None
    last_order_id = session.get("last_order_id")
    if last_order_id:
        row = connection.execute("SELECT * FROM orders WHERE id = ?", (last_order_id,)).fetchone()
        last_order = order_to_dict(connection, row)
    response = {
        "products": get_products(connection),
        "cart": get_cart(connection, owner_column, owner_id),
        "wishlist": get_wishlist(connection, owner_column, owner_id),
        "user": user,
        "orders": orders,
        "last_order": last_order,
    }
    connection.close()
    return jsonify(response)


@app.get("/api/products")
def api_products():
    connection = get_connection()
    products = get_products(connection)
    connection.close()
    return jsonify(products)


@app.get("/api/products/<product_id>")
def api_product(product_id):
    connection = get_connection()
    row = connection.execute("SELECT * FROM products WHERE id = ?", (product_id,)).fetchone()
    connection.close()
    if not row:
        return json_error("Product not found.", 404)
    return jsonify(product_to_dict(row))


# ---------- Cart API ----------


@app.get("/api/cart")
def api_get_cart():
    connection = get_connection()
    owner_column, owner_id = get_owner(connection)
    cart = get_cart(connection, owner_column, owner_id)
    connection.close()
    return jsonify(cart)


@app.post("/api/cart")
def api_add_cart():
    data = request.get_json(silent=True) or {}
    product_id = str(data.get("id", ""))
    size = str(data.get("size", "M"))[:10]
    color = str(data.get("color", ""))[:50]
    try:
        quantity = int(data.get("qty", 1))
    except (TypeError, ValueError):
        return json_error("Quantity must be a number.")
    if quantity < 1 or quantity > 99:
        return json_error("Quantity must be between 1 and 99.")

    connection = get_connection()
    connection.execute("BEGIN IMMEDIATE")
    product = connection.execute("SELECT * FROM products WHERE id = ?", (product_id,)).fetchone()
    if not product:
        connection.close()
        return json_error("Product not found.", 404)

    owner_column, owner_id = get_owner(connection)
    if size not in json.loads(product["sizes_json"]):
        connection.close()
        return json_error("This size is not available for the selected product.")
    if not color:
        color = product["color"]

    row = connection.execute(
        f"""SELECT id, quantity FROM cart_items
            WHERE {owner_where(owner_column)} AND product_id = ? AND size = ? AND color = ?""",
        (owner_id, product_id, size, color),
    ).fetchone()
    if row:
        new_quantity = row["quantity"] + quantity
        if new_quantity > 99:
            connection.close()
            return json_error("You cannot add more than 99 of one item.")
        connection.execute("UPDATE cart_items SET quantity = ? WHERE id = ?", (new_quantity, row["id"]))
    else:
        # Keep the owner columns explicit. Building this dynamically used to
        # produce "guest_id, guest_id" for visitors and broke the heart/cart UI.
        connection.execute(
            """INSERT INTO cart_items
               (user_id, guest_id, product_id, quantity, size, color)
               VALUES (?, ?, ?, ?, ?, ?)""",
            (
                owner_id if owner_column == "user_id" else None,
                owner_id if owner_column == "guest_id" else None,
                product_id, quantity, size, color,
            ),
        )
    connection.commit()
    cart = get_cart(connection, owner_column, owner_id)
    connection.close()
    return jsonify({"cart": cart, "message": "Added to cart."})


@app.patch("/api/cart/<int:item_id>")
def api_update_cart(item_id):
    data = request.get_json(silent=True) or {}
    try:
        quantity = int(data.get("qty", 1))
    except (TypeError, ValueError):
        return json_error("Quantity must be a number.")
    if quantity < 0 or quantity > 99:
        return json_error("Quantity must be between 0 and 99.")

    connection = get_connection()
    owner_column, owner_id = get_owner(connection)
    if quantity == 0:
        connection.execute(
            f"DELETE FROM cart_items WHERE id = ? AND {owner_where(owner_column)}",
            (item_id, owner_id),
        )
    else:
        connection.execute(
            f"UPDATE cart_items SET quantity = ? WHERE id = ? AND {owner_where(owner_column)}",
            (quantity, item_id, owner_id),
        )
    connection.commit()
    cart = get_cart(connection, owner_column, owner_id)
    connection.close()
    return jsonify(cart)


@app.delete("/api/cart/<int:item_id>")
def api_remove_cart(item_id):
    connection = get_connection()
    owner_column, owner_id = get_owner(connection)
    connection.execute(
        f"DELETE FROM cart_items WHERE id = ? AND {owner_where(owner_column)}",
        (item_id, owner_id),
    )
    connection.commit()
    cart = get_cart(connection, owner_column, owner_id)
    connection.close()
    return jsonify(cart)


@app.delete("/api/cart")
def api_clear_cart():
    connection = get_connection()
    owner_column, owner_id = get_owner(connection)
    connection.execute(f"DELETE FROM cart_items WHERE {owner_where(owner_column)}", (owner_id,))
    connection.commit()
    connection.close()
    return jsonify({"message": "Cart cleared."})


# ---------- Wishlist API ----------


@app.get("/api/wishlist")
def api_get_wishlist():
    connection = get_connection()
    owner_column, owner_id = get_owner(connection)
    saved = get_wishlist(connection, owner_column, owner_id)
    connection.close()
    return jsonify(saved)


@app.post("/api/wishlist")
def api_toggle_wishlist():
    data = request.get_json(silent=True) or {}
    product_id = str(data.get("id", ""))
    connection = get_connection()
    # Make the read-then-toggle operation atomic for repeated taps.
    connection.execute("BEGIN IMMEDIATE")
    product = connection.execute("SELECT id FROM products WHERE id = ?", (product_id,)).fetchone()
    if not product:
        connection.close()
        return json_error("Product not found.", 404)
    owner_column, owner_id = get_owner(connection)
    existing = connection.execute(
        f"SELECT id FROM wishlist_items WHERE {owner_where(owner_column)} AND product_id = ?",
        (owner_id, product_id),
    ).fetchone()
    if existing:
        connection.execute(
            f"DELETE FROM wishlist_items WHERE id = ? AND {owner_where(owner_column)}",
            (existing["id"], owner_id),
        )
        message = "Removed from wishlist."
    else:
        # Both owner columns are always present; exactly one is NULL.
        connection.execute(
            """INSERT OR IGNORE INTO wishlist_items
               (user_id, guest_id, product_id) VALUES (?, ?, ?)""",
            (
                owner_id if owner_column == "user_id" else None,
                owner_id if owner_column == "guest_id" else None,
                product_id,
            ),
        )
        message = "Added to wishlist."
    connection.commit()
    saved = get_wishlist(connection, owner_column, owner_id)
    connection.close()
    return jsonify({"wishlist": saved, "is_saved": product_id in saved, "message": message})


# ---------- Account API ----------


@app.post("/api/register")
def api_register():
    data = request.get_json(silent=True) or {}
    name = str(data.get("name", "")).strip()
    email = str(data.get("email", "")).strip().lower()
    password = str(data.get("password", ""))
    if len(name) < 2 or len(name) > 100:
        return json_error("Your name must contain between 2 and 100 characters.")
    if len(email) > 254 or not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email):
        return json_error("Enter a valid email address.")
    if len(password) < 6:
        return json_error("Password must contain at least 6 characters.")
    if len(password) > 128:
        return json_error("Password must contain no more than 128 characters.")

    connection = get_connection()
    try:
        cursor = connection.execute(
            "INSERT INTO users (name, email, password_hash) VALUES (?, ?, ?)",
            (name, email, generate_password_hash(password)),
        )
        connection.commit()
        user_id = cursor.lastrowid
    except sqlite3.IntegrityError:
        connection.close()
        return json_error("An account with this email already exists.", 409)

    guest_id = session.get("guest_id")
    merge_guest_data(connection, user_id, guest_id)
    session.clear()
    session["user_id"] = user_id
    session.permanent = True
    user = get_user(connection)
    connection.close()
    return jsonify({"user": user, "message": "Account created."}), 201


@app.post("/api/login")
def api_login():
    data = request.get_json(silent=True) or {}
    email = str(data.get("email", "")).strip().lower()
    password = str(data.get("password", ""))
    if not email or len(email) > 254 or len(password) > 128:
        return json_error("Email or password is invalid.", 401)
    connection = get_connection()
    user = connection.execute("SELECT * FROM users WHERE email = ? COLLATE NOCASE", (email,)).fetchone()
    if not user or not check_password_hash(user["password_hash"], password):
        connection.close()
        return json_error("Email or password is incorrect.", 401)

    merge_guest_data(connection, user["id"], session.get("guest_id"))
    session.clear()
    session["user_id"] = user["id"]
    session.permanent = True
    public_user = get_user(connection)
    connection.close()
    return jsonify({"user": public_user, "message": "Signed in."})


@app.post("/api/logout")
def api_logout():
    session.clear()
    return jsonify({"message": "Signed out."})


@app.get("/api/orders")
def api_orders():
    connection = get_connection()
    user = get_user(connection)
    if not user:
        connection.close()
        return json_error("Sign in to view your orders.", 401)
    orders = get_user_orders(connection, user["id"])
    connection.close()
    return jsonify(orders)


@app.post("/api/orders")
def api_create_order():
    data = request.get_json(silent=True) or {}
    required_fields = ["firstName", "lastName", "email", "address", "city", "zip", "phone"]
    values = {field: str(data.get(field, "")).strip() for field in required_fields}
    if any(not values[field] for field in required_fields):
        return json_error("Fill in all shipping fields.")

    if any(len(values[field]) > limit for field, limit in {
        "firstName": 80, "lastName": 80, "email": 254, "address": 250,
        "city": 100, "zip": 20, "phone": 40,
    }.items()):
        return json_error("One or more shipping fields are too long.")

    email = values["email"].lower()
    if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email):
        return json_error("Enter a valid email address.")

    payment_method = str(data.get("payment", "Card"))
    if payment_method not in {"Card", "Cash on delivery"}:
        return json_error("Choose a valid payment method.")

    connection = get_connection()
    try:
        # Lock the write transaction so two rapid submits cannot create
        # two orders from the same cart at the same time.
        connection.execute("BEGIN IMMEDIATE")
        owner_column, owner_id = get_owner(connection)
        cart = connection.execute(
            f"""SELECT cart_items.*, products.name, products.price, products.image
                FROM cart_items JOIN products ON products.id = cart_items.product_id
                WHERE {owner_where(owner_column)} ORDER BY cart_items.id""",
            (owner_id,),
        ).fetchall()
        if not cart:
            connection.rollback()
            return json_error("Your cart is empty.")

        subtotal = round(sum(row["price"] * row["quantity"] for row in cart), 2)
        delivery = 0 if subtotal >= 200 else 10
        total = round(subtotal + delivery, 2)
        order_id = "SC" + uuid.uuid4().hex[:8].upper()
        customer_name = f"{values['firstName']} {values['lastName']}".strip()
        user = get_user(connection)
        user_id = user["id"] if user else None

        connection.execute(
            """INSERT INTO orders
               (id, user_id, customer_name, email, address, city, postal_code, phone,
                payment_method, subtotal, delivery, total, status)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (order_id, user_id, customer_name, email, values["address"],
             values["city"], values["zip"], values["phone"],
             payment_method, subtotal, delivery, total, "Processing"),
        )

        for item in cart:
            connection.execute(
                """INSERT INTO order_items
                   (order_id, product_id, product_name, price, image, quantity, size, color)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
                (order_id, item["product_id"], item["name"], item["price"], item["image"],
                 item["quantity"], item["size"], item["color"]),
            )

        connection.execute(
            f"DELETE FROM cart_items WHERE {owner_where(owner_column)}", (owner_id,)
        )
        connection.commit()
        session["last_order_id"] = order_id
        order_row = connection.execute(
            "SELECT * FROM orders WHERE id = ?", (order_id,)
        ).fetchone()
        order = order_to_dict(connection, order_row)
        return jsonify({"order": order, "message": "Order saved to SQLite."}), 201
    except Exception:
        connection.rollback()
        app.logger.exception("Could not create an order")
        return json_error("The order could not be saved. Please try again.", 500)
    finally:
        connection.close()


@app.get("/api/orders/latest")
def api_latest_order():
    order_id = session.get("last_order_id")
    if not order_id:
        return jsonify(None)
    connection = get_connection()
    row = connection.execute("SELECT * FROM orders WHERE id = ?", (order_id,)).fetchone()
    order = order_to_dict(connection, row)
    connection.close()
    return jsonify(order)


# ---------- Contact and newsletter forms ----------


@app.post("/api/contact")
def api_contact():
    data = request.get_json(silent=True) or {}
    name = str(data.get("name", "")).strip()
    email = str(data.get("email", "")).strip().lower()
    subject = str(data.get("subject", "Other")).strip()
    message = str(data.get("message", "")).strip()
    if not name or not message or not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email):
        return json_error("Fill in your name, a valid email and the message.")
    if len(name) > 100 or len(email) > 254 or len(subject) > 120 or len(message) > 5000:
        return json_error("One or more fields are too long.")
    connection = get_connection()
    connection.execute(
        "INSERT INTO contact_messages (name, email, subject, message) VALUES (?, ?, ?, ?)",
        (name, email, subject, message),
    )
    connection.commit()
    connection.close()
    return jsonify({"message": "Your message has been saved."}), 201


@app.post("/api/newsletter")
def api_newsletter():
    data = request.get_json(silent=True) or {}
    email = str(data.get("email", "")).strip().lower()
    if len(email) > 254 or not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email):
        return json_error("Enter a valid email address.")
    connection = get_connection()
    try:
        connection.execute("INSERT INTO newsletter_subscribers (email) VALUES (?)", (email,))
        connection.commit()
    except sqlite3.IntegrityError:
        connection.close()
        return jsonify({"message": "This email is already subscribed."})
    connection.close()
    return jsonify({"message": "Thanks for subscribing!"}), 201


init_db()


if __name__ == "__main__":
    print("SHOP.CO is running at http://127.0.0.1:5000")
    app.run(debug=os.environ.get("FLASK_DEBUG", "0") == "1")
