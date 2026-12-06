import os
import json
from pathlib import Path
from datetime import datetime, timedelta

import jwt
import requests

from dotenv import load_dotenv

from openai import OpenAI

from fastapi import (
    FastAPI,
    Depends,
    HTTPException,
    UploadFile,
    File
)

from fastapi.responses import HTMLResponse

from fastapi.security import (
    HTTPBearer,
    HTTPAuthorizationCredentials
)

from pydantic import BaseModel


# =========================================================
# DATABASE
# =========================================================

from app.database import (
    create_table,
    create_user,
    get_user_by_email,
    verify_password,
    update_user_password,

    save_quiz,
    get_quiz_history,

    save_chat,
    get_chat_history,

    save_document,
    get_documents,
    get_document_by_id,
    delete_document_record
)


# =========================================================
# RAG
# =========================================================

from app.rag import (
    extract_text_from_file,
    split_text,
    store_document,
    search_similar_chunks_with_sources,
    get_uploaded_documents,
    delete_document
)


# =========================================================
# ENVIRONMENT
# =========================================================

load_dotenv()


GROQ_API_KEY = os.getenv(
    "GROQ_API_KEY"
)

GROQ_MODEL = os.getenv(
    "GROQ_MODEL",
    "llama-3.1-8b-instant"
)


JWT_SECRET_KEY = os.getenv(
    "JWT_SECRET_KEY",
    "change-this-secret-in-vercel"
)


JWT_ALGORITHM = "HS256"

BASE_DIR = Path(__file__).resolve().parent
UPLOAD_BASE_DIR = os.path.join("/tmp", "uploads")


# =========================================================
# GROQ CLIENT
# =========================================================

client = OpenAI(

    base_url=
        "https://api.groq.com/openai/v1",

    api_key=
        GROQ_API_KEY

)


# =========================================================
# FASTAPI APP
# =========================================================

app = FastAPI(

    title="AI Study Assistant",

    version="1.0.0"

)


# =========================================================
# AUTH SECURITY
# =========================================================

security = HTTPBearer()


# =========================================================
# CREATE DATABASE TABLES
# =========================================================

try:
    create_table()
except Exception as error:
    print("Initial table creation warning:", error)


# =========================================================
# JWT TOKEN
# =========================================================

def create_access_token(
    user_id,
    email
):

    expire = (
        datetime.utcnow()
        + timedelta(hours=24)
    )


    payload = {

        "sub":
            str(user_id),

        "email":
            email,

        "exp":
            expire

    }


    token = jwt.encode(

        payload,

        JWT_SECRET_KEY,

        algorithm=JWT_ALGORITHM

    )


    return token


# =========================================================
# CURRENT USER
# =========================================================

def get_current_user(

    credentials:
        HTTPAuthorizationCredentials
        = Depends(security)

):

    token = credentials.credentials


    try:

        payload = jwt.decode(

            token,

            JWT_SECRET_KEY,

            algorithms=[
                JWT_ALGORITHM
            ]

        )


        user_id = payload.get(
            "sub"
        )


        email = payload.get(
            "email"
        )


        if user_id is None:

            raise HTTPException(

                status_code=401,

                detail=
                    "Invalid authentication token"

            )


        return {

            "id":
                int(user_id),

            "email":
                email

        }


    except jwt.ExpiredSignatureError:

        raise HTTPException(

            status_code=401,

            detail="Token has expired"

        )


    except jwt.InvalidTokenError:

        raise HTTPException(

            status_code=401,

            detail="Invalid authentication token"

        )


# =========================================================
# USER ACCESS CHECK
# =========================================================

def verify_user_access(
    requested_user_id,
    current_user
):

    if int(requested_user_id) != int(
        current_user["id"]
    ):

        raise HTTPException(

            status_code=403,

            detail="Access denied"

        )


# =========================================================
# REQUEST MODELS
# =========================================================

