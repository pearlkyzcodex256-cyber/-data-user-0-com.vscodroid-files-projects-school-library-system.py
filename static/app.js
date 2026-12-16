const state = { books: [], loans: [], stats: {}, selectedBook: null };
const bookGrid = document.querySelector("#book-grid");
const searchInput = document.querySelector("#book-search");
const addDialog = document.querySelector("#add-book-dialog");
const borrowDialog = document.querySelector("#borrow-dialog");

async function api(url, options = {}) {
  const response = await fetch(url, {
    headers: { "Content-Type": "application/json", ...options.headers },
    ...options,
  });
  const payload = await response.json();
  if (!response.ok) throw new Error(payload.error || "Something went wrong.");
  return payload;
}

function showToast(message, isError = false) {
  const toast = document.createElement("div");
  toast.className = `toast${isError ? " error" : ""}`;
  toast.textContent = message;
  document.querySelector("#toast-region").append(toast);
  window.setTimeout(() => toast.remove(), 3200);
}

function setText(selector, value) {
  document.querySelector(selector).textContent = value;
}

function updateStats() {
  setText("#stat-titles", state.stats.titles ?? 0);
  setText("#stat-copies", state.stats.copies ?? 0);
  setText("#stat-available", state.stats.available ?? 0);
  setText("#stat-loans", state.stats.active_loans ?? 0);
  setText("#loan-nav-count", state.stats.active_loans ?? 0);
  setText("#loan-total", `${state.loans.length} active`);
  setText("#result-count", state.books.length);
}

function createBookCard(book) {
  const card = document.createElement("article");
  card.className = "book-card";

  const top = document.createElement("div");
  top.className = "book-card-top";
  const cover = document.createElement("div");
  cover.className = "book-cover";
  cover.setAttribute("aria-hidden", "true");
  cover.textContent = (book.title.trim()[0] || "B").toUpperCase();
  const category = document.createElement("span");
  category.className = "category-tag";
  category.textContent = book.category || "Uncategorized";
  top.append(cover, category);

  const title = document.createElement("h3");
  title.className = "book-title";
  title.textContent = book.title;
  const author = document.createElement("p");
  author.className = "book-author";
  author.textContent = `by ${book.author}`;

  const bottom = document.createElement("div");
  bottom.className = "book-card-bottom";
  const availability = document.createElement("span");
  availability.className = `availability${book.available < 1 ? " out" : ""}`;
  availability.textContent = book.available > 0
    ? `${book.available} of ${book.copies} available`
    : "All copies borrowed";

  const actions = document.createElement("div");
  actions.className = "card-actions";
  const remove = document.createElement("button");
  remove.className = "delete-button";
  remove.type = "button";
  remove.setAttribute("aria-label", `Delete ${book.title}`);
  remove.title = "Delete book";
  remove.textContent = "×";
  remove.addEventListener("click", () => deleteBook(book));

  const borrow = document.createElement("button");
  borrow.className = "button button-primary button-small";
  borrow.type = "button";
  borrow.disabled = book.available < 1;
  borrow.textContent = "Borrow";
  borrow.addEventListener("click", () => openBorrowDialog(book));
  actions.append(remove, borrow);
  bottom.append(availability, actions);
  card.append(top, title, author, bottom);
  return card;
}

function renderBooks() {
  const query = searchInput.value.trim().toLocaleLowerCase();
  const books = state.books.filter((book) =>
    [book.title, book.author, book.isbn, book.category]
      .some((value) => (value || "").toLocaleLowerCase().includes(query))
  );
  bookGrid.replaceChildren();
  setText("#result-count", books.length);

  if (books.length === 0) {
    const empty = document.createElement("div");
    empty.className = "empty-state";
    const icon = document.createElement("div");
    icon.className = "empty-state-icon";
    icon.textContent = "B";
    const heading = document.createElement("h3");
    heading.textContent = query ? "No matching books" : "Your catalog is ready";
    const message = document.createElement("p");
    message.textContent = query
      ? "Try a different title, author, ISBN, or category."
      : "Add your first book to start building the collection.";
    empty.append(icon, heading, message);
    bookGrid.append(empty);
    return;
  }
  bookGrid.append(...books.map(createBookCard));
}

