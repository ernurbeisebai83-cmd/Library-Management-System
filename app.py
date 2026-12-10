from flask import Flask, jsonify, request, session
from db import get_db_connection
from werkzeug.security import generate_password_hash, check_password_hash
from mysql.connector import IntegrityError
import os
from functools import wraps
from flask import render_template

app = Flask(__name__)
app.json.ensure_ascii = False
app.secret_key = os.environ["SECRET_KEY"]
app.config["SESSION_COOKIE_SAMESITE"] = "Lax"

# Главная страница
def admin_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if "user_id" not in session:
            return jsonify({
                "error": "Необходимо авторизоваться"
            }), 401

        if session.get("role") != "admin":
            return jsonify({
                "error": "Недостаточно прав доступа"
            }), 403

        return f(*args, **kwargs)

    return decorated_function


# Получение всех книг
@app.route("/api/books", methods=["GET"])
def get_books():
    connection = get_db_connection()
    cursor = connection.cursor(dictionary=True)

    cursor.execute("SELECT * FROM books")
    books = cursor.fetchall()

    cursor.close()
    connection.close()

    return jsonify(books), 200


# Получение одной книги
@app.route("/api/books/<int:book_id>", methods=["GET"])
def get_book(book_id):
    connection = get_db_connection()
    cursor = connection.cursor(dictionary=True)

    cursor.execute(
        "SELECT * FROM books WHERE id = %s",
        (book_id,)
    )
    book = cursor.fetchone()

    cursor.close()
    connection.close()

    if not book:
        return jsonify({"error": "Книга не найдена"}), 404

    return jsonify(book), 200


# Проверка данных книги
def valid_book(data):
    return (
        isinstance(data, dict)
        and isinstance(data.get("title"), str)
        and 0 < len(data["title"].strip()) <= 200
        and isinstance(data.get("author"), str)
        and 0 < len(data["author"].strip()) <= 100
        and isinstance(data.get("genre", ""), str)
        and len(data.get("genre", "")) <= 100
        and isinstance(data.get("description", ""), str)
        and (
            data.get("year") is None
            or type(data["year"]) is int
            and 0 < data["year"] <= 2100
        )
    )


# Добавление книги
@app.route("/api/books", methods=["POST"])
@admin_required
def add_book():
    data = request.get_json(silent=True)

    if not valid_book(data):
        return jsonify({"error": "Некорректные данные книги"}), 400

    connection = get_db_connection()
    cursor = connection.cursor()

    cursor.execute("""
        INSERT INTO books
        (title, author, genre, year, description)
        VALUES (%s, %s, %s, %s, %s)
    """, (
        data["title"].strip(),
        data["author"].strip(),
        data.get("genre", ""),
        data.get("year"),
        data.get("description", "")
    ))

    book_id = cursor.lastrowid
    connection.commit()
    cursor.close()
    connection.close()

    return jsonify({
        "message": "Книга успешно добавлена",
        "id": book_id
    }), 201


# Редактирование книги
@app.route("/api/books/<int:book_id>", methods=["PUT"])
@admin_required
def update_book(book_id):
    data = request.get_json(silent=True)

    if not valid_book(data):
        return jsonify({"error": "Некорректные данные книги"}), 400

    connection = get_db_connection()
    cursor = connection.cursor()

    cursor.execute(
        "SELECT id FROM books WHERE id = %s",
        (book_id,)
    )

    if not cursor.fetchone():
        cursor.close()
        connection.close()
        return jsonify({"error": "Книга не найдена"}), 404

    cursor.execute("""
        UPDATE books
        SET title = %s, author = %s,
            genre = %s, year = %s,
            description = %s
        WHERE id = %s
    """, (
        data["title"].strip(),
        data["author"].strip(),
        data.get("genre", ""),
        data.get("year"),
        data.get("description", ""),
        book_id
    ))

    connection.commit()
    cursor.close()
    connection.close()

    return jsonify({
        "message": "Книга успешно обновлена"
    }), 200


# Удаление книги
@app.route("/api/books/<int:book_id>", methods=["DELETE"])
@admin_required
def delete_book(book_id):
    connection = get_db_connection()
    cursor = connection.cursor()

    cursor.execute(
        "SELECT id FROM loans WHERE book_id = %s LIMIT 1",
        (book_id,)
    )

    if cursor.fetchone():
        cursor.close()
        connection.close()
        return jsonify({
            "error": "Нельзя удалить книгу с историей выдачи"
        }), 400

    cursor.execute(
        "DELETE FROM books WHERE id = %s",
        (book_id,)
    )

    deleted = cursor.rowcount
    connection.commit()
    cursor.close()
    connection.close()

    if deleted == 0:
        return jsonify({"error": "Книга не найдена"}), 404

    return jsonify({
        "message": "Книга успешно удалена"
    }), 200

