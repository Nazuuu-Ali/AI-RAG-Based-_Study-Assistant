import os
import json
from fastapi import FastAPI, UploadFile, File, Form, HTTPException
from fastapi.responses import HTMLResponse
from dotenv import load_dotenv
from openai import OpenAI

from app.database import (
    create_table,
    create_user,
    get_user_by_email,
    verify_password,
    save_quiz,
    get_quiz_history,
    save_chat,
    get_chat_history,
)

from app.rag import (
    extract_text_from_pdf,
    split_text,
    store_document,
    search_similar_chunks_with_sources,
    get_uploaded_documents,
    delete_document,
)


# =========================================================
# SETUP
# =========================================================

load_dotenv()

app = FastAPI(
    title="AI Study Assistant",
    version="1.0"
)

client = OpenAI(
    base_url="https://openrouter.ai/api/v1",
    api_key=os.getenv("OPENROUTER_API_KEY")
)

UPLOAD_FOLDER = "uploads"

os.makedirs(
    UPLOAD_FOLDER,
    exist_ok=True
)

create_table()


# =========================================================
# HOME
# =========================================================

@app.get("/", response_class=HTMLResponse)
def home():

    file_path = os.path.join(
        "app",
        "templates",
        "index.html"
    )

    with open(
        file_path,
        "r",
        encoding="utf-8"
    ) as file:

        return HTMLResponse(
            file.read()
        )


# =========================================================
# REGISTER
# =========================================================

@app.post("/register")
def register(
    name: str = Form(...),
    email: str = Form(...),
    password: str = Form(...)
):

    name = name.strip()
    email = email.strip().lower()

    if not name:
        raise HTTPException(
            status_code=400,
            detail="Name is required."
        )

    if len(password) < 6:
        raise HTTPException(
            status_code=400,
            detail="Password must contain at least 6 characters."
        )

    existing_user = get_user_by_email(email)

    if existing_user:
        raise HTTPException(
            status_code=400,
            detail="An account with this email already exists."
        )

    user_id = create_user(
        name,
        email,
        password
    )

    if user_id is None:
        raise HTTPException(
            status_code=400,
            detail="Unable to create account."
        )

    return {
        "message": "Registration successful.",
        "user": {
            "id": user_id,
            "name": name,
            "email": email
        }
    }


# =========================================================
# LOGIN
# =========================================================

@app.post("/login")
def login(
    email: str = Form(...),
    password: str = Form(...)
):

    email = email.strip().lower()

    user = get_user_by_email(email)

    if user is None:
        raise HTTPException(
            status_code=401,
            detail="Invalid email or password."
        )

    try:

        valid = verify_password(
            password,
            user["password"]
        )

    except Exception:

        valid = False

    if not valid:
        raise HTTPException(
            status_code=401,
            detail="Invalid email or password."
        )

    return {
        "message": "Login successful.",
        "user": {
            "id": user["id"],
            "name": user["name"],
            "email": user["email"]
        }
    }


# =========================================================
# ASK AI
# =========================================================

@app.get("/ask")
def ask_ai(
    question: str,
    user_id: int
):

    question = question.strip()

    if not question:
        raise HTTPException(
            status_code=400,
            detail="Question cannot be empty."
        )

    results = search_similar_chunks_with_sources(
        question,
        user_id,
        top_k=3
    )

    context_parts = []

    for item in results:

        context_parts.append(
            f"Source: {item['source']}\n"
            f"Content: {item['text']}"
        )

    context = "\n\n".join(
        context_parts
    )

    if context:

        prompt = f"""
You are an AI Study Assistant.

Answer the student's question using the
uploaded study material.

Study material:
{context}

Question:
{question}

Rules:
- Explain clearly.
- Prefer the uploaded material.
- Do not invent information.
- If the answer is not found in the uploaded material,
  clearly say so.
"""

    else:

        prompt = f"""
You are an AI Study Assistant.

The student has not uploaded relevant study material.

Question:
{question}

Answer clearly and educationally.
"""

    try:

        response = client.chat.completions.create(
            model="openrouter/free",
            messages=[
                {
                    "role": "user",
                    "content": prompt
                }
            ]
        )

        answer = (
            response
            .choices[0]
            .message
            .content
        )

    except Exception as error:

        raise HTTPException(
            status_code=500,
            detail=f"AI request failed: {str(error)}"
        )

    save_chat(
        user_id,
        question,
        answer
    )

    sources = []

    for item in results:

        sources.append({
            "source": item["source"],
            "distance": item["distance"]
        })

    return {
        "question": question,
        "answer": answer,
        "sources": sources
    }


# =========================================================
# UPLOAD PDFS
# =========================================================

@app.post("/upload-pdfs")
async def upload_pdfs(
    user_id: int = Form(...),
    files: list[UploadFile] = File(...)
):

    if not files:
        raise HTTPException(
            status_code=400,
            detail="Please select at least one PDF."
        )

    uploaded_files = []

    user_folder = os.path.join(
        UPLOAD_FOLDER,
        str(user_id)
    )

    os.makedirs(
        user_folder,
        exist_ok=True
    )

    for file in files:

        if not file.filename:
            continue

        filename = file.filename

        if not filename.lower().endswith(".pdf"):
            continue

        file_path = os.path.join(
            user_folder,
            filename
        )

        content = await file.read()

        with open(
            file_path,
            "wb"
        ) as output:

            output.write(content)

        try:

            text = extract_text_from_pdf(
                file_path
            )

            if not text.strip():

                os.remove(
                    file_path
                )

                continue

            chunks = split_text(
                text
            )

            store_document(
                chunks,
                filename,
                user_id
            )

            uploaded_files.append({
                "filename": filename,
                "chunks": len(chunks)
            })

        except Exception as error:

            print(
                "PDF processing error:",
                error
            )

    return {
        "message": "PDF upload completed.",
        "uploaded_files": uploaded_files
    }


