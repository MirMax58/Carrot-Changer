# Особисті повідомлення учасників у межах заявки на обмін.

from flask import Blueprint, render_template, request, redirect, url_for, session, flash
from database import query

messages = Blueprint("messages", __name__, url_prefix="/messages")

@messages.route("/")
def index():
    if "user_id" not in session:
        return redirect(url_for("auth.login"))
    chats = query("""
        SELECT DISTINCT er.request_id,
               CASE WHEN er.sender_id = %s THEN receiver.full_name ELSE sender.full_name END AS other_name,
               wanted.title AS item_title,
               (SELECT message_text FROM messages m
                WHERE m.request_id = er.request_id
                ORDER BY m.sent_at DESC LIMIT 1) AS last_message
        FROM exchange_requests er
        JOIN users sender ON sender.user_id = er.sender_id
        JOIN users receiver ON receiver.user_id = er.receiver_id
        JOIN items wanted ON wanted.item_id = er.requested_item_id
        WHERE er.sender_id = %s OR er.receiver_id = %s
        ORDER BY er.request_id DESC
    """, (session["user_id"], session["user_id"], session["user_id"]))
    return render_template("messages/messages.html", chats=chats, selected=None, thread=[])

@messages.route("/<int:request_id>", methods=["GET", "POST"])
def thread(request_id):
    if "user_id" not in session:
        return redirect(url_for("auth.login"))
    allowed = query("""
        SELECT request_id FROM exchange_requests
        WHERE request_id = %s AND (sender_id = %s OR receiver_id = %s)
    """, (request_id, session["user_id"], session["user_id"]), one=True)
    if not allowed:
        flash("Цей діалог недоступний.", "error")
        return redirect(url_for("messages.index"))
    if request.method == "POST":
        body = request.form.get("message_text", "").strip()
        if body:
            other = query("""
                SELECT CASE WHEN sender_id = %s THEN receiver_id ELSE sender_id END AS other_id
                FROM exchange_requests WHERE request_id = %s
            """, (session["user_id"], request_id), one=True)
            query("""
                INSERT INTO messages (request_id, sender_id, receiver_id, message_text, sent_at)
                VALUES (%s, %s, %s, %s, CURRENT_TIMESTAMP)
            """, (request_id, session["user_id"], other["other_id"], body))
        return redirect(url_for("messages.thread", request_id=request_id))
    thread_data = query("""
        SELECT m.message_id, m.sender_id, m.message_text, m.sent_at, u.full_name
        FROM messages m JOIN users u ON u.user_id = m.sender_id
        WHERE m.request_id = %s ORDER BY m.sent_at
    """, (request_id,))
    chats = query("""
        SELECT er.request_id,
               CASE WHEN er.sender_id = %s THEN receiver.full_name ELSE sender.full_name END AS other_name,
               wanted.title AS item_title
        FROM exchange_requests er
        JOIN users sender ON sender.user_id = er.sender_id
        JOIN users receiver ON receiver.user_id = er.receiver_id
        JOIN items wanted ON wanted.item_id = er.requested_item_id
        WHERE er.sender_id = %s OR er.receiver_id = %s
        ORDER BY er.request_id DESC
    """, (session["user_id"], session["user_id"], session["user_id"]))
    selected = next((c for c in chats if c["request_id"] == request_id), None)
    return render_template("messages/messages.html", chats=chats, selected=selected,
                           thread=thread_data, request_id=request_id)