# Регистрация пользователя
@app.route("/api/register", methods=["POST"])
def register():
    data = request.get_json(silent=True)

    if not isinstance(data, dict):
        return jsonify({"error": "Некорректные данные"}), 400

    name = data.get("name", "")
    email = data.get("email", "")
    password = data.get("password", "")

    if not all(isinstance(x, str) for x in (name, email, password)):
        return jsonify({"error": "Некорректные данные"}), 400

    name = name.strip()
    email = email.strip().lower()

    if not name or not email or not password:
        return jsonify({"error": "Заполните все поля"}), 400

    if len(name) > 100 or len(email) > 100 or "@" not in email:
        return jsonify({"error": "Некорректное имя или email"}), 400

    if len(password) < 8:
        return jsonify({"error": "Минимум 8 символов в пароле"}), 400

    hashed_password = generate_password_hash(password)

    connection = get_db_connection()
    cursor = connection.cursor()

    try:
        cursor.execute("""
            INSERT INTO users (name, email, password, role)
            VALUES (%s, %s, %s, 'user')
        """, (name, email, hashed_password))

        connection.commit()

        return jsonify({
            "message": "Регистрация успешна"
        }), 201

    except IntegrityError:
        connection.rollback()
        return jsonify({
            "error": "Пользователь уже существует"
        }), 409

    finally:
        cursor.close()
        connection.close()
# Авторизация пользователя
@app.route("/api/login", methods=["POST"])
def login():
    data = request.get_json(silent=True)

    if not isinstance(data, dict):
        return jsonify({"error": "Некорректные данные"}), 400

    email = data.get("email", "")
    password = data.get("password", "")

    if not isinstance(email, str) or not isinstance(password, str):
        return jsonify({"error": "Некорректные данные"}), 400

    connection = get_db_connection()
    cursor = connection.cursor(dictionary=True)

    cursor.execute(
        "SELECT * FROM users WHERE email = %s",
        (email.strip().lower(),)
    )

    user = cursor.fetchone()

    cursor.close()
    connection.close()

    if not user or not check_password_hash(user["password"], password):
        return jsonify({
            "error": "Неверный email или пароль"
        }), 401

    session.clear()
    session["user_id"] = user["id"]
    session["role"] = user["role"]

    return jsonify({
        "message": "Вход выполнен успешно",
        "name": user["name"],
        "role": user["role"]
    }), 200


# Выход из аккаунта
@app.route("/api/logout", methods=["POST"])
def logout():
    session.clear()

    return jsonify({
        "message": "Вы вышли из аккаунта"
    }), 200


# Проверка текущего пользователя
@app.route("/api/me", methods=["GET"])
def current_user():
    if "user_id" not in session:
        return jsonify({
            "error": "Необходимо авторизоваться"
        }), 401

    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)

    try:
        cursor.execute(
            "SELECT id, name, email, role FROM users WHERE id = %s",
            (session["user_id"],)
        )

        user = cursor.fetchone()

        if not user:
            session.clear()
            return jsonify({"error": "Пользователь не найден"}), 404

        return jsonify({
            "user_id": user["id"],
            "name": user["name"],
            "email": user["email"],
            "role": user["role"]
        }), 200

    finally:
        cursor.close()
        conn.close()
@app.route("/api/loans/issue", methods=["POST"])
def issue_book():
    if "user_id" not in session:
        return jsonify({"error": "Необходимо авторизоваться"}), 401

    data = request.get_json(silent=True) or {}
    book_id = data.get("book_id")
    user_id = session["user_id"]

    if not book_id:
        return jsonify({"error": "Укажите ID книги"}), 400

    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)

    try:
        cursor.execute(
            "SELECT * FROM books WHERE id = %s FOR UPDATE",
            (book_id,)
        )
        book = cursor.fetchone()

        if not book:
            return jsonify({"error": "Книга не найдена"}), 404

        if book["status"] != "available":
            return jsonify({"error": "Книга уже выдана"}), 400

        cursor.execute(
            """INSERT INTO loans (user_id, book_id, issue_date)
               VALUES (%s, %s, CURDATE())""",
            (user_id, book_id)
        )

        cursor.execute(
            "UPDATE books SET status = 'issued' WHERE id = %s",
            (book_id,)
        )

        conn.commit()

        return jsonify({"message": "Книга успешно выдана"}), 201

    finally:
        cursor.close()
        conn.close()
