"""Database helpers and SQLite schema for the SHOP.CO demo store."""

import json
import os
import sqlite3
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
DATABASE_PATH = Path(os.environ.get("SHOPCO_DB_PATH", BASE_DIR / "shopco.db")).resolve()

PRODUCTS = [
    {
        "id": "black-tee",
        "name": "T-shirt with Tape Details",
        "category": "T-shirts",
        "price": 180,
        "old_price": None,
        "rating": 4.5,
        "rating_image": "rating-45.png",
        "image": "product-black-tshirt.png",
        "color": "Black",
        "sizes": ["XS", "S", "M", "L", "XL"],
        "description": "A clean everyday T-shirt with subtle tape details. Easy to style with your favourite jeans or shorts.",
        "tag": "New",
    },
    {
        "id": "skinny-jeans",
        "name": "Skinny Fit Jeans",
        "category": "Jeans",
        "price": 145,
        "old_price": None,
        "rating": 3.5,
        "rating_image": "rating-35.png",
        "image": "product-jeans.png",
        "color": "Blue",
        "sizes": ["XS", "S", "M", "L", "XL"],
        "description": "Classic blue denim with a slim silhouette. A versatile piece for casual everyday outfits.",
        "tag": "New",
    },
    {
        "id": "checkered-shirt",
        "name": "Checkered Shirt",
        "category": "Shirts",
        "price": 80,
        "old_price": 100,
        "rating": 4.5,
        "rating_image": "rating-45-alt.png",
        "image": "product-checkered-shirt.png",
        "color": "Red / Navy",
        "sizes": ["S", "M", "L", "XL"],
        "description": "A timeless checkered shirt that adds a relaxed touch to your daily look.",
        "tag": "Sale",
    },
    {
        "id": "striped-shirt",
        "name": "Vertical Striped Shirt",
        "category": "Shirts",
        "price": 145,
        "old_price": None,
        "rating": 5.0,
        "rating_image": "rating-50.png",
        "image": "product-striped-shirt.png",
        "color": "Green / White",
        "sizes": ["S", "M", "L", "XL"],
        "description": "A smart striped shirt with a fresh colour palette. Wear it tucked in or loose.",
        "tag": "Best seller",
    },
    {
        "id": "graphic-tee",
        "name": "Courage Graphic T-shirt",
        "category": "T-shirts",
        "price": 80,
        "old_price": None,
        "rating": 4.0,
        "rating_image": "rating-40.png",
        "image": "product-orange-tshirt.png",
        "color": "Orange",
        "sizes": ["XS", "S", "M", "L", "XL"],
        "description": "A comfortable graphic tee made for relaxed days and effortless outfits.",
        "tag": "Popular",
    },
    {
        "id": "bermuda-shorts",
        "name": "Loose Fit Bermuda Shorts",
        "category": "Shorts",
        "price": 180,
        "old_price": 220,
        "rating": 3.0,
        "rating_image": "rating-30.png",
        "image": "product-bermuda-shorts.png",
        "color": "Blue",
        "sizes": ["S", "M", "L", "XL"],
        "description": "Relaxed fit shorts with a classic denim look. A simple choice for warmer days.",
        "tag": "Sale",
    },
]


def get_connection():
    """Return a configured SQLite connection."""
    DATABASE_PATH.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(DATABASE_PATH, timeout=10)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    connection.execute("PRAGMA busy_timeout = 10000")
    return connection


def _remove_duplicate_rows(connection):
    """Merge duplicate cart variants and remove duplicate wishlist entries."""
    cart_groups = connection.execute(
        """SELECT MIN(id) AS keep_id, SUM(quantity) AS total_quantity
           FROM cart_items
           GROUP BY COALESCE(user_id, -1), COALESCE(guest_id, ''),
                    product_id, size, color
           HAVING COUNT(*) > 1"""
    ).fetchall()

    for group in cart_groups:
        connection.execute(
            "UPDATE cart_items SET quantity = ? WHERE id = ?",
            (min(int(group["total_quantity"]), 99), group["keep_id"]),
        )
        connection.execute(
            """DELETE FROM cart_items
               WHERE id <> ?
                 AND COALESCE(user_id, -1) = COALESCE(
                     (SELECT user_id FROM cart_items WHERE id = ?), -1)
                 AND COALESCE(guest_id, '') = COALESCE(
                     (SELECT guest_id FROM cart_items WHERE id = ?), '')
                 AND product_id = (SELECT product_id FROM cart_items WHERE id = ?)
                 AND size = (SELECT size FROM cart_items WHERE id = ?)
                 AND color = (SELECT color FROM cart_items WHERE id = ?)""",
            (group["keep_id"],) * 6,
        )

    connection.execute(
        """DELETE FROM wishlist_items
           WHERE id NOT IN (
               SELECT MIN(id) FROM wishlist_items
               GROUP BY COALESCE(user_id, -1), COALESCE(guest_id, ''), product_id
           )"""
    )


