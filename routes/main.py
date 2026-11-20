# Головна сторінка та профіль користувача.

from flask import Blueprint, render_template, session, redirect, url_for
from database import query

main = Blueprint("main", __name__)


def login_required():
    return "user_id" in session


@main.route("/")
def home():
    if not login_required():
        return redirect(url_for("auth.login"))

    user_id = session["user_id"]
    # Головна показує актуальні товари всіх користувачів, включно з власними.
    items = query("""
        SELECT i.item_id, i.title, i.description, i.color,
               i.is_available, i.is_deleted, i.image_path, i.user_id,
               c.category_name, u.full_name AS owner_name
        FROM items i
        JOIN categories c ON c.category_id = i.category_id
        JOIN users u ON u.user_id = i.user_id
        WHERE i.is_available = TRUE AND i.is_deleted = FALSE
        ORDER BY i.created_at DESC
        LIMIT 8
    """)
    profile = query("""
        SELECT
          (SELECT COUNT(*) FROM items WHERE user_id = %s AND is_deleted = FALSE) AS item_count,
          (SELECT COUNT(*) FROM exchange_requests WHERE sender_id = %s OR receiver_id = %s) AS exchange_count
    """, (user_id, user_id, user_id), one=True)
    recent = query("""
        SELECT er.request_id, er.sender_id, er.status, er.created_at,
               sender.full_name AS sender_name, receiver.full_name AS receiver_name,
               COALESCE(d.requested_item_title_snapshot, wanted.title) AS requested_title
        FROM exchange_requests er
        JOIN users sender ON sender.user_id = er.sender_id
        JOIN users receiver ON receiver.user_id = er.receiver_id
        LEFT JOIN items wanted ON wanted.item_id = er.requested_item_id
        LEFT JOIN deals d ON d.request_id = er.request_id
        WHERE er.sender_id = %s OR er.receiver_id = %s
        ORDER BY er.created_at DESC LIMIT 4
    """, (user_id, user_id))
    incoming_count = query("""
        SELECT COUNT(*) AS total FROM exchange_requests
        WHERE receiver_id = %s AND status = %s
    """, (user_id, "pending"), one=True)["total"]
    categories = query("SELECT category_id, category_name FROM categories ORDER BY category_name")
    return render_template(
        "index.html", items=items, profile=profile, recent=recent,
        incoming_count=incoming_count, categories=categories,
        current_user_id=user_id,
    )


@main.route("/profile")
def profile():
    if not login_required():
        return redirect(url_for("auth.login"))
    user = query("""
        SELECT user_id, full_name, email, phone, created_at
        FROM users WHERE user_id = %s
    """, (session["user_id"],), one=True)
    return render_template("profile.html", user=user)
