import sqlite3
from datetime import datetime
import bcrypt


DATABASE = "study_assistant.db"


# ==================================================
# DATABASE CONNECTION
# ==================================================

def get_connection():
    return sqlite3.connect(DATABASE)


# ==================================================
# CREATE DATABASE TABLES
# ==================================================

def create_table():

    connection = get_connection()
    cursor = connection.cursor()


    # ==================================================
    # USERS
    # ==================================================

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS users (

            id INTEGER PRIMARY KEY AUTOINCREMENT,

            name TEXT NOT NULL,

            email TEXT UNIQUE NOT NULL,

            password TEXT NOT NULL,

            created_at TEXT NOT NULL

        )
    """)


    # ==================================================
    # QUIZ HISTORY
    # ==================================================

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS quiz_history (

            id INTEGER PRIMARY KEY AUTOINCREMENT,

            user_id INTEGER,

            total_questions INTEGER NOT NULL,

            score INTEGER NOT NULL,

            percentage REAL NOT NULL,

            created_at TEXT NOT NULL

        )
    """)


    # ==================================================
    # CHAT HISTORY
    # ==================================================

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS chat_history (

            id INTEGER PRIMARY KEY AUTOINCREMENT,

            user_id INTEGER,

            question TEXT NOT NULL,

            answer TEXT NOT NULL,

            created_at TEXT NOT NULL

        )
    """)


    connection.commit()


    # ==================================================
    # ADD user_id TO OLD DATABASE
    # ==================================================

    try:

        cursor.execute("""
            ALTER TABLE quiz_history
            ADD COLUMN user_id INTEGER
        """)

    except sqlite3.OperationalError:

        pass


    try:

        cursor.execute("""
            ALTER TABLE chat_history
            ADD COLUMN user_id INTEGER
        """)

    except sqlite3.OperationalError:

        pass


    connection.commit()
    connection.close()


# ==================================================
# CREATE USER
# ==================================================

def create_user(
    name,
    email,
    password
):

    connection = get_connection()
    cursor = connection.cursor()


    created_at = datetime.now().strftime(
        "%Y-%m-%d %H:%M:%S"
    )


    # Hash password
    hashed_password = bcrypt.hashpw(
        password.encode("utf-8"),
        bcrypt.gensalt()
    ).decode("utf-8")


    try:

        cursor.execute("""
            INSERT INTO users
            (
                name,
                email,
                password,
                created_at
            )
            VALUES (?, ?, ?, ?)
        """, (
            name,
            email,
            hashed_password,
            created_at
        ))


        connection.commit()


        user_id = cursor.lastrowid


        connection.close()


        return user_id


    except sqlite3.IntegrityError:

        connection.close()

        return None


# ==================================================
# GET USER BY EMAIL
# ==================================================

def get_user_by_email(email):

    connection = get_connection()
    cursor = connection.cursor()


    cursor.execute("""
        SELECT
            id,
            name,
            email,
            password,
            created_at

        FROM users

        WHERE email = ?
    """, (email,))


    row = cursor.fetchone()


    connection.close()


    if row is None:

        return None


    return {

        "id": row[0],

        "name": row[1],

        "email": row[2],

        "password": row[3],

        "created_at": row[4]

    }


# ==================================================
# VERIFY PASSWORD
# ==================================================

def verify_password(
    password,
    hashed_password
):

    return bcrypt.checkpw(

        password.encode("utf-8"),

        hashed_password.encode("utf-8")

    )


# ==================================================
# SAVE QUIZ FOR USER
# ==================================================

def save_quiz(
    user_id,
    total_questions,
    score
):

    percentage = (
        score /
        total_questions
    ) * 100


    created_at = datetime.now().strftime(
        "%Y-%m-%d %H:%M:%S"
    )


    connection = get_connection()
    cursor = connection.cursor()


    cursor.execute("""
        INSERT INTO quiz_history
        (
            user_id,
            total_questions,
            score,
            percentage,
            created_at
        )
        VALUES (?, ?, ?, ?, ?)
    """, (
        user_id,
        total_questions,
        score,
        percentage,
        created_at
    ))


    connection.commit()
    connection.close()


# ==================================================
# GET QUIZ HISTORY FOR USER
# ==================================================

def get_quiz_history(user_id):

    connection = get_connection()
    cursor = connection.cursor()


    cursor.execute("""
        SELECT
            id,
            total_questions,
            score,
            percentage,
            created_at

        FROM quiz_history

        WHERE user_id = ?

        ORDER BY id DESC
    """, (user_id,))


    rows = cursor.fetchall()


    connection.close()


    history = []


    for row in rows:

        history.append({

            "id": row[0],

            "total_questions": row[1],

            "score": row[2],

            "percentage": round(
                row[3],
                2
            ),

            "created_at": row[4]

        })


    return history


# ==================================================
# SAVE CHAT FOR USER
# ==================================================

def save_chat(
    user_id,
    question,
    answer
):

    created_at = datetime.now().strftime(
        "%Y-%m-%d %H:%M:%S"
    )


    connection = get_connection()
    cursor = connection.cursor()


    cursor.execute("""
        INSERT INTO chat_history
        (
            user_id,
            question,
            answer,
            created_at
        )
        VALUES (?, ?, ?, ?)
    """, (
        user_id,
        question,
        answer,
        created_at
    ))


    connection.commit()
    connection.close()


# ==================================================
# GET CHAT HISTORY FOR USER
# ==================================================

def get_chat_history(user_id):

    connection = get_connection()
    cursor = connection.cursor()


    cursor.execute("""
        SELECT
            id,
            question,
            answer,
            created_at

        FROM chat_history

        WHERE user_id = ?

        ORDER BY id DESC
    """, (user_id,))


    rows = cursor.fetchall()


    connection.close()


    history = []


    for row in rows:

        history.append({

            "id": row[0],

            "question": row[1],

            "answer": row[2],

            "created_at": row[3]

        })


    return history