# Точка входу Flask: реєструє маршрути та підключає спільні дані інтерфейсу.

from flask import Flask, redirect, url_for, session, request
from database import query
from config import Config
from routes.auth import auth
from routes.main import main
from routes.items import items
from routes.exchanges import exchanges
from routes.messages import messages

app = Flask(__name__)
app.config.from_object(Config)

app.register_blueprint(auth)
app.register_blueprint(main)
app.register_blueprint(items)
app.register_blueprint(exchanges)
app.register_blueprint(messages)

@app.context_processor
def inject_layout_data():
    if "user_id" not in session:
        return {}
    try:
        count = query(
            "SELECT COUNT(*) AS total FROM exchange_requests WHERE receiver_id = %s AND status = %s",
            (session["user_id"], app.config["REQUEST_PENDING"]), one=True
        )["total"]
        notes = query("""
            SELECT er.request_id, u.full_name AS sender_name, i.title AS item_title
            FROM exchange_requests er
            JOIN users u ON u.user_id = er.sender_id
            JOIN items i ON i.item_id = er.requested_item_id
            WHERE er.receiver_id = %s AND er.status = %s
              AND i.is_available = TRUE
            ORDER BY er.created_at DESC LIMIT 3
        """, (session["user_id"], app.config["REQUEST_PENDING"]))
        return {"incoming_count": count, "notifications": notes}
    except Exception:
        return {"incoming_count": 0, "notifications": []}

@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("auth.login"))

if __name__ == "__main__":
    app.run(debug=True)
