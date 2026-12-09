"""Inspect the SHOP.CO database and run basic SQLite integrity checks."""

from database import get_connection

TABLES = (
    "products",
    "users",
    "cart_items",
    "wishlist_items",
    "orders",
    "order_items",
    "contact_messages",
    "newsletter_subscribers",
)


def main():
    connection = get_connection()
    try:
        print("SHOP.CO DATABASE\n")
        integrity = connection.execute("PRAGMA integrity_check").fetchone()[0]
        foreign_key_errors = connection.execute("PRAGMA foreign_key_check").fetchall()
        print(f"SQLite integrity: {integrity}")
        print(f"Foreign-key errors: {len(foreign_key_errors)}\n")

        for table in TABLES:
            count = connection.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
            print(f"{table}: {count}")

        print("\nPRODUCTS:")
        products = connection.execute(
            "SELECT id, name, price FROM products ORDER BY name"
        ).fetchall()
        for product in products:
            print(f"- {product['name']} (${product['price']:.0f})")

        if foreign_key_errors:
            print("\nFOREIGN KEY PROBLEMS:")
            for error in foreign_key_errors:
                print(tuple(error))
    finally:
        connection.close()


if __name__ == "__main__":
    main()
