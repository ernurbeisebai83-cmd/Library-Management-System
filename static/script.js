let currentUser = null;
let books = [];

function escapeHtml(value) {
    return String(value ?? "")
        .replaceAll("&", "&amp;")
        .replaceAll("<", "&lt;")
        .replaceAll(">", "&gt;")
        .replaceAll('"', "&quot;")
        .replaceAll("'", "&#39;");
}

async function loadBooks() {
    const search = document.getElementById("search").value;
    const genre = document.getElementById("genre").value;
    const status = document.getElementById("status").value;

    const params = new URLSearchParams({
        search,
        genre,
        status
    });

    try {
        const response = await fetch(`/api/books/search?${params}`);

        if (!response.ok) {
            throw new Error("Ошибка загрузки");
        }

        books = await response.json();
        renderBooks();

    } catch (error) {
        document.getElementById("books-container").textContent =
            "Не удалось загрузить книги";
    }
}

function renderBooks() {
    const container = document.getElementById("books-container");

    container.innerHTML = "";

    if (books.length === 0) {
        container.textContent = "Книги не найдены";
        return;
    }

    books.forEach(book => {
        const available = book.status === "available";

        const card = document.createElement("div");
        card.className = "book-card";

        card.innerHTML = `
            <div class="book-cover">📚</div>

            <div class="book-info">
                <h3>${escapeHtml(book.title)}</h3>
                <p>${escapeHtml(book.author)}</p>
                <p>${escapeHtml(book.genre)} · ${escapeHtml(book.year)}</p>
                <p>${escapeHtml(book.description)}</p>

                <span class="book-status ${available ? "available" : "issued"}">
                    ${available ? "Доступна" : "Выдана"}
                </span><div class="book-actions">
                <button onclick="window.location.href='/book/${book.id}'">
    Подробнее
</button>
                ${currentUser && currentUser.role === "admin" ? `
    <button onclick="window.location.href='/book/edit/${book.id}'">
        Редактировать
    </button>

    <button class="delete-btn" onclick="deleteBook(${book.id})">
        Удалить
    </button>
` : ""}
    ${currentUser ? `
        ${available ? `
            <button onclick="issueBook(${book.id})">
                Взять книгу
            </button>
` : book.borrowed_by_me ? `
    <button onclick="returnBook(${book.id})">
        Вернуть книгу
    </button>
` : `
    <button disabled>Книга занята</button>
`}
    ` : `
        <button onclick="window.location.href='/login'">
            Войти, чтобы взять книгу
        </button>
    `}
</div>
            </div>
        `;

        container.appendChild(card);
    });
}

async function loadGenres() {
    const response = await fetch("/api/books");

    if (!response.ok) return;

    const allBooks = await response.json();

    const genres = [...new Set(
        allBooks.map(book => book.genre).filter(Boolean)
    )];

    const select = document.getElementById("genre");

    genres.forEach(genre => {
        const option = document.createElement("option");
        option.value = genre;
        option.textContent = genre;
        select.appendChild(option);
    });
}

document.addEventListener("DOMContentLoaded", () => {
    loadBooks();
    loadGenres();
});
function openModal(content) {
    document.getElementById("modal-body").innerHTML = content;
    document.getElementById("modal").hidden = false;
}

function closeModal() {
    document.getElementById("modal").hidden = true;
}

function notify(message) {
    const notification = document.getElementById("notification");

    notification.textContent = message;
    notification.hidden = false;

    setTimeout(() => {
        notification.hidden = true;
    }, 3000);
}

function showLogin() {
    openModal(`
        <h2>Вход в аккаунт</h2>

        <form onsubmit="login(event)">
            <input type="email" id="login-email"
                   placeholder="Электронная почта" required>

            <input type="password" id="login-password"
                   placeholder="Пароль" required>

            <button type="submit">Войти</button>
        </form>
    `);
}

