# Створення заявок, обробка пропозицій і двостороннє підтвердження обміну.

from flask import Blueprint, current_app, flash, redirect, render_template, request, session, url_for
from database import query, transaction

exchanges = Blueprint("exchanges", __name__, url_prefix="/exchanges")


@exchanges.route("/")
def index():
    if "user_id" not in session:
        return redirect(url_for("auth.login"))
    user_id = session["user_id"]
    rows = query("""
        SELECT er.request_id, er.sender_id, er.receiver_id, er.status, er.created_at,
               sender.full_name AS sender_name, receiver.full_name AS receiver_name,
               COALESCE(d.requested_item_title_snapshot, wanted.title) AS requested_title,
               COALESCE(d.offered_item_title_snapshot, offered.title) AS offered_title,
               COALESCE(d.requested_item_image_snapshot, wanted.image_path) AS requested_image,
               COALESCE(d.offered_item_image_snapshot, offered.image_path) AS offered_image,
               d.status AS deal_status, d.sender_confirmed, d.receiver_confirmed
        FROM exchange_requests er
        JOIN users sender ON sender.user_id = er.sender_id
        JOIN users receiver ON receiver.user_id = er.receiver_id
        LEFT JOIN items wanted ON wanted.item_id = er.requested_item_id
        LEFT JOIN deals d ON d.request_id = er.request_id
        LEFT JOIN LATERAL (
            SELECT i.title, i.image_path
            FROM request_items ri JOIN items i ON i.item_id = ri.item_id
            WHERE ri.request_id = er.request_id
            ORDER BY i.item_id LIMIT 1
        ) offered ON TRUE
        WHERE er.sender_id = %s OR er.receiver_id = %s
        ORDER BY er.created_at DESC
    """, (user_id, user_id))
    return render_template("exchanges/exchanges.html", requests=rows, current_user_id=user_id)


@exchanges.route("/create/<int:item_id>", methods=["GET", "POST"])
def create(item_id):
    if "user_id" not in session:
        return redirect(url_for("auth.login"))
    user_id = session["user_id"]
    target = query("""
        SELECT item_id, title, user_id, image_path
        FROM items
        WHERE item_id = %s AND is_available = TRUE AND is_deleted = FALSE
    """, (item_id,), one=True)
    if not target or target["user_id"] == user_id:
        flash("Цю річ не можна запропонувати для обміну.", "error")
        return redirect(url_for("items.catalog"))

    mine = query("""
        SELECT item_id, title, image_path FROM items
        WHERE user_id = %s AND is_available = TRUE AND is_deleted = FALSE
        ORDER BY title
    """, (user_id,))

    if request.method == "POST":
        offered_id = request.form.get("offered_item_id", "")
        comment = request.form.get("exchange_comment", "").strip()
        offered = query("""
            SELECT item_id FROM items
            WHERE item_id = %s AND user_id = %s
              AND is_available = TRUE AND is_deleted = FALSE
        """, (offered_id, user_id), one=True)
        if not offered:
            flash("Обери одну зі своїх доступних речей.", "error")
            return redirect(url_for("exchanges.create", item_id=item_id))

        # Створення заявки та її позиції відбувається атомарно.
        try:
            with transaction() as cur:
                cur.execute("""
                    SELECT item_id FROM items
                    WHERE item_id IN (%s, %s) AND is_available = TRUE AND is_deleted = FALSE
                    FOR UPDATE
                """, (item_id, int(offered_id)))
                locked = cur.fetchall()
                if len(locked) != 2:
                    raise ValueError("Один із товарів уже недоступний.")
                cur.execute("""
                    SELECT request_id FROM exchange_requests
                    WHERE sender_id = %s AND receiver_id = %s
                      AND requested_item_id = %s AND status = %s
                """, (user_id, target["user_id"], item_id,
                      current_app.config["REQUEST_PENDING"]))
                if cur.fetchone():
                    raise ValueError("Ти вже надіслав активну заявку на цю річ.")
                cur.execute("""
                    INSERT INTO exchange_requests
                        (sender_id, receiver_id, requested_item_id, status, created_at, exchange_comment)
                    VALUES (%s, %s, %s, %s, CURRENT_TIMESTAMP, %s)
                    RETURNING request_id
                """, (user_id, target["user_id"], item_id,
                      current_app.config["REQUEST_PENDING"], comment))
                request_id = cur.fetchone()["request_id"]
                cur.execute(
                    "INSERT INTO request_items (request_id, item_id) VALUES (%s, %s)",
                    (request_id, int(offered_id)),
                )
        except ValueError as error:
            flash(str(error), "error")
            return redirect(url_for("exchanges.create", item_id=item_id))

        flash("Пропозицію надіслано.", "success")
        return redirect(url_for("exchanges.index"))

    return render_template("exchanges/create.html", target=target, mine=mine)


