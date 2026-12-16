import sqlite3
from datetime import date
from pathlib import Path

import pandas as pd
import streamlit as st


DB_PATH = Path(__file__).with_name("library.db")


def get_connection():
    connection = sqlite3.connect(DB_PATH)
    connection.row_factory = sqlite3.Row
    return connection


def initialize_database():
    with get_connection() as connection:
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


def add_book(title, author, isbn, category, copies):
    with get_connection() as connection:
        connection.execute(
            """
            INSERT INTO books (title, author, isbn, category, copies, available)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (title.strip(), author.strip(), isbn.strip(), category.strip(), copies, copies),
        )


def delete_book(book_id):
    with get_connection() as connection:
        connection.execute("DELETE FROM books WHERE id = ?", (book_id,))


def borrow_book(book_id, borrower):
    with get_connection() as connection:
        book = connection.execute(
            "SELECT available FROM books WHERE id = ?", (book_id,)
        ).fetchone()
        if not book or book["available"] < 1:
            return False
        connection.execute(
            "UPDATE books SET available = available - 1 WHERE id = ?", (book_id,)
        )
        connection.execute(
            """
            INSERT INTO loans (book_id, borrower, loan_date)
            VALUES (?, ?, ?)
            """,
            (book_id, borrower.strip(), date.today().isoformat()),
        )
        return True


def return_book(book_id, loan_id):
    with get_connection() as connection:
        connection.execute(
            "UPDATE loans SET returned = 1, return_date = ? WHERE id = ?",
            (date.today().isoformat(), loan_id),
        )
        connection.execute(
            "UPDATE books SET available = available + 1 WHERE id = ?", (book_id,)
        )


initialize_database()

st.set_page_config(page_title="School Library", page_icon="📚", layout="wide")
st.title("📚 School Library System")

with get_connection() as connection:
    loan_table_exists = connection.execute(
        "SELECT 1 FROM sqlite_master WHERE type='table' AND name='loans'"
    ).fetchone()
    if not loan_table_exists:
        connection.execute(
            """
            CREATE TABLE loans (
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

with get_connection() as connection:
    books = connection.execute(
        "SELECT * FROM books ORDER BY title COLLATE NOCASE"
    ).fetchall()

tab_catalog, tab_loans, tab_add = st.tabs(["Catalog", "Loans", "Add a book"])

with tab_catalog:
    search = st.text_input("Search title, author, ISBN, or category")

    filtered = [
        dict(book)
        for book in books
        if not search
        or search.lower()
        in " ".join(
            str(book[column] or "")
            for column in ("title", "author", "isbn", "category")
        ).lower()
    ]

    col1, col2, col3 = st.columns(3)
    col1.metric("Book titles", len(books))
    col2.metric("Total copies", sum(book["copies"] for book in books))
    col3.metric(
        "Available copies", sum(book["available"] for book in books)
    )

    if filtered:
        st.dataframe(
            pd.DataFrame(filtered).drop(columns=["id"]),
            use_container_width=True,
            hide_index=True,
        )

        selected_id = st.selectbox(
            "Select a book",
            options=[book["id"] for book in filtered],
            format_func=lambda book_id: next(
                f'{book["title"]} — {book["author"]}'
                for book in filtered
                if book["id"] == book_id
            ),
        )

        selected = next(book for book in filtered if book["id"] == selected_id)
        action_col1, action_col2 = st.columns(2)

        with action_col1:
            borrower = st.text_input("Borrower name")
            if st.button("Borrow", disabled=selected["available"] < 1):
                if borrower.strip():
                    if borrow_book(selected_id, borrower):
                        st.success("Book borrowed.")
                        st.rerun()
                    else:
                        st.error("No copies are currently available.")
                else:
                    st.warning("Enter the borrower name.")

        with action_col2:
            if st.button("Delete book", type="secondary"):
                delete_book(selected_id)
                st.success("Book deleted.")
                st.rerun()
    else:
        st.info("No books found.")

with tab_loans:
    with get_connection() as connection:
        active_loans = connection.execute(
            """
            SELECT loans.id, loans.book_id, loans.borrower, loans.loan_date,
                   books.title, books.author
            FROM loans
            JOIN books ON books.id = loans.book_id
            WHERE loans.returned = 0
            ORDER BY loans.loan_date DESC
            """
        ).fetchall()

    st.subheader("Active loans")
    if active_loans:
        loan_rows = [dict(loan) for loan in active_loans]
        st.dataframe(
            pd.DataFrame(loan_rows).drop(columns=["id", "book_id"]),
            use_container_width=True,
            hide_index=True,
        )

        loan_id = st.selectbox(
            "Select an active loan",
            options=[loan["id"] for loan in active_loans],
            format_func=lambda item_id: next(
                f'{loan["borrower"]} — {loan["title"]}'
                for loan in active_loans
                if loan["id"] == item_id
            ),
        )
        loan = next(loan for loan in active_loans if loan["id"] == loan_id)
        if st.button("Mark as returned"):
            return_book(loan["book_id"], loan_id)
            st.success("Book returned.")
            st.rerun()
    else:
        st.info("There are no active loans.")

with tab_add:
    with st.form("add_book_form", clear_on_submit=True):
        title = st.text_input("Title")
        author = st.text_input("Author")
        isbn = st.text_input("ISBN")
        category = st.text_input("Category")
        copies = st.number_input("Number of copies", min_value=1, step=1)

        if st.form_submit_button("Add book", type="primary"):
            if title.strip() and author.strip():
                add_book(title, author, isbn, category, int(copies))
                st.success("Book added.")
            else:
                st.warning("Title and author are required.")