@app.route("/api/loans/return", methods=["POST"])
def return_book():
    if "user_id" not in session:
        return jsonify({"error": "Необходимо авторизоваться"}), 401

    data = request.get_json(silent=True) or {}
    book_id = data.get("book_id")
    user_id = session["user_id"]

    if not book_id:
        return jsonify({"error": "Укажите ID книги"}), 400

    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)

    try:
        cursor.execute(
            "SELECT id FROM books WHERE id = %s FOR UPDATE",
            (book_id,)
        )
        book = cursor.fetchone()

        if not book:
            return jsonify({"error": "Книга не найдена"}), 404

        cursor.execute(
            """SELECT * FROM loans
               WHERE book_id = %s AND user_id = %s
               AND return_date IS NULL FOR UPDATE""",
            (book_id, user_id)
        )
        loan = cursor.fetchone()

        if not loan:
            return jsonify({"error": "У вас нет этой книги"}), 404

        cursor.execute(
            "UPDATE loans SET return_date = CURDATE() WHERE id = %s",
            (loan["id"],)
        )

        cursor.execute(
            "UPDATE books SET status = 'available' WHERE id = %s",
            (book_id,)
        )

        conn.commit()

        return jsonify({"message": "Книга успешно возвращена"}), 200

    finally:
        cursor.close()
        conn.close()
@app.route("/api/books/search", methods=["GET"])
def search_books():
    search = request.args.get("search", "")
    genre = request.args.get("genre", "")
    status = request.args.get("status", "")

    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)

    query = """
    SELECT books.*,
        EXISTS (
            SELECT 1 FROM loans
            WHERE loans.book_id = books.id
            AND loans.user_id = %s
            AND loans.return_date IS NULL
        ) AS borrowed_by_me
    FROM books
    WHERE 1=1
"""
    params = [session.get("user_id")]

    if search:
        query += " AND (title LIKE %s OR author LIKE %s)"
        params.extend([f"%{search}%", f"%{search}%"])

    if genre:
        query += " AND genre = %s"
        params.append(genre)

    if status:
        query += " AND status = %s"
        params.append(status)

    try:
        cursor.execute(query, tuple(params))
        books = cursor.fetchall()
        return jsonify(books), 200
    finally:
        cursor.close()
        conn.close()
@app.route("/api/loans", methods=["GET"])
def get_loans():
    if "user_id" not in session:
        return jsonify({"error": "Необходимо авторизоваться"}), 401

    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)

    query = """
        SELECT loans.id, users.name, books.title,
               books.author, loans.issue_date,
               loans.return_date
        FROM loans
        JOIN users ON loans.user_id = users.id
        JOIN books ON loans.book_id = books.id
    """

    try:
        if session.get("role") == "admin":
            cursor.execute(query + " ORDER BY loans.id DESC")
        else:
            cursor.execute(
                query + " WHERE loans.user_id = %s ORDER BY loans.id DESC",
                (session["user_id"],)
            )

        loans = cursor.fetchall()
        return jsonify(loans), 200

    finally:
        cursor.close()
        conn.close()
@app.route("/")
def index():
    return render_template("index.html")
@app.route("/login")
def login_page():
    return render_template("login.html")


@app.route("/register")
def register_page():
    return render_template("register.html")
@app.route("/book/<int:book_id>")
def book_page(book_id):
    connection = get_db_connection()
    cursor = connection.cursor(dictionary=True)

    cursor.execute(
        "SELECT * FROM books WHERE id = %s",
        (book_id,)
    )

    book = cursor.fetchone()

    cursor.close()
    connection.close()

    if not book:
        return "Книга не найдена", 404

    return render_template("book.html", book=book)
@app.route("/book/add")
@admin_required
def add_book_page():
    return render_template("book_form.html", book=None)


@app.route("/book/edit/<int:book_id>")
@admin_required
def edit_book_page(book_id):
    connection = get_db_connection()
    cursor = connection.cursor(dictionary=True)

    cursor.execute(
        "SELECT * FROM books WHERE id = %s",
        (book_id,)
    )

    book = cursor.fetchone()

    cursor.close()
    connection.close()

    if not book:
        return "Книга не найдена", 404

    return render_template("book_form.html", book=book)       
if __name__ == "__main__":
    app.run(debug=True)