function renderLoans() {
  const list = document.querySelector("#loan-list");
  list.replaceChildren();
  if (state.loans.length === 0) {
    const empty = document.createElement("div");
    empty.className = "loan-empty";
    const heading = document.createElement("strong");
    heading.textContent = "No books are currently on loan";
    const message = document.createElement("span");
    message.textContent = "Borrowed books will appear here.";
    empty.append(heading, message);
    list.append(empty);
    return;
  }

  for (const loan of state.loans) {
    const row = document.createElement("div");
    row.className = "loan-row";
    const book = document.createElement("div");
    book.className = "loan-book";
    const cover = document.createElement("div");
    cover.className = "loan-mini-cover";
    cover.textContent = (loan.title.trim()[0] || "B").toUpperCase();
    const bookInfo = document.createElement("div");
    bookInfo.className = "loan-book-info";
    const title = document.createElement("strong");
    title.textContent = loan.title;
    const author = document.createElement("span");
    author.textContent = `by ${loan.author}`;
    bookInfo.append(title, author);
    book.append(cover, bookInfo);

    const borrower = document.createElement("div");
    borrower.className = "loan-borrower";
    borrower.textContent = loan.borrower;
    const date = document.createElement("div");
    date.className = "loan-date";
    date.textContent = `Borrowed ${formatDate(loan.loan_date)}`;
    const returned = document.createElement("button");
    returned.className = "button button-quiet button-small";
    returned.type = "button";
    returned.textContent = "Return book";
    returned.addEventListener("click", () => returnBook(loan.id));
    row.append(book, borrower, date, returned);
    list.append(row);
  }
}

function formatDate(value) {
  const parsed = new Date(`${value}T00:00:00`);
  return new Intl.DateTimeFormat(undefined, { month: "short", day: "numeric", year: "numeric" }).format(parsed);
}

async function refresh() {
  try {
    const [books, loans, stats] = await Promise.all([
      api("/api/books"),
      api("/api/loans"),
      api("/api/stats"),
    ]);
    state.books = books;
    state.loans = loans;
    state.stats = stats;
    updateStats();
    renderBooks();
    renderLoans();
  } catch (error) {
    showToast(error.message, true);
  }
}

function switchView(view) {
  document.querySelectorAll(".page-section").forEach((section) => {
    const active = section.id === `${view}-view`;
    section.classList.toggle("active", active);
    section.hidden = !active;
  });
  document.querySelectorAll(".nav-item").forEach((button) => {
    button.classList.toggle("active", button.dataset.view === view);
  });
  setText("#breadcrumb-current", view === "loans" ? "Borrowed books" : "Catalog");
}

function openBorrowDialog(book) {
  state.selectedBook = book;
  setText("#borrow-book-title", book.title);
  borrowDialog.showModal();
  borrowDialog.querySelector("[name=borrower]").focus();
}

async function deleteBook(book) {
  if (!window.confirm(`Delete "${book.title}" from the catalog?`)) return;
  try {
    await api(`/api/books/${book.id}`, { method: "DELETE" });
    showToast("Book deleted from the catalog.");
    await refresh();
  } catch (error) {
    showToast(error.message, true);
  }
}

async function returnBook(loanId) {
  try {
    await api(`/api/loans/${loanId}/return`, { method: "POST" });
    showToast("Book marked as returned.");
    await refresh();
  } catch (error) {
    showToast(error.message, true);
  }
}

document.querySelector("#open-add-book").addEventListener("click", () => {
  addDialog.showModal();
  addDialog.querySelector("[name=title]").focus();
});

document.querySelectorAll("[data-close-dialog]").forEach((button) => {
  button.addEventListener("click", () => button.closest("dialog").close());
});

document.querySelectorAll(".nav-item").forEach((button) => {
  button.addEventListener("click", () => switchView(button.dataset.view));
});

searchInput.addEventListener("input", renderBooks);

document.addEventListener("keydown", (event) => {
  if (event.key === "/" && !["INPUT", "TEXTAREA"].includes(document.activeElement.tagName)) {
    event.preventDefault();
    searchInput.focus();
  }
});

document.querySelector("#add-book-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  const form = event.currentTarget;
  const data = Object.fromEntries(new FormData(form));
  data.copies = Number(data.copies);
  try {
    await api("/api/books", {
      method: "POST",
      body: JSON.stringify(data),
    });
    form.reset();
    addDialog.close();
    showToast("Book added to the catalog.");
    await refresh();
  } catch (error) {
    showToast(error.message, true);
  }
});

document.querySelector("#borrow-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  if (!state.selectedBook) return;
  const form = event.currentTarget;
  const borrower = new FormData(form).get("borrower");
  try {
    await api(`/api/books/${state.selectedBook.id}/borrow`, {
      method: "POST",
      body: JSON.stringify({ borrower }),
    });
    form.reset();
    borrowDialog.close();
    state.selectedBook = null;
    showToast("Book checked out successfully.");
    await refresh();
  } catch (error) {
    showToast(error.message, true);
  }
});

refresh();
