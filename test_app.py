import tempfile
import unittest
from pathlib import Path

import app


class LibraryApiTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        app.DB_PATH = Path(self.temp_dir.name) / "test-library.db"
        app.initialize_database()
        self.client = app.app.test_client()

    def tearDown(self):
        self.temp_dir.cleanup()

    def add_book(self, copies=1):
        return self.client.post(
            "/api/books",
            json={
                "title": "The Secret Garden",
                "author": "Frances Hodgson Burnett",
                "category": "Fiction",
                "copies": copies,
            },
        )

    def test_book_checkout_and_return_updates_availability(self):
        created = self.add_book(copies=2)
        book_id = created.get_json()["id"]

        checkout = self.client.post(
            f"/api/books/{book_id}/borrow", json={"borrower": "Avery"}
        )
        self.assertEqual(checkout.status_code, 201)
        self.assertEqual(self.client.get("/api/books").get_json()[0]["available"], 1)

        returned = self.client.post(
            f"/api/loans/{checkout.get_json()['id']}/return"
        )
        self.assertEqual(returned.status_code, 200)
        self.assertEqual(self.client.get("/api/books").get_json()[0]["available"], 2)

    def test_out_of_stock_book_cannot_be_borrowed_twice(self):
        book_id = self.add_book().get_json()["id"]
        first_checkout = self.client.post(
            f"/api/books/{book_id}/borrow", json={"borrower": "Avery"}
        )
        second_checkout = self.client.post(
            f"/api/books/{book_id}/borrow", json={"borrower": "Jordan"}
        )

        self.assertEqual(first_checkout.status_code, 201)
        self.assertEqual(second_checkout.status_code, 409)

    def test_book_with_active_loan_cannot_be_deleted(self):
        book_id = self.add_book().get_json()["id"]
        self.client.post(f"/api/books/{book_id}/borrow", json={"borrower": "Avery"})

        deleted = self.client.delete(f"/api/books/{book_id}")
        self.assertEqual(deleted.status_code, 409)


if __name__ == "__main__":
    unittest.main()
