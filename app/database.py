import sqlite3
from datetime import datetime
import bcrypt


DATABASE = "study_assistant.db"


# =========================================================
# DATABASE CONNECTION
# =========================================================

def get_connection():
    return sqlite3.connect(DATABASE)


# =========================================================
# CREATE TABLES
# =========================================================

def create_table():

    connection = get_connection()
    cursor = connection.cursor()

    # -------------------------
    # USERS
    # -------------------------

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            email TEXT UNIQUE NOT NULL,
            password TEXT NOT NULL,
            created_at TEXT NOT NULL
        )
    """)

    # -------------------------
    # DOCUMENTS
    # -------------------------

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS documents (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            filename TEXT NOT NULL,
            chunk_count INTEGER DEFAULT 0,
            uploaded_at TEXT NOT NULL,
            FOREIGN KEY (user_id) REFERENCES users(id)
        )
    """)

    # -------------------------
    # QUIZ HISTORY
    # -------------------------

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

    # -------------------------
    # CHAT HISTORY
    # -------------------------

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

    connection.close()


# =========================================================
# USER FUNCTIONS
# =========================================================

def create_user(name, email, password):

    connection = get_connection()
    cursor = connection.cursor()

    created_at = datetime.now().strftime(
        "%Y-%m-%d %H:%M:%S"
    )

    hashed_password = bcrypt.hashpw(
        password.encode("utf-8"),
        bcrypt.gensalt()
    ).decode("utf-8")

    try:

        cursor.execute("""
            INSERT INTO users
            (name, email, password, created_at)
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


def verify_password(password, hashed_password):

    return bcrypt.checkpw(
        password.encode("utf-8"),
        hashed_password.encode("utf-8")
    )


# =========================================================
# DOCUMENT FUNCTIONS
# =========================================================

def save_document(
    user_id,
    filename,
    chunk_count
):

    connection = get_connection()
    cursor = connection.cursor()

    uploaded_at = datetime.now().strftime(
        "%Y-%m-%d %H:%M:%S"
    )

    cursor.execute("""
        INSERT INTO documents
        (
            user_id,
            filename,
            chunk_count,
            uploaded_at
        )
        VALUES (?, ?, ?, ?)
    """, (
        user_id,
        filename,
        chunk_count,
        uploaded_at
    ))

    connection.commit()

    document_id = cursor.lastrowid

    connection.close()

    return document_id


def get_documents(user_id):

    connection = get_connection()
    cursor = connection.cursor()

    cursor.execute("""
        SELECT
            id,
            filename,
            chunk_count,
            uploaded_at
        FROM documents
        WHERE user_id = ?
        ORDER BY id DESC
    """, (user_id,))

    rows = cursor.fetchall()

    connection.close()

    documents = []

    for row in rows:

        documents.append({
            "id": row[0],
            "filename": row[1],
            "chunk_count": row[2],
            "uploaded_at": row[3]
        })

    return documents


def get_document_by_id(
    document_id,
    user_id
):

    connection = get_connection()
    cursor = connection.cursor()

    cursor.execute("""
        SELECT
            id,
            filename,
            chunk_count,
            uploaded_at
        FROM documents
        WHERE id = ?
        AND user_id = ?
    """, (
        document_id,
        user_id
    ))

    row = cursor.fetchone()

    connection.close()

    if row is None:
        return None

    return {
        "id": row[0],
        "filename": row[1],
        "chunk_count": row[2],
        "uploaded_at": row[3]
    }


def delete_document_record(
    document_id,
    user_id
):

    connection = get_connection()
    cursor = connection.cursor()

    cursor.execute("""
        DELETE FROM documents
        WHERE id = ?
        AND user_id = ?
    """, (
        document_id,
        user_id
    ))

    deleted = cursor.rowcount > 0

    connection.commit()

    connection.close()

    return deleted


# =========================================================
# QUIZ FUNCTIONS
# =========================================================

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


# =========================================================
# CHAT FUNCTIONS
# =========================================================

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