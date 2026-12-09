"""Small SQLite checks that do not require Flask or any extra package."""

import sqlite3
import tempfile
import unittest
from pathlib import Path

import database


class DatabaseTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.old_database_path = database.DATABASE_PATH
        database.DATABASE_PATH = Path(self.temp_dir.name) / "test-shopco.db"
        database.init_db()
        self.connection = database.get_connection()

    def tearDown(self):
        self.connection.close()
        database.DATABASE_PATH = self.old_database_path
        self.temp_dir.cleanup()

    def test_seed_products_are_created_once(self):
        self.assertEqual(
            self.connection.execute("SELECT COUNT(*) FROM products").fetchone()[0],
            6,
        )
        database.init_db()
        self.assertEqual(
            self.connection.execute("SELECT COUNT(*) FROM products").fetchone()[0],
            6,
        )

    def test_guest_can_save_wishlist_item_once(self):
        guest_id = "guest-test-123"
        self.connection.execute(
            "INSERT INTO wishlist_items (user_id, guest_id, product_id) VALUES (NULL, ?, ?)",
            (guest_id, "black-tee"),
        )
        self.connection.commit()

        with self.assertRaises(sqlite3.IntegrityError):
            self.connection.execute(
                "INSERT INTO wishlist_items (user_id, guest_id, product_id) VALUES (NULL, ?, ?)",
                (guest_id, "black-tee"),
            )
        self.connection.rollback()
        count = self.connection.execute(
            "SELECT COUNT(*) FROM wishlist_items WHERE guest_id = ?", (guest_id,)
        ).fetchone()[0]
        self.assertEqual(count, 1)

    def test_guest_cart_stores_owner_in_one_column(self):
        guest_id = "guest-cart-test"
        self.connection.execute(
            """INSERT INTO cart_items
               (user_id, guest_id, product_id, quantity, size, color)
               VALUES (NULL, ?, ?, 1, 'M', 'Black')""",
            (guest_id, "black-tee"),
        )
        self.connection.commit()
        row = self.connection.execute(
            "SELECT user_id, guest_id FROM cart_items WHERE guest_id = ?", (guest_id,)
        ).fetchone()
        self.assertIsNone(row["user_id"])
        self.assertEqual(row["guest_id"], guest_id)

    def test_user_and_guest_cart_items_are_separate(self):
        cursor = self.connection.execute(
            "INSERT INTO users (name, email, password_hash) VALUES (?, ?, ?)",
            ("Test User", "test@example.com", "not-a-real-password-hash"),
        )
        user_id = cursor.lastrowid
        self.connection.execute(
            """INSERT INTO cart_items
               (user_id, guest_id, product_id, quantity, size, color)
               VALUES (?, NULL, 'black-tee', 1, 'M', 'Black')""",
            (user_id,),
        )
        self.connection.execute(
            """INSERT INTO cart_items
               (user_id, guest_id, product_id, quantity, size, color)
               VALUES (NULL, 'guest-456', 'black-tee', 1, 'M', 'Black')"""
        )
        self.connection.commit()
        count = self.connection.execute("SELECT COUNT(*) FROM cart_items").fetchone()[0]
        self.assertEqual(count, 2)

    def test_migration_merges_duplicate_cart_and_wishlist_rows(self):
        self.connection.execute("DROP INDEX uq_cart_owner_variant")
        self.connection.execute("DROP INDEX uq_wishlist_owner_product")
        for quantity in (2, 3):
            self.connection.execute(
                """INSERT INTO cart_items
                   (user_id, guest_id, product_id, quantity, size, color)
                   VALUES (NULL, 'old-guest', 'black-tee', ?, 'M', 'Black')""",
                (quantity,),
            )
        for _ in range(2):
            self.connection.execute(
                """INSERT INTO wishlist_items
                   (user_id, guest_id, product_id)
                   VALUES (NULL, 'old-guest', 'black-tee')"""
            )
        self.connection.commit()

        database._remove_duplicate_rows(self.connection)
        self.connection.commit()

        cart = self.connection.execute(
            "SELECT quantity FROM cart_items WHERE guest_id = 'old-guest'"
        ).fetchall()
        wishlist = self.connection.execute(
            "SELECT product_id FROM wishlist_items WHERE guest_id = 'old-guest'"
        ).fetchall()
        self.assertEqual(len(cart), 1)
        self.assertEqual(cart[0]["quantity"], 5)
        self.assertEqual(len(wishlist), 1)

    def test_database_rejects_cart_quantity_over_limit(self):
        with self.assertRaises(sqlite3.IntegrityError):
            self.connection.execute(
                """INSERT INTO cart_items
                   (user_id, guest_id, product_id, quantity, size, color)
                   VALUES (NULL, 'guest-too-many', 'black-tee', 100, 'M', 'Black')"""
            )
        self.connection.rollback()

    def test_foreign_keys_are_enabled(self):
        self.assertEqual(
            self.connection.execute("PRAGMA foreign_keys").fetchone()[0],
            1,
        )


if __name__ == "__main__":
    unittest.main()