@exchanges.route("/<int:request_id>/respond", methods=["POST"])
def respond(request_id):
    if "user_id" not in session:
        return redirect(url_for("auth.login"))
    action = request.form.get("action")
    if action not in {"accept", "reject"}:
        flash("Невідома дія.", "error")
        return redirect(url_for("exchanges.index"))

    try:
        with transaction() as cur:
            cur.execute("""
                SELECT er.request_id, er.sender_id, er.receiver_id,
                       er.requested_item_id, er.status,
                       ri.item_id AS offered_item_id
                FROM exchange_requests er
                JOIN request_items ri ON ri.request_id = er.request_id
                WHERE er.request_id = %s AND er.receiver_id = %s
                FOR UPDATE OF er
            """, (request_id, session["user_id"]))
            row = cur.fetchone()
            if not row or row["status"] != current_app.config["REQUEST_PENDING"]:
                raise ValueError("Цю заявку вже оброблено або вона недоступна.")

            if action == "reject":
                cur.execute("UPDATE exchange_requests SET status = %s WHERE request_id = %s",
                            (current_app.config["REQUEST_REJECTED"], request_id))
            else:
                cur.execute("""
                    SELECT item_id, user_id FROM items
                    WHERE item_id IN (%s, %s)
                      AND is_available = TRUE AND is_deleted = FALSE
                    FOR UPDATE
                """, (row["requested_item_id"], row["offered_item_id"]))
                locked_items = {item["item_id"]: item["user_id"] for item in cur.fetchall()}
                if len(locked_items) != 2:
                    raise ValueError("Один із товарів уже недоступний.")
                if (locked_items.get(row["requested_item_id"]) != row["receiver_id"]
                        or locked_items.get(row["offered_item_id"]) != row["sender_id"]):
                    raise ValueError("Власник одного з товарів змінився. Створи нову заявку.")

                cur.execute("""
                    UPDATE exchange_requests SET status = %s WHERE request_id = %s
                """, (current_app.config["REQUEST_ACCEPTED"], request_id))
                cur.execute("""
                    INSERT INTO deals (
                        request_id, status, agreed_at, sender_confirmed, receiver_confirmed,
                        requested_item_title_snapshot, requested_item_image_snapshot,
                        offered_item_title_snapshot, offered_item_image_snapshot
                    )
                    SELECT %s, %s, CURRENT_TIMESTAMP, FALSE, FALSE,
                           wanted.title, wanted.image_path, offered.title, offered.image_path
                    FROM items wanted, items offered
                    WHERE wanted.item_id = %s AND offered.item_id = %s
                    ON CONFLICT (request_id) DO NOTHING
                """, (request_id, current_app.config["DEAL_ACTIVE"],
                      row["requested_item_id"], row["offered_item_id"]))
                cur.execute("""
                    UPDATE items SET is_available = FALSE
                    WHERE item_id IN (%s, %s)
                """, (row["requested_item_id"], row["offered_item_id"]))
    except ValueError as error:
        flash(str(error), "error")
        return redirect(url_for("exchanges.index"))

    flash("Заявку відхилено." if action == "reject" else "Обмін прийнято. Тепер обидва учасники мають підтвердити його завершення.", "success")
    return redirect(url_for("exchanges.index"))


@exchanges.route("/<int:request_id>/confirm", methods=["POST"])
def confirm(request_id):
    if "user_id" not in session:
        return redirect(url_for("auth.login"))

    try:
        with transaction() as cur:
            cur.execute("""
                SELECT er.sender_id, er.receiver_id, er.requested_item_id,
                       ri.item_id AS offered_item_id, d.status,
                       d.sender_confirmed, d.receiver_confirmed
                FROM exchange_requests er
                JOIN request_items ri ON ri.request_id = er.request_id
                JOIN deals d ON d.request_id = er.request_id
                WHERE er.request_id = %s
                FOR UPDATE OF d
            """, (request_id,))
            row = cur.fetchone()
            user_id = session["user_id"]
            if not row or user_id not in (row["sender_id"], row["receiver_id"]):
                raise ValueError("Угоду не знайдено.")
            if row["status"] != current_app.config["DEAL_ACTIVE"]:
                raise ValueError("Ця угода вже не очікує підтвердження.")

            if user_id == row["sender_id"]:
                cur.execute("UPDATE deals SET sender_confirmed = TRUE WHERE request_id = %s", (request_id,))
            else:
                cur.execute("UPDATE deals SET receiver_confirmed = TRUE WHERE request_id = %s", (request_id,))

            cur.execute("""
                SELECT sender_confirmed, receiver_confirmed
                FROM deals WHERE request_id = %s
            """, (request_id,))
            confirmations = cur.fetchone()
            if confirmations["sender_confirmed"] and confirmations["receiver_confirmed"]:
                # Передаємо обидва товари тільки після двох підтверджень.
                cur.execute("""
                    UPDATE items SET user_id = %s, is_available = TRUE, is_deleted = FALSE
                    WHERE item_id = %s
                """, (row["sender_id"], row["requested_item_id"]))
                cur.execute("""
                    UPDATE items SET user_id = %s, is_available = TRUE, is_deleted = FALSE
                    WHERE item_id = %s
                """, (row["receiver_id"], row["offered_item_id"]))
                cur.execute("""
                    UPDATE deals SET status = %s, completed_at = CURRENT_TIMESTAMP
                    WHERE request_id = %s
                """, (current_app.config["DEAL_COMPLETED"], request_id))
                completed = True
            else:
                completed = False
    except ValueError as error:
        flash(str(error), "error")
        return redirect(url_for("exchanges.index"))

    flash("Обмін завершено! Товари передані новим власникам." if completed
          else "Твоє підтвердження збережено. Очікуємо підтвердження іншого учасника.", "success")
    return redirect(url_for("exchanges.index"))
