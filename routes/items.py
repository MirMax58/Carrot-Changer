# Каталог, особисті товари, завантаження фото та логічне видалення.

import os
import uuid

from flask import (
    Blueprint, current_app, flash, redirect, render_template,
    request, session, url_for,
)
from werkzeug.utils import secure_filename
from database import query

items = Blueprint("items", __name__, url_prefix="/items")
ALLOWED_EXTENSIONS = {"png", "jpg", "jpeg", "webp"}
MAX_IMAGE_SIZE = 5 * 1024 * 1024


def save_image(upload):
    """Зберігає фото в static/uploads і повертає відносний шлях."""
    if not upload or not upload.filename:
        return None

    safe_name = secure_filename(upload.filename)
    extension = safe_name.rsplit(".", 1)[-1].lower() if "." in safe_name else ""
    if extension not in ALLOWED_EXTENSIONS:
        raise ValueError("Дозволені формати фото: PNG, JPG, JPEG та WEBP.")

    data = upload.read(MAX_IMAGE_SIZE + 1)
    if not data:
        raise ValueError("Файл фотографії порожній.")
    if len(data) > MAX_IMAGE_SIZE:
        raise ValueError("Фотографія не повинна перевищувати 5 МБ.")

    # Перевіряємо сигнатуру, а не лише розширення файлу.
    signatures = {
        "png": data.startswith(b"\x89PNG\r\n\x1a\n"),
        "jpg": data.startswith(b"\xff\xd8\xff"),
        "jpeg": data.startswith(b"\xff\xd8\xff"),
        "webp": len(data) >= 12 and data[:4] == b"RIFF" and data[8:12] == b"WEBP",
    }
    if not signatures.get(extension, False):
        raise ValueError("Вміст файлу не відповідає формату зображення.")

    filename = f"{uuid.uuid4().hex}.{extension}"
    folder = os.path.join(current_app.static_folder, "uploads")
    os.makedirs(folder, exist_ok=True)
    with open(os.path.join(folder, filename), "wb") as image_file:
        image_file.write(data)
    return f"uploads/{filename}"


@items.route("/")
def catalog():
    if "user_id" not in session:
        return redirect(url_for("auth.login"))

    search = request.args.get("q", "").strip()
    category_id = request.args.get("category", "")
    sql = """
        SELECT i.item_id, i.title, i.description, i.color,
               i.is_available, i.is_deleted, i.image_path, i.user_id,
               c.category_name, u.full_name AS owner_name
        FROM items i
        JOIN categories c ON c.category_id = i.category_id
        JOIN users u ON u.user_id = i.user_id
        WHERE i.is_available = TRUE AND i.is_deleted = FALSE
    """
    params = []
    if search:
        sql += " AND (i.title ILIKE %s OR i.description ILIKE %s)"
        params.extend([f"%{search}%", f"%{search}%"])
    if category_id.isdigit():
        sql += " AND i.category_id = %s"
        params.append(int(category_id))
    sql += " ORDER BY i.created_at DESC"

    data = query(sql, tuple(params))
    categories = query(
        "SELECT category_id, category_name FROM categories ORDER BY category_name"
    )
    return render_template(
        "items/catalog.html", items=data, categories=categories,
        search=search, selected_category=category_id,
        current_user_id=session["user_id"],
    )


@items.route("/mine", methods=["GET", "POST"])
def mine():
    if "user_id" not in session:
        return redirect(url_for("auth.login"))

    if request.method == "POST":
        title = request.form.get("title", "").strip()
        description = request.form.get("description", "").strip()
        color = request.form.get("color", "").strip() or None
        category_id = request.form.get("category_id", "")

        if not title or not category_id.isdigit():
            flash("Вкажи назву та категорію.", "error")
            return redirect(url_for("items.mine"))

        image_path = None
        try:
            image_path = save_image(request.files.get("image"))
        except ValueError as error:
            flash(str(error), "error")
            return redirect(url_for("items.mine"))

        query("""
            INSERT INTO items (
                title, description, color, user_id, category_id,
                created_at, is_available, image_path, is_deleted
            )
            VALUES (%s, %s, %s, %s, %s, CURRENT_TIMESTAMP, TRUE, %s, FALSE)
        """, (
            title, description, color, session["user_id"],
            int(category_id), image_path,
        ))
        flash("Річ додано до каталогу.", "success")
        return redirect(url_for("items.mine"))

    # Показуємо і доступні речі, і речі, тимчасово заблоковані активним обміном.
    data = query("""
        SELECT i.item_id, i.title, i.description, i.color,
               i.is_available, i.image_path, c.category_name
        FROM items i
        JOIN categories c ON c.category_id = i.category_id
        WHERE i.user_id = %s AND i.is_deleted = FALSE
        ORDER BY i.created_at DESC
    """, (session["user_id"],))
    categories = query(
        "SELECT category_id, category_name FROM categories ORDER BY category_name"
    )
    return render_template("items/my_items.html", items=data, categories=categories)


@items.route("/<int:item_id>/delete", methods=["POST"])
def delete(item_id):
    if "user_id" not in session:
        return redirect(url_for("auth.login"))

    # Не дозволяємо приховати товар, поки за ним триває заявка або угода.
    active = query("""
        SELECT er.request_id
        FROM exchange_requests er
        LEFT JOIN deals d ON d.request_id = er.request_id
        WHERE (
            er.requested_item_id = %s
            OR EXISTS (
                SELECT 1 FROM request_items ri
                WHERE ri.request_id = er.request_id AND ri.item_id = %s
            )
        )
        AND (er.status = %s OR d.status = %s)
        LIMIT 1
    """, (
        item_id, item_id,
        current_app.config["REQUEST_PENDING"],
        current_app.config["DEAL_ACTIVE"],
    ), one=True)

    if active:
        flash("Не можна видалити річ, яка бере участь в активному обміні.", "error")
        return redirect(url_for("items.mine"))

    changed = query("""
        UPDATE items
        SET is_deleted = TRUE, is_available = FALSE
        WHERE item_id = %s AND user_id = %s AND is_deleted = FALSE
        RETURNING item_id
    """, (item_id, session["user_id"]), one=True)
    flash("Річ прибрано з платформи." if changed else "Не вдалося знайти цю річ.",
          "success" if changed else "error")
    return redirect(url_for("items.mine"))
