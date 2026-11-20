# Маршрути реєстрації та входу користувачів.

from flask import Blueprint, render_template, request, redirect, url_for, flash, session
from werkzeug.security import generate_password_hash, check_password_hash
from database import query

auth = Blueprint("auth", __name__)

@auth.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        user = query(
            "SELECT user_id, full_name, email, password_hash FROM users WHERE lower(email) = %s",
            (email,), one=True
        )
        if user and check_password_hash(user["password_hash"], password):
            session["user_id"] = user["user_id"]
            session["user_name"] = user["full_name"]
            session["user_email"] = user["email"]
            return redirect(url_for("main.home"))
        flash("Неправильна пошта або пароль.", "error")
    return render_template("login.html")

@auth.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        name = request.form.get("full_name", "").strip()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        phone = request.form.get("phone", "").strip() or None

        if not name or not email or len(password) < 6:
            flash("Заповни ім’я, пошту та пароль (від 6 символів).", "error")
            return render_template("register.html")

        exists = query("SELECT user_id FROM users WHERE lower(email) = %s", (email,), one=True)
        if exists:
            flash("Користувач із такою поштою вже існує.", "error")
            return render_template("register.html")

        query(
            """INSERT INTO users (full_name, email, password_hash, phone, created_at)
               VALUES (%s, %s, %s, %s, CURRENT_TIMESTAMP)""",
            (name, email, generate_password_hash(password), phone)
        )
        flash("Акаунт створено. Тепер увійди.", "success")
        return redirect(url_for("auth.login"))
    return render_template("register.html")
