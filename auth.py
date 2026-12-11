
import sqlite3
from werkzeug.security import generate_password_hash, check_password_hash

DATABASE = "database/pothole_system.db"


def register_user(full_name, email, password):
    connection = sqlite3.connect(DATABASE)
    cursor = connection.cursor()

    try:
        hashed_password = generate_password_hash(password)

        cursor.execute("""
            INSERT INTO users (full_name, email, password)
            VALUES (?, ?, ?)
        """, (full_name, email, hashed_password))

        connection.commit()
        return True, "Registration successful!"

    except sqlite3.IntegrityError:
        return False, "Email already registered."

    finally:
        connection.close()


def login_user(email, password):
    connection = sqlite3.connect(DATABASE)
    cursor = connection.cursor()

    cursor.execute(
        "SELECT user_id, full_name, email, password FROM users WHERE email = ?",
        (email,)
    )

    user = cursor.fetchone()
    connection.close()

    if user and check_password_hash(user[3], password):
        return {
            "user_id": user[0],
            "full_name": user[1],
            "email": user[2]
        }

    return None
