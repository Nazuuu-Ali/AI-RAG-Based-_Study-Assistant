# 🤖 AI Study Assistant

An AI-powered study platform that helps students learn from their own study materials, ask questions, generate quizzes, track progress, and create personalized study plans.

The project uses **Retrieval-Augmented Generation (RAG)** to retrieve relevant information from uploaded PDFs before generating AI responses.

---

## 🚀 Features

### 🔐 Authentication & Security

- User Registration & Login
- JWT Authentication
- Password Hashing with bcrypt
- User-specific Data Isolation

### 📚 Document Intelligence

- Multiple PDF Upload
- PDF Text Extraction
- Smart Text Chunking
- Text Embeddings
- ChromaDB Vector Database
- Retrieval-Augmented Generation (RAG)
- Document Management
- AI Document Summarization
- AI Topic Explanation
- Source-aware AI Answers with PDF page references

### 🤖 AI Learning

- AI Question Answering
- Context-aware responses from uploaded study material
- AI-generated MCQs
- Interactive Quiz
- Automatic Quiz Scoring
- Personalized Study Planner

### 📊 Student Progress

- Quiz History
- Chat History
- Document Statistics
- User-specific study data

### 🎨 User Interface

- Professional Dashboard
- Responsive Layout
- Documents Management Interface
- Ask AI Interface
- Quiz Interface
- Study Planner
- Authentication Interface

---

## 🧠 How It Works

The application uses a **Retrieval-Augmented Generation (RAG)** pipeline.

```text
Student
   │
   ▼
Upload PDF
   │
   ▼
Extract Text
   │
   ▼
Split Text into Chunks
   │
   ▼
Generate Embeddings
   │
   ▼
Store in ChromaDB
   │
   ▼
Student Asks Question
   │
   ▼
Generate Question Embedding
   │
   ▼
Similarity Search
   │
   ▼
Retrieve Relevant Study Material
   │
   ▼
Build Context
   │
   ▼
AI Model
   │
   ▼
Answer + Sources
## 📸 Screenshots

### Dashboard

![AI Study Assistant Dashboard](screenshots/dashboard.png)