def init_db():
    """Create the schema, add indexes, migrate older copies and seed products."""
    connection = get_connection()
    try:
        connection.execute("PRAGMA journal_mode = WAL")
        connection.executescript(
            """
            CREATE TABLE IF NOT EXISTS products (
                id TEXT PRIMARY KEY,
                name TEXT NOT NULL,
                category TEXT NOT NULL,
                price REAL NOT NULL CHECK(price >= 0),
                old_price REAL,
                rating REAL NOT NULL DEFAULT 0 CHECK(rating >= 0 AND rating <= 5),
                rating_image TEXT,
                image TEXT NOT NULL,
                color TEXT NOT NULL,
                sizes_json TEXT NOT NULL,
                description TEXT NOT NULL,
                tag TEXT
            );

            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                email TEXT NOT NULL UNIQUE COLLATE NOCASE,
                password_hash TEXT NOT NULL,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            );

            CREATE TABLE IF NOT EXISTS cart_items (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER REFERENCES users(id) ON DELETE CASCADE,
                guest_id TEXT,
                product_id TEXT NOT NULL REFERENCES products(id),
                quantity INTEGER NOT NULL CHECK(quantity > 0 AND quantity <= 99),
                size TEXT NOT NULL,
                color TEXT NOT NULL,
                CHECK ((user_id IS NOT NULL AND guest_id IS NULL) OR
                       (user_id IS NULL AND guest_id IS NOT NULL))
            );

            CREATE TABLE IF NOT EXISTS wishlist_items (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER REFERENCES users(id) ON DELETE CASCADE,
                guest_id TEXT,
                product_id TEXT NOT NULL REFERENCES products(id),
                CHECK ((user_id IS NOT NULL AND guest_id IS NULL) OR
                       (user_id IS NULL AND guest_id IS NOT NULL))
            );

            CREATE TABLE IF NOT EXISTS orders (
                id TEXT PRIMARY KEY,
                user_id INTEGER REFERENCES users(id) ON DELETE SET NULL,
                customer_name TEXT NOT NULL,
                email TEXT NOT NULL,
                address TEXT NOT NULL,
                city TEXT NOT NULL,
                postal_code TEXT NOT NULL,
                phone TEXT NOT NULL,
                payment_method TEXT NOT NULL,
                subtotal REAL NOT NULL CHECK(subtotal >= 0),
                delivery REAL NOT NULL CHECK(delivery >= 0),
                total REAL NOT NULL CHECK(total >= 0),
                status TEXT NOT NULL DEFAULT 'Processing',
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            );

            CREATE TABLE IF NOT EXISTS order_items (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                order_id TEXT NOT NULL REFERENCES orders(id) ON DELETE CASCADE,
                product_id TEXT REFERENCES products(id) ON DELETE SET NULL,
                product_name TEXT NOT NULL,
                price REAL NOT NULL CHECK(price >= 0),
                image TEXT NOT NULL,
                quantity INTEGER NOT NULL CHECK(quantity > 0),
                size TEXT NOT NULL,
                color TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS contact_messages (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                email TEXT NOT NULL,
                subject TEXT NOT NULL,
                message TEXT NOT NULL,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            );

            CREATE TABLE IF NOT EXISTS newsletter_subscribers (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                email TEXT NOT NULL UNIQUE COLLATE NOCASE,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            );
            """
        )

        # Add indexes and de-duplicate older databases before unique indexes.
        connection.execute("CREATE INDEX IF NOT EXISTS idx_cart_user ON cart_items(user_id)")
        connection.execute("CREATE INDEX IF NOT EXISTS idx_cart_guest ON cart_items(guest_id)")
        connection.execute("CREATE INDEX IF NOT EXISTS idx_wishlist_user ON wishlist_items(user_id)")
        connection.execute("CREATE INDEX IF NOT EXISTS idx_wishlist_guest ON wishlist_items(guest_id)")
        connection.execute("CREATE INDEX IF NOT EXISTS idx_orders_user_date ON orders(user_id, created_at)")
        connection.execute("CREATE INDEX IF NOT EXISTS idx_order_items_order ON order_items(order_id)")
        _remove_duplicate_rows(connection)
        # Older downloaded databases may not have the newer table CHECK.
        # Normalize their existing quantities and enforce the same rule with triggers.
        connection.execute("UPDATE cart_items SET quantity = 99 WHERE quantity > 99")
        connection.execute(
            """CREATE TRIGGER IF NOT EXISTS trg_cart_quantity_insert
               BEFORE INSERT ON cart_items
               WHEN NEW.quantity < 1 OR NEW.quantity > 99
               BEGIN
                   SELECT RAISE(ABORT, 'cart quantity must be between 1 and 99');
               END"""
        )
        connection.execute(
            """CREATE TRIGGER IF NOT EXISTS trg_cart_quantity_update
               BEFORE UPDATE OF quantity ON cart_items
               WHEN NEW.quantity < 1 OR NEW.quantity > 99
               BEGIN
                   SELECT RAISE(ABORT, 'cart quantity must be between 1 and 99');
               END"""
        )
        connection.execute(
            """CREATE UNIQUE INDEX IF NOT EXISTS uq_cart_owner_variant
               ON cart_items(COALESCE(user_id, -1), COALESCE(guest_id, ''),
                             product_id, size, color)"""
        )
        connection.execute(
            """CREATE UNIQUE INDEX IF NOT EXISTS uq_wishlist_owner_product
               ON wishlist_items(COALESCE(user_id, -1), COALESCE(guest_id, ''), product_id)"""
        )

        for product in PRODUCTS:
            connection.execute(
                """INSERT OR IGNORE INTO products
                   (id, name, category, price, old_price, rating, rating_image,
                    image, color, sizes_json, description, tag)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (
                    product["id"], product["name"], product["category"],
                    product["price"], product["old_price"], product["rating"],
                    product["rating_image"], product["image"], product["color"],
                    json.dumps(product["sizes"]), product["description"], product["tag"],
                ),
            )

        connection.execute("PRAGMA user_version = 3")
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()


def product_to_dict(row):
    """Convert a product row into the JSON structure used by the browser."""
    return {
        "id": row["id"],
        "name": row["name"],
        "category": row["category"],
        "price": row["price"],
        "oldPrice": row["old_price"],
        "rating": str(row["rating"]),
        "ratingImage": row["rating_image"],
        "image": row["image"],
        "color": row["color"],
        "sizes": json.loads(row["sizes_json"]),
        "description": row["description"],
        "tag": row["tag"],
    }