function showRegister() {
    openModal(`
        <h2>Регистрация</h2>

        <form onsubmit="register(event)">
            <input type="text" id="register-name"
                   placeholder="Ваше имя" required>

            <input type="email" id="register-email"
                   placeholder="Электронная почта" required>

            <input type="password" id="register-password"
                   placeholder="Пароль" minlength="8" required>

            <button type="submit">Зарегистрироваться</button>
        </form>
    `);
}
async function login(event) {
    event.preventDefault();

    const email = document.getElementById("login-email").value;
    const password = document.getElementById("login-password").value;

    const response = await fetch("/api/login", {
        method: "POST",
        headers: {
            "Content-Type": "application/json"
        },
        body: JSON.stringify({ email, password })
    });

    const data = await response.json();

    if (response.ok) {
        currentUser = data;
        updateUserPanel();
        closeModal();
        notify("Вы успешно вошли в аккаунт!");
        loadBooks();
    } else {
        notify(data.error || "Ошибка входа");
    }
}

async function register(event) {
    event.preventDefault();

    const name = document.getElementById("register-name").value;
    const email = document.getElementById("register-email").value;
    const password = document.getElementById("register-password").value;

    const response = await fetch("/api/register", {
        method: "POST",
        headers: {
            "Content-Type": "application/json"
        },
        body: JSON.stringify({ name, email, password })
    });

    const data = await response.json();

    if (response.ok) {
        notify("Регистрация прошла успешно!");
        showLogin();
    } else {
        notify(data.error || "Ошибка регистрации");
    }
}

async function logout() {
    const response = await fetch("/api/logout", {
        method: "POST"
    });

    if (response.ok) {
        currentUser = null;
        updateUserPanel();
        notify("Вы вышли из аккаунта");
        document.getElementById("history-section").hidden = true;
        document.getElementById("catalog-section").hidden = false;
        loadBooks();
    } else {
        notify("Ошибка выхода");
    }
}

function updateUserPanel() {
    document.getElementById("auth-buttons").hidden = !!currentUser;
    document.getElementById("user-panel").hidden = !currentUser;

    document.getElementById("add-book-btn").hidden =
        !currentUser || currentUser.role !== "admin";

    if (currentUser) {
        document.getElementById("user-name").textContent =
            currentUser.name || "Пользователь";
    }
}
async function checkAuth() {
    try {
        const response = await fetch("/api/me");

        if (response.ok) {
            currentUser = await response.json();
        } else {
            currentUser = null;
        }

        updateUserPanel();
        renderBooks();

    } catch (error) {
        console.error("Ошибка проверки авторизации", error);
    }
}

document.addEventListener("DOMContentLoaded", checkAuth);
async function issueBook(bookId) {
    const response = await fetch("/api/loans/issue", {
        method: "POST",
        headers: {
            "Content-Type": "application/json"
        },
        body: JSON.stringify({ book_id: bookId })
    });

    const data = await response.json();

    notify(data.message || data.error);

    if (response.ok) {
        loadBooks();
    }
}

async function returnBook(bookId) {
    const response = await fetch("/api/loans/return", {
        method: "POST",
        headers: {
            "Content-Type": "application/json"
        },
        body: JSON.stringify({ book_id: bookId })
    });

    const data = await response.json();

    notify(data.message || data.error);

    if (response.ok) {
        loadBooks();
    }
}
function showCatalog() {
    document.getElementById("catalog-section").hidden = false;
    document.getElementById("history-section").hidden = true;

    loadBooks();
}

async function showHistory() {
    if (!currentUser) {
        notify("Сначала войдите в аккаунт");
        showLogin();
        return;
    }

    const response = await fetch("/api/loans");

    if (!response.ok) {
        notify("Не удалось загрузить историю");
        return;
    }

    const loans = await response.json();

    document.getElementById("catalog-section").hidden = true;
    document.getElementById("history-section").hidden = false;

    const tbody = document.getElementById("history-body");

    tbody.innerHTML = "";

    if (loans.length === 0) {
        tbody.innerHTML = `
            <tr>
                <td colspan="5">История пока пуста</td>
            </tr>
        `;
        return;
    }

    loans.forEach(loan => {
        tbody.innerHTML += `
            <tr>
                <td>${escapeHtml(loan.name)}</td>
                <td>${escapeHtml(loan.title)}</td>
                <td>${escapeHtml(loan.author)}</td>
                <td>${formatDate(loan.issue_date)}</td>
                <td>${formatDate(loan.return_date)}</td>
            </tr>
        `;
    });
}

function formatDate(date) {
    if (!date) return "Не возвращена";

    return new Date(date).toLocaleDateString("ru-RU", {
        timeZone: "UTC"
    });
}
function showBookForm() {
    openModal(`
        <h2>Добавление книги</h2>

        <form onsubmit="addBook(event)">
            <input type="text" id="book-title"
                   placeholder="Название книги" required>

            <input type="text" id="book-author"
                   placeholder="Автор" required>

            <input type="text" id="book-genre"
                   placeholder="Жанр" required>

            <input type="number" id="book-year"
                   placeholder="Год издания" required>

            <textarea id="book-description"
                      placeholder="Описание книги"
                      rows="4"></textarea>

            <button type="submit">Добавить книгу</button>
        </form>
    `);
}

async function addBook(event) {
    event.preventDefault();

    const book = {
        title: document.getElementById("book-title").value,
        author: document.getElementById("book-author").value,
        genre: document.getElementById("book-genre").value,
        year: Number(document.getElementById("book-year").value),
        description: document.getElementById("book-description").value
    };

    const response = await fetch("/api/books", {
        method: "POST",
        headers: {
            "Content-Type": "application/json"
        },
        body: JSON.stringify(book)
    });

    const data = await response.json();

    notify(data.message || data.error);

    if (response.ok) {
        closeModal();
        document.getElementById("genre").innerHTML =
            '<option value="">Все жанры</option>';
        loadGenres();
        loadBooks();
    }
}
function showEditForm(bookId) {
    const book = books.find(b => b.id === bookId);

    if (!book) {
        notify("Книга не найдена");
        return;
    }

    openModal(`
        <h2>Редактирование книги</h2>

        <form onsubmit="editBook(event, ${bookId})">
            <input type="text" id="edit-title"
                   value="${escapeHtml(book.title)}" required>

            <input type="text" id="edit-author"
                   value="${escapeHtml(book.author)}" required>

            <input type="text" id="edit-genre"
                   value="${escapeHtml(book.genre)}" required>

            <input type="number" id="edit-year"
                   value="${escapeHtml(book.year)}" required>

            <textarea id="edit-description"
                      rows="4">${escapeHtml(book.description)}</textarea>

            <button type="submit">Сохранить изменения</button>
        </form>
    `);
}

async function editBook(event, bookId) {
    event.preventDefault();

    const book = {
        title: document.getElementById("edit-title").value,
        author: document.getElementById("edit-author").value,
        genre: document.getElementById("edit-genre").value,
        year: Number(document.getElementById("edit-year").value),
        description: document.getElementById("edit-description").value
    };

    const response = await fetch(`/api/books/${bookId}`, {
        method: "PUT",
        headers: {
            "Content-Type": "application/json"
        },
        body: JSON.stringify(book)
    });

    const data = await response.json();

    notify(data.message || data.error);

    if (response.ok) {
        closeModal();
        document.getElementById("genre").innerHTML =
            '<option value="">Все жанры</option>';

        loadGenres();
        loadBooks();
    }
}
async function deleteBook(bookId) {
    if (!confirm("Вы действительно хотите удалить эту книгу?")) {
        return;
    }

    try {
        const response = await fetch(`/api/books/${bookId}`, {
            method: "DELETE"
        });

        if (!response.ok) {
            notify("Не удалось удалить книгу");
            return;
        }

        notify("Книга успешно удалена");

        document.getElementById("genre").innerHTML =
            '<option value="">Все жанры</option>';

        loadGenres();
        loadBooks();

    } catch (error) {
        notify("Ошибка подключения к серверу");
    }
}