# =========================================================
# GET DOCUMENTS
# =========================================================

@app.get("/uploaded-documents")
def uploaded_documents(
    user_id: int
):

    documents = get_uploaded_documents(
        user_id
    )

    return {
        "documents": documents
    }


# =========================================================
# DELETE DOCUMENT
# =========================================================

@app.delete("/delete-document")
def remove_document(
    filename: str,
    user_id: int
):

    deleted = delete_document(
        filename,
        user_id
    )

    user_folder = os.path.join(
        UPLOAD_FOLDER,
        str(user_id)
    )

    file_path = os.path.join(
        user_folder,
        filename
    )

    file_deleted = False

    if os.path.exists(file_path):

        try:

            os.remove(
                file_path
            )

            file_deleted = True

        except Exception as error:

            print(
                "File delete error:",
                error
            )

    return {
        "message": "Document deleted.",
        "rag_deleted": deleted,
        "file_deleted": file_deleted
    }


# =========================================================
# GENERATE MCQs
# =========================================================

@app.get("/generate-mcqs")
def generate_mcqs(
    user_id: int,
    topic: str = "",
    count: int = 5
):

    if count < 1:
        count = 1

    if count > 20:
        count = 20

    topic = topic.strip()

    search_topic = topic

    if not search_topic:
        search_topic = "important concepts"

    results = search_similar_chunks_with_sources(
        search_topic,
        user_id,
        top_k=5
    )

    context_parts = []

    for item in results:

        context_parts.append(
            f"Source: {item['source']}\n"
            f"Content: {item['text']}"
        )

    context = "\n\n".join(
        context_parts
    )

    prompt = f"""
You are an AI Study Assistant.

Create exactly {count} multiple-choice questions.

Topic:
{topic if topic else "General"}

Study material:
{context}

Return ONLY valid JSON.

Format:

[
  {{
    "question": "Question text",
    "options": [
      "Option A",
      "Option B",
      "Option C",
      "Option D"
    ],
    "answer": "Option A"
  }}
]

Rules:
- Exactly 4 options.
- One correct answer.
- The answer must exactly match one option.
- Do not add explanations.
"""

    try:

        response = client.chat.completions.create(
            model="openrouter/free",
            messages=[
                {
                    "role": "user",
                    "content": prompt
                }
            ]
        )

        content = (
            response
            .choices[0]
            .message
            .content
            .strip()
        )

        if content.startswith("```"):

            content = content.replace(
                "```json",
                ""
            )

            content = content.replace(
                "```",
                ""
            )

            content = content.strip()

        questions = json.loads(
            content
        )

    except json.JSONDecodeError:

        raise HTTPException(
            status_code=500,
            detail="AI returned invalid quiz data."
        )

    except Exception as error:

        raise HTTPException(
            status_code=500,
            detail=f"MCQ generation failed: {str(error)}"
        )

    return {
        "questions": questions,
        "topic": topic
    }


# =========================================================
# SAVE QUIZ
# =========================================================

@app.post("/save-quiz")
def save_quiz_result(
    user_id: int = Form(...),
    total_questions: int = Form(...),
    score: int = Form(...)
):

    if total_questions <= 0:

        raise HTTPException(
            status_code=400,
            detail="Invalid number of questions."
        )

    save_quiz(
        user_id,
        total_questions,
        score
    )

    percentage = (
        score /
        total_questions
    ) * 100

    return {
        "message": "Quiz result saved.",
        "score": score,
        "total_questions": total_questions,
        "percentage": round(
            percentage,
            2
        )
    }


# =========================================================
# QUIZ HISTORY
# =========================================================

@app.get("/quiz-history")
def quiz_history(
    user_id: int
):

    history = get_quiz_history(
        user_id
    )

    return {
        "history": history
    }


# =========================================================
# CHAT HISTORY
# =========================================================

@app.get("/chat-history")
def chat_history(
    user_id: int
):

    history = get_chat_history(
        user_id
    )

    return {
        "history": history
    }


# =========================================================
# STUDY PLAN
# =========================================================

@app.get("/study-plan")
def study_plan(
    subject: str,
    hours: int = 2
):

    subject = subject.strip()

    if not subject:

        raise HTTPException(
            status_code=400,
            detail="Subject is required."
        )

    prompt = f"""
Create a practical study plan.

Subject:
{subject}

Available time:
{hours} hours per day.

Include:
1. Learning
2. Practice
3. Revision
4. Breaks
5. Final review

Keep it simple and useful.
"""

    try:

        response = client.chat.completions.create(
            model="openrouter/free",
            messages=[
                {
                    "role": "user",
                    "content": prompt
                }
            ]
        )

        plan = (
            response
            .choices[0]
            .message
            .content
        )

    except Exception as error:

        raise HTTPException(
            status_code=500,
            detail=f"Study plan failed: {str(error)}"
        )

    return {
        "subject": subject,
        "hours": hours,
        "plan": plan
    }


# =========================================================
# STARTUP
# =========================================================

@app.on_event("startup")
def startup():

    print("=" * 50)
    print("AI Study Assistant started!")
    print("http://127.0.0.1:8000")
    print("=" * 50)