class RegisterRequest(BaseModel):

    name: str

    email: str

    password: str


class LoginRequest(BaseModel):

    email: str

    password: str


class ResetPasswordRequest(BaseModel):

    email: str

    new_password: str


class QuizRequest(BaseModel):

    total_questions: int

    score: int


class StudyPlanRequest(BaseModel):

    subject: str

    hours: int


# =========================================================
# HOME PAGE
# =========================================================

@app.get(
    "/",
    response_class=HTMLResponse
)
def home():

    candidate_paths = [
        BASE_DIR / "templates" / "index.html",
        BASE_DIR / "app" / "templates" / "index.html",
        Path("app/templates/index.html"),
    ]

    for template_path in candidate_paths:
        if template_path.exists():
            return template_path.read_text(encoding="utf-8")

    return """
    <h1>
        AI Study Assistant
    </h1>
    <p>
        Frontend file not found.
    </p>
    """


# =========================================================
# REGISTER
# =========================================================

@app.post("/register")
def register(
    data: RegisterRequest
):

    name = data.name.strip()

    email = data.email.strip().lower()

    password = data.password


    if not name:

        raise HTTPException(

            status_code=400,

            detail="Name is required"

        )


    if not email:

        raise HTTPException(

            status_code=400,

            detail="Email is required"

        )


    if len(password) < 6:

        raise HTTPException(

            status_code=400,

            detail=
                "Password must contain at least 6 characters"

        )


    existing_user = get_user_by_email(
        email
    )


    if existing_user:

        raise HTTPException(

            status_code=400,

            detail="Email already registered"

        )


    user_id = create_user(

        name,

        email,

        password

    )


    if user_id is None:

        raise HTTPException(

            status_code=400,

            detail="Could not create account"

        )


    token = create_access_token(

        user_id,

        email

    )


    return {

        "message":
            "Registration successful",

        "access_token":
            token,

        "token_type":
            "bearer",

        "user": {

            "id":
                user_id,

            "name":
                name,

            "email":
                email

        }

    }


# =========================================================
# LOGIN
# =========================================================

@app.post("/login")
def login(
    data: LoginRequest
):

    email = data.email.strip().lower()

    password = data.password


    user = get_user_by_email(
        email
    )


    if user is None:

        raise HTTPException(

            status_code=401,

            detail=
                "Invalid email or password"

        )


    try:

        password_valid = verify_password(

            password,

            user["password"]

        )


    except Exception:

        password_valid = False


    if not password_valid:

        raise HTTPException(

            status_code=401,

            detail=
                "Invalid email or password"

        )


    token = create_access_token(

        user["id"],

        user["email"]

    )


    return {

        "message":
            "Login successful",

        "access_token":
            token,

        "token_type":
            "bearer",

        "user": {

            "id":
                user["id"],

            "name":
                user["name"],

            "email":
                user["email"]

        }

    }


# =========================================================
# FORGOT / RESET PASSWORD
# =========================================================

@app.post("/reset-password")
def reset_password(
    data: ResetPasswordRequest
):

    email = data.email.strip().lower()

    new_password = data.new_password


    if not email:

        raise HTTPException(

            status_code=400,

            detail="Email is required"

        )


    if len(new_password) < 6:

        raise HTTPException(

            status_code=400,

            detail=
                "Password must contain at least 6 characters"

        )


    user = get_user_by_email(
        email
    )


    if user is None:

        raise HTTPException(

            status_code=404,

            detail="No account found with this email"

        )


    updated = update_user_password(

        email,

        new_password

    )


    if not updated:

        raise HTTPException(

            status_code=500,

            detail="Could not reset password"

        )


    return {

        "message":
            "Password reset successful. Please login with your new password."

    }


# =========================================================
# UPLOAD DOCUMENTS
# =========================================================

