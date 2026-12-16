import sqlite3
from contextlib import contextmanager
from datetime import date
from pathlib import Path

from flask import Flask, jsonify, render_template, request


app = Flask(__name__)
DB_PATH = Path(__file__).with_name("library.db")


def connect_db():
    connection = sqlite3.connect(DB_PATH)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    return connection


@contextmanager
def db_connection():
    connection = connect_db()
    try:
        with connection:
            yield connection
    finally:
        connection.close()


def initialize_database():
    with db_connection() as connection:
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS books (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                title TEXT NOT NULL,
                author TEXT NOT NULL,
                isbn TEXT,
                category TEXT,
                copies INTEGER NOT NULL DEFAULT 1,
                available INTEGER NOT NULL DEFAULT 1
            )
            """
        )
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS loans (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                book_id INTEGER NOT NULL,
                borrower TEXT NOT NULL,
                loan_date TEXT NOT NULL,
                return_date TEXT,
                returned INTEGER NOT NULL DEFAULT 0,
                FOREIGN KEY (book_id) REFERENCES books(id)
            )
            """
        )


def error(message, status):
    return jsonify({"error": message}), status


@app.get("/")
def home():
    return render_template("index.html")


@app.get("/api/books")
def list_books():
    search = request.args.get("search", "").strip()
    with db_connection() as connection:
        if search:
            pattern = f"%{search}%"
            rows = connection.execute(
                """
                SELECT * FROM books
                WHERE title LIKE ? OR author LIKE ? OR isbn LIKE ? OR category LIKE ?
                ORDER BY title COLLATE NOCASE
                """,
                (pattern, pattern, pattern, pattern),
            ).fetchall()
        else:
            rows = connection.execute(
                "SELECT * FROM books ORDER BY title COLLATE NOCASE"
            ).fetchall()
    return jsonify([dict(row) for row in rows])


@app.post("/api/books")
def add_book():
    data = request.get_json(silent=True) or {}
    if not isinstance(data, dict):
        return error("Request body must be a JSON object.", 400)
    title_value = data.get("title", "")
    author_value = data.get("author", "")
    isbn_value = data.get("isbn", "")
    category_value = data.get("category", "")
    title = title_value.strip() if isinstance(title_value, str) else ""
    author = author_value.strip() if isinstance(author_value, str) else ""
    isbn = isbn_value.strip() if isinstance(isbn_value, str) else ""
    category = category_value.strip() if isinstance(category_value, str) else ""
    copies = data.get("copies", 1)

    if not title or not author:
        return error("Title and author are required.", 400)
    if isinstance(copies, bool) or not isinstance(copies, int) or copies < 1:
        return error("Copies must be a positive whole number.", 400)

    with db_connection() as connection:
        cursor = connection.execute(
            """
            INSERT INTO books (title, author, isbn, category, copies, available)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (title, author, isbn, category, copies, copies),
        )
        book = connection.execute(
            "SELECT * FROM books WHERE id = ?", (cursor.lastrowid,)
        ).fetchone()
    return jsonify(dict(book)), 201


@app.delete("/api/books/<int:book_id>")
def remove_book(book_id):
    with db_connection() as connection:
        book = connection.execute(
            "SELECT id FROM books WHERE id = ?", (book_id,)
        ).fetchone()
        if not book:
            return error("Book not found.", 404)
        active_loan = connection.execute(
            "SELECT 1 FROM loans WHERE book_id = ? AND returned = 0",
            (book_id,),
        ).fetchone()
        if active_loan:
            return error("Return this book's active loans before deleting it.", 409)
        connection.execute("DELETE FROM loans WHERE book_id = ?", (book_id,))
        connection.execute("DELETE FROM books WHERE id = ?", (book_id,))
    return jsonify({"message": "Book deleted."})


@app.get("/api/loans")
def list_loans():
    with db_connection() as connection:
        rows = connection.execute(
            """
            SELECT loans.id, loans.book_id, loans.borrower, loans.loan_date,
                   books.title, books.author
            FROM loans
            JOIN books ON books.id = loans.book_id
            WHERE loans.returned = 0
            ORDER BY loans.loan_date DESC, loans.id DESC
            """
        ).fetchall()
    return jsonify([dict(row) for row in rows])


@app.post("/api/books/<int:book_id>/borrow")
def borrow_book(book_id):
    data = request.get_json(silent=True) or {}
    if not isinstance(data, dict):
        return error("Request body must be a JSON object.", 400)
    borrower = data.get("borrower", "")
    borrower = borrower.strip() if isinstance(borrower, str) else ""
    if not borrower:
        return error("Borrower name is required.", 400)

    with db_connection() as connection:
        book = connection.execute(
            "SELECT id, available FROM books WHERE id = ?", (book_id,)
        ).fetchone()
        if not book:
            return error("Book not found.", 404)
        if book["available"] < 1:
            return error("No copies are currently available.", 409)
        updated = connection.execute(
            "UPDATE books SET available = available - 1 WHERE id = ? AND available > 0",
            (book_id,),
        )
        if updated.rowcount != 1:
            return error("No copies are currently available.", 409)
        cursor = connection.execute(
            """
            INSERT INTO loans (book_id, borrower, loan_date)
            VALUES (?, ?, ?)
            """,
            (book_id, borrower, date.today().isoformat()),
        )
        loan = connection.execute(
            """
            SELECT loans.id, loans.book_id, loans.borrower, loans.loan_date,
                   books.title, books.author
            FROM loans JOIN books ON books.id = loans.book_id
            WHERE loans.id = ?
            """,
            (cursor.lastrowid,),
        ).fetchone()
    return jsonify(dict(loan)), 201


@app.post("/api/loans/<int:loan_id>/return")
def return_book(loan_id):
    with db_connection() as connection:
        loan = connection.execute(
            "SELECT id, book_id FROM loans WHERE id = ? AND returned = 0",
            (loan_id,),
        ).fetchone()
        if not loan:
            return error("Active loan not found.", 404)
        connection.execute(
            "UPDATE loans SET returned = 1, return_date = ? WHERE id = ?",
            (date.today().isoformat(), loan_id),
        )
        connection.execute(
            "UPDATE books SET available = available + 1 WHERE id = ?",
            (loan["book_id"],),
        )
    return jsonify({"message": "Book returned."})


@app.get("/api/stats")
def stats():
    with db_connection() as connection:
        row = connection.execute(
            "SELECT COUNT(*) AS titles, COALESCE(SUM(copies), 0) AS copies, "
            "COALESCE(SUM(available), 0) AS available FROM books"
        ).fetchone()
        active_loans = connection.execute(
            "SELECT COUNT(*) FROM loans WHERE returned = 0"
        ).fetchone()[0]
    return jsonify({**dict(row), "active_loans": active_loans})


initialize_database()


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=8501, debug=False)
