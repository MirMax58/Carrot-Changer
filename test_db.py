import psycopg2
from dotenv import load_dotenv
import os

load_dotenv()

try:
    conn = psycopg2.connect(
        host=os.getenv("DB_HOST"),
        port=os.getenv("DB_PORT"),
        database=os.getenv("DB_NAME"),
        user=os.getenv("DB_USER"),
        password=os.getenv("DB_PASSWORD")
    )

    print("Підключення до PostgreSQL успішне!")

    cursor = conn.cursor()
    cursor.execute("SELECT current_database();")

    print("База даних:", cursor.fetchone()[0])

    cursor.close()
    conn.close()

except Exception as error:
    print("Помилка підключення:", error)