@app.post("/upload-pdfs")
async def upload_pdfs(
    files: list[UploadFile] = File(...),
    current_user=Depends(get_current_user)
):

    user_id = current_user["id"]

    if not files:
        raise HTTPException(
            status_code=400,
            detail="Please upload at least one file"
        )

    allowed_extensions = {
        ".pdf",
        ".docx",
        ".pptx",
        ".xlsx",
        ".txt",
        ".csv",
        ".md"
    }

    upload_directory = os.path.join(
        UPLOAD_BASE_DIR,
        str(user_id)
    )

    os.makedirs(
        upload_directory,
        exist_ok=True
    )

    uploaded_files = []
    skipped_files = []

    for file in files:

        if not file.filename:
            continue

        safe_filename = os.path.basename(
            file.filename
        )

        extension = os.path.splitext(
            safe_filename
        )[1].lower()

        if extension not in allowed_extensions:

            skipped_files.append(
                safe_filename
            )

            continue

        file_path = os.path.join(
            upload_directory,
            safe_filename
        )

        try:

            file_content = await file.read()

            with open(
                file_path,
                "wb"
            ) as saved_file:

                saved_file.write(
                    file_content
                )

        except Exception as error:

            print(
                "File save error:",
                error
            )

            skipped_files.append(
                safe_filename
            )

            continue

        try:

            pages = extract_text_from_file(
                file_path
            )

        except Exception as error:

            print(
                "File extraction error:",
                error
            )

            if os.path.exists(file_path):

                os.remove(
                    file_path
                )

            skipped_files.append(
                safe_filename
            )

            continue

        if not pages:

            print(
                "No text found:",
                safe_filename
            )

            if os.path.exists(file_path):

                os.remove(
                    file_path
                )

            skipped_files.append(
                safe_filename
            )

            continue

        chunks = split_text(
            pages
        )

        if not chunks:

            print(
                "No chunks created:",
                safe_filename
            )

            if os.path.exists(file_path):

                os.remove(
                    file_path
                )

            skipped_files.append(
                safe_filename
            )

            continue

        try:

            chunk_count = store_document(
                chunks,
                safe_filename,
                user_id
            )

        except Exception as error:

            print(
                "Vector storage error:",
                error
            )

            if os.path.exists(file_path):

                os.remove(
                    file_path
                )

            skipped_files.append(
                safe_filename
            )

            continue

        save_document(
            user_id=user_id,
            filename=safe_filename,
            chunk_count=chunk_count
        )

        uploaded_files.append({

            "filename":
                safe_filename,

            "chunk_count":
                chunk_count

        })

    if not uploaded_files:

        raise HTTPException(
            status_code=400,
            detail=
                "No supported files could be processed."
        )

    return {

        "message":
            "Files uploaded successfully.",

        "uploaded_files":
            uploaded_files,

        "skipped_files":
            skipped_files

    }


# =========================================================
# GET DOCUMENTS
# =========================================================

@app.get("/documents")
def documents(

    current_user=
        Depends(get_current_user)

):

    user_id = current_user["id"]


    documents = get_documents(

        user_id

    )


    return {

        "documents":
            documents,

        "count":
            len(documents)

    }


# =========================================================
# GET UPLOADED DOCUMENT NAMES
# =========================================================

@app.get("/uploaded-documents")
def uploaded_documents(

    current_user=
        Depends(get_current_user)

):

    user_id = current_user["id"]


    documents = get_uploaded_documents(

        user_id

    )


    return {

        "documents":
            documents

    }


# =========================================================
# DELETE DOCUMENT
# =========================================================

@app.delete(
    "/documents/{document_id}"
)
def delete_document_by_id(

    document_id: int,

    current_user=
        Depends(get_current_user)

):

    user_id = current_user["id"]


    document = get_document_by_id(

        document_id,

        user_id

    )


    if document is None:

        raise HTTPException(

            status_code=404,

            detail="Document not found"

        )


    filename = document["filename"]


    vector_deleted = delete_document(

        filename,

        user_id

    )


    database_deleted = (
        delete_document_record(

            document_id,

            user_id

        )
    )


    file_path = os.path.join(

        UPLOAD_BASE_DIR,

        str(user_id),

        filename

    )


    if os.path.exists(file_path):

        try:

            os.remove(file_path)

        except Exception as error:

            print(

                "File deletion error:",

                error

            )


    return {

        "message":
            "Document deleted successfully",

        "filename":
            filename,

        "database_deleted":
            database_deleted,

        "vector_data_deleted":
            vector_deleted

    }


# =========================================================
# ASK AI — RAG
# =========================================================
@app.get("/ask")
def ask_ai(
    question: str,
    user_id: int,
    current_user=Depends(get_current_user)
):

    verify_user_access(user_id, current_user)

    question = question.strip()

    if not question:
        raise HTTPException(
            status_code=400,
            detail="Question cannot be empty"
        )

    results = search_similar_chunks_with_sources(
        question=question,
        user_id=user_id,
        top_k=5
    )

    print("=================================")
    print("QUESTION:", question)
    print("USER ID:", user_id)
    print("RAG RESULTS:", len(results))

    for result in results:
        print("SOURCE:", result["source"])
        print("PAGE:", result["page"])
        print("DISTANCE:", result["distance"])

    print("=================================")

    if not results:

        answer = (
            "I couldn't find the answer to this "
            "question in your uploaded study material."
        )

        save_chat(
            user_id,
            question,
            answer
        )

        return {
            "question": question,
            "answer": answer,
            "sources": []
        }

    context_parts = []

    for result in results:

        context_parts.append(
            f"""
SOURCE:
{result['source']}

PAGE:
{result['page']}

CONTENT:
{result['text']}
"""
        )

    context = "\n\n".join(context_parts)

    prompt = f"""
You are an AI Study Assistant.

Your job is to answer the user's question
using the uploaded study material.

IMPORTANT RULES:

1. Use the provided study material.
2. Do not invent information.
3. Do not make up facts.
4. If the answer is present in the material,
   answer it clearly.
5. You can explain difficult concepts in
   simple language.
6. Stay faithful to the uploaded material.
7. If the material genuinely does not contain
   the answer, respond with:

I couldn't find the answer to this question
in your uploaded study material.

UPLOADED STUDY MATERIAL:
{context}

USER QUESTION:
{question}

ANSWER:
"""

    try:

        response = requests.post(
            "https://api.groq.com/openai/v1/chat/completions",
            headers={
                "Authorization": f"Bearer {GROQ_API_KEY}",
                "Content-Type": "application/json"
            },
            json={
                "model": GROQ_MODEL,
                "messages": [
                    {
                        "role": "user",
                        "content": prompt
                    }
                ]
            },
            timeout=120
        )

        response.raise_for_status()

        data = response.json()

        answer = data["choices"][0]["message"]["content"]

    except Exception as error:

        print("Groq error:", error)

        raise HTTPException(
            status_code=500,
            detail="AI service error. Please try again."
        )

    save_chat(
        user_id,
        question,
        answer
    )

    sources = []

    for result in results:

        sources.append({
            "source": result["source"],
            "page": result["page"],
            "distance": result["distance"]
        })

    return {
        "question": question,
        "answer": answer,
        "sources": sources
    }


# =========================================================
# GENERATE MCQs
# =========================================================

@app.get("/generate-mcqs")
def generate_mcqs(

    topic: str,

    user_id: int,

    count: int = 5,

    current_user=
        Depends(get_current_user)

):

    verify_user_access(

        user_id,

        current_user

    )


    if count < 1 or count > 20:

        raise HTTPException(

            status_code=400,

            detail=
                "Count must be between 1 and 20"

        )


    topic = topic.strip()


    if not topic:

        raise HTTPException(

            status_code=400,

            detail="Topic is required"

        )


    results = (
        search_similar_chunks_with_sources(

            question=topic,

            user_id=user_id,

            top_k=8

        )
    )


    if not results:

        raise HTTPException(

            status_code=404,

            detail=
                "No relevant study material found"

        )


    context_parts = []


    for result in results:

        context_parts.append(

            f"""

PAGE:
{result['page']}

CONTENT:

{result['text']}

"""

        )


    context = "\n\n".join(
        context_parts
    )


    prompt = f"""

You are an AI Study Assistant.

Create {count} multiple-choice questions.

Use ONLY the study material below.

Do not use general knowledge.

Do not invent facts.

TOPIC:

{topic}


STUDY MATERIAL:

{context}


Return ONLY valid JSON.

Required format:

[
  {{
    "question": "Question",
    "options": [
      "Option A",
      "Option B",
      "Option C",
      "Option D"
    ],
    "answer": "Correct option"
  }}
]

"""


    try:

        response = client.chat.completions.create(

            model=GROQ_MODEL,

            messages=[

                {

                    "role":
                        "user",

                    "content":
                        prompt

                }

            ]

        )


        raw_answer = (
            response
            .choices[0]
            .message
            .content
        )


    except Exception as error:

        print(
            "MCQ AI error:",
            error
        )


        raise HTTPException(

            status_code=500,

            detail=
                "AI service error"

        )


    try:

        clean_answer = raw_answer.strip()

        if clean_answer.startswith("```"):

            clean_answer = (
                clean_answer
                .replace("```json", "")
                .replace("```", "")
                .strip()
            )

        questions = json.loads(clean_answer)

    except Exception as error:

        print(
            "MCQ JSON error:",
            error
        )

        raise HTTPException(
            status_code=500,
            detail="AI returned invalid MCQ format"
        )


    return {

        "topic":
            topic,

        "questions":
            questions

    }


# =========================================================
# SAVE QUIZ
# =========================================================

@app.post("/save-quiz")
def save_quiz_result(

    user_id: int,

    data: QuizRequest,

    current_user=
        Depends(get_current_user)

):

    verify_user_access(

        user_id,

        current_user

    )


    if data.total_questions <= 0:

        raise HTTPException(

            status_code=400,

            detail=
                "Total questions must be greater than zero"

        )


    if data.score < 0:

        raise HTTPException(

            status_code=400,

            detail=
                "Score cannot be negative"

        )


    if data.score > data.total_questions:

        raise HTTPException(

            status_code=400,

            detail=
                "Score cannot exceed total questions"

        )


    save_quiz(

        user_id,

        data.total_questions,

        data.score

    )


    percentage = (

        data.score /

        data.total_questions

    ) * 100


    return {

        "message":
            "Quiz saved successfully",

        "score":
            data.score,

        "total_questions":
            data.total_questions,

        "percentage":
            round(
                percentage,
                2
            )

    }


# =========================================================
# QUIZ HISTORY
# =========================================================

@app.get("/quiz-history")
def quiz_history(

    user_id: int,

    current_user=
        Depends(get_current_user)

):

    verify_user_access(

        user_id,

        current_user

    )


    history = get_quiz_history(

        user_id

    )


    return {

        "history":
            history

    }


# =========================================================
# CHAT HISTORY
# =========================================================

@app.get("/chat-history")
def chat_history(

    user_id: int,

    current_user=
        Depends(get_current_user)

):

    verify_user_access(

        user_id,

        current_user

    )


    history = get_chat_history(

        user_id

    )


    return {

        "history":
            history

    }


# =========================================================
# STUDY PLAN
# =========================================================

@app.post("/study-plan")
def study_plan(

    data: StudyPlanRequest

):

    subject = data.subject.strip()


    if not subject:

        raise HTTPException(

            status_code=400,

            detail=
                "Subject is required"

        )


    if data.hours < 1 or data.hours > 24:

        raise HTTPException(

            status_code=400,

            detail=
                "Hours must be between 1 and 24"

        )


    total_hours = data.hours


    theory_hours = round(

        total_hours * 0.4,

        1

    )


    practice_hours = round(

        total_hours * 0.4,

        1

    )


    revision_hours = round(

        total_hours * 0.2,

        1

    )


    return {

        "subject":
            subject,

        "total_hours":
            total_hours,

        "plan": {

            "theory":
                theory_hours,

            "practice":
                practice_hours,

            "revision":
                revision_hours

        }

    }


# =========================================================
# STARTUP
# =========================================================

@app.on_event("startup")
async def startup_event():

    try:
        create_table()
    except Exception as error:
        print("Startup table creation warning:", error)

    print(
        "========================================"
    )

    print(
        "AI Study Assistant started successfully."
    )

    print(
        "RAG system: ACTIVE"
    )

    print(
        "Groq API: ACTIVE"
    )

    print(
        "========================================"
    )


# =========================================================
# SUMMARIZE DOCUMENT
# =========================================================

@app.get("/summarize-document")
def summarize_document(
    source: str,
    user_id: int
):
    try:

        user_id = int(user_id)

        results = search_similar_chunks_with_sources(
            "Give a complete summary of this document",
            user_id,
            top_k=10
        )

        document_results = [
            item
            for item in results
            if item.get("source") == source
        ]

        if not document_results:
            raise HTTPException(
                status_code=404,
                detail="Could not find content from this document."
            )

        context = "\n\n".join(
            item["text"]
            for item in document_results
        )

        prompt = f"""
You are an AI study assistant.

Summarize the following study material.

Rules:
- Use only the provided study material.
- Do not invent information.
- Keep the important concepts, definitions, facts and key points.
- Organize the summary with clear headings and bullet points.
- Make it useful for a university student.

STUDY MATERIAL:

{context}

SUMMARY:
"""

        response = client.chat.completions.create(
            model=GROQ_MODEL,
            messages=[
                {
                    "role": "system",
                    "content": (
                        "You are a helpful academic study assistant."
                    )
                },
                {
                    "role": "user",
                    "content": prompt
                }
            ]
        )

        answer = response.choices[0].message.content

        return {
            "source": source,
            "summary": answer
        }

    except HTTPException:
        raise

    except Exception as error:

        print("Summarize error:", error)

        raise HTTPException(
            status_code=500,
            detail="Failed to summarize document."
        )


# =========================================================
# EXPLAIN TOPIC
# =========================================================
@app.get("/explain-topic")
def explain_topic(
    topic: str,
    user_id: int
):
    try:

        user_id = int(user_id)

        if not topic.strip():
            raise HTTPException(
                status_code=400,
                detail="Topic is required."
            )

        results = search_similar_chunks_with_sources(
            topic,
            user_id,
            top_k=5
        )

        if not results:
            raise HTTPException(
                status_code=404,
                detail="Could not find this topic in your uploaded study material."
            )

        context = "\n\n".join(
            item["text"]
            for item in results
        )

        prompt = f"""
You are an AI study assistant.

Explain the topic below using the provided study material.

Topic:
{topic}

Study Material:
{context}

Rules:
- Use the study material as the primary source.
- Do not invent facts.
- Explain the concept in simple language.
- Break difficult ideas into smaller parts.
- Give a simple example when supported by the material.
- Make it suitable for a university student.

EXPLANATION:
"""

        response = client.chat.completions.create(
            model=GROQ_MODEL,
            messages=[
                {
                    "role": "system",
                    "content": "You are a helpful academic study assistant."
                },
                {
                    "role": "user",
                    "content": prompt
                }
            ]
        )

        answer = response.choices[0].message.content

        return {
            "topic": topic,
            "explanation": answer
        }

    except HTTPException:
        raise

    except Exception as error:

        print("Explain topic error:", error)

        raise HTTPException(
            status_code=500,
            detail="Failed to explain topic."
        )
