# 🎓 AI Study Assistant

An AI-powered study platform that helps students learn from their own study materials, ask questions, generate quizzes, track progress, and create personalized study plans.

## 🚀 Features

- 🔐 User Registration & Login
- 🔑 JWT Authentication
- 🔒 Password Hashing with bcrypt
- 📚 Multiple PDF Upload
- 📄 PDF Text Extraction
- 🧩 Smart Text Chunking
- 🧠 Text Embeddings
- 🗄️ ChromaDB Vector Database
- 🔎 Retrieval-Augmented Generation (RAG)
- 🤖 AI Question Answering
- 📖 Source-aware AI Answers
- 📝 AI MCQ Generator
- 🎯 Interactive Quiz
- 📊 Automatic Quiz Scoring
- 📈 Quiz History
- 💬 Chat History
- 📅 AI Study Planner
- 🗑️ Document Management
- 👤 User-specific Data Isolation
- 🎨 Professional Dashboard UI

---

## 🧠 How It Works

The application uses a Retrieval-Augmented Generation (RAG) pipeline.

```text
Student
   ↓
Upload PDF
   ↓
Extract Text
   ↓
Split into Chunks
   ↓
Generate Embeddings
   ↓
Store in ChromaDB
   ↓
Student asks Question
   ↓
Similarity Search
   ↓
Relevant Study Material
   ↓
AI Model
   ↓
Answer + Sources