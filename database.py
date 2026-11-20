# Спільні функції роботи з PostgreSQL: окремі запити та транзакції.

import psycopg2
from contextlib import contextmanager
from psycopg2.extras import RealDictCursor
from flask import current_app


def get_db():
    return psycopg2.connect(
        host=current_app.config["DB_HOST"],
        port=current_app.config["DB_PORT"],
        dbname=current_app.config["DB_NAME"],
        user=current_app.config["DB_USER"],
        password=current_app.config["DB_PASSWORD"],
        cursor_factory=RealDictCursor,
    )


@contextmanager
def transaction():
    """Одна транзакція для пов'язаних змін у БД."""
    conn = get_db()
    try:
        with conn.cursor() as cur:
            yield cur
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def query(sql, params=(), one=False):
    conn = get_db()
    try:
        with conn.cursor() as cur:
            cur.execute(sql, params)
            if cur.description:
                result = cur.fetchone() if one else cur.fetchall()
            else:
                result = None
        conn.commit()
        return result
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()
