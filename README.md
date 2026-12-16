# School Library Website

A responsive website for managing a school library catalog and student loans.
The website uses a Flask API and SQLite database, so catalog and loan records
are shared between visitors to the same running server.

## Run locally

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python app.py
```

Open [http://localhost:8501](http://localhost:8501).

## Features

- Search books by title, author, ISBN, or category
- Add and remove catalog books
- Track copy availability
- Check books out to students and mark them returned
- Review active loans and library totals
- Persist records in `library.db`