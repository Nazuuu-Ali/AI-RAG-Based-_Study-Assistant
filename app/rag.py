from pypdf import PdfReader
from docx import Document
from pptx import Presentation
from openpyxl import load_workbook
from collections import Counter
import math
import json
import uuid
import csv
import re
import os


# ==========================================
# SERVERLESS STORAGE PATH (/tmp)
# ==========================================

STORE_PATH = os.path.join("/tmp", "rag_store.json")


def _load_store():
    if not os.path.exists(STORE_PATH):
        return []
    try:
        with open(STORE_PATH, "r", encoding="utf-8") as file:
            data = json.load(file)
            return data if isinstance(data, list) else []
    except Exception as error:
        print("RAG store read error:", error)
        return []


def _save_store(records):
    try:
        with open(STORE_PATH, "w", encoding="utf-8") as file:
            json.dump(records, file, ensure_ascii=False)
    except Exception as error:
        print("RAG store write error:", error)


# ==========================================
# LIGHTWEIGHT TOKENIZER & SIMILARITY
# ==========================================

STOP_WORDS = {
    "the", "is", "are", "was", "were", "a", "an", "and", "or", "but",
    "in", "on", "at", "to", "for", "of", "with", "by", "as", "from",
    "this", "that", "these", "those", "it", "its", "be", "been", "being",
    "have", "has", "had", "do", "does", "did", "will", "would", "can",
    "could", "should", "may", "might", "what", "which", "who", "whom",
    "whose", "where", "when", "why", "how", "about", "into", "through"
}


def _tokenize(text):
    tokens = re.findall(r"[a-zA-Z0-9]+", text.lower())
    return [t for t in tokens if len(t) > 1 and t not in STOP_WORDS]


def _compute_tfidf_vectors(docs_tokens):
    total_docs = len(docs_tokens)
    if total_docs == 0:
        return [], {}

    df = Counter()
    for tokens in docs_tokens:
        for term in set(tokens):
            df[term] += 1

    idf = {
        term: math.log((total_docs + 1) / (freq + 1)) + 1.0
        for term, freq in df.items()
    }

    vectors = []
    for tokens in docs_tokens:
        if not tokens:
            vectors.append({})
            continue
        tf = Counter(tokens)
        length = len(tokens)
        vec = {
            term: (count / length) * idf.get(term, 1.0)
            for term, count in tf.items()
        }
        vectors.append(vec)

    return vectors, idf


def _cosine_similarity(vec_a, vec_b):
    if not vec_a or not vec_b:
        return 0.0

    common_terms = set(vec_a.keys()) & set(vec_b.keys())
    dot = sum(vec_a[t] * vec_b[t] for t in common_terms)

    norm_a = math.sqrt(sum(v * v for v in vec_a.values()))
    norm_b = math.sqrt(sum(v * v for v in vec_b.values()))

    if norm_a == 0.0 or norm_b == 0.0:
        return 0.0

    return dot / (norm_a * norm_b)


# ==========================================
# FILE TEXT EXTRACTION
# ==========================================

def extract_text_from_file(file_path):

    extension = os.path.splitext(file_path)[1].lower()

    print("================================")
    print("FILE EXTRACTION STARTED")
    print(f"File: {file_path}")
    print(f"Type: {extension}")
    print("================================")

    # --------------------------------------
    # PDF
    # --------------------------------------

    if extension == ".pdf":

        reader = PdfReader(file_path)

        pages = []

        for page_number, page in enumerate(reader.pages, start=1):

            page_text = page.extract_text()

            if page_text and page_text.strip():

                pages.append({
                    "page": page_number,
                    "text": page_text.strip()
                })

        print(f"PDF extracted pages: {len(pages)}")

        return pages

    # --------------------------------------
    # DOCX
    # --------------------------------------

    elif extension == ".docx":

        document = Document(file_path)

        paragraphs = []

        for paragraph in document.paragraphs:

            text = paragraph.text.strip()

            if text:
                paragraphs.append(text)

        full_text = "\n".join(paragraphs)

        if not full_text:
            return []

        return [
            {
                "page": 1,
                "text": full_text
            }
        ]

    # --------------------------------------
    # PPTX
    # --------------------------------------

    elif extension == ".pptx":

        presentation = Presentation(file_path)

        slides = []

        for slide_number, slide in enumerate(
            presentation.slides,
            start=1
        ):

            slide_text = []

            for shape in slide.shapes:

                if hasattr(shape, "text"):

                    text = shape.text.strip()

                    if text:
                        slide_text.append(text)

            combined_text = "\n".join(slide_text)

            if combined_text:

                slides.append({
                    "page": slide_number,
                    "text": combined_text
                })

        print(f"PPTX extracted slides: {len(slides)}")

        return slides

    # --------------------------------------
    # XLSX
    # --------------------------------------

    elif extension == ".xlsx":

        workbook = load_workbook(
            file_path,
            data_only=True
        )

        sheets = []

        for sheet_number, worksheet in enumerate(
            workbook.worksheets,
            start=1
        ):

            rows = []

            for row in worksheet.iter_rows(
                values_only=True
            ):

                values = []

                for value in row:

                    if value is not None:

                        values.append(str(value))

                if values:

                    rows.append(" | ".join(values))

            sheet_text = "\n".join(rows)

            if sheet_text:

                sheets.append({
                    "page": sheet_number,
                    "text": (
                        f"Sheet: {worksheet.title}\n"
                        f"{sheet_text}"
                    )
                })

        print(f"XLSX extracted sheets: {len(sheets)}")

        return sheets

    # --------------------------------------
    # CSV
    # --------------------------------------

    elif extension == ".csv":

        rows = []

        with open(
            file_path,
            "r",
            encoding="utf-8-sig",
            newline=""
        ) as file:

            reader = csv.reader(file)

            for row in reader:

                if row:

                    rows.append(
                        " | ".join(row)
                    )

        full_text = "\n".join(rows)

        if not full_text:
            return []

        return [
            {
                "page": 1,
                "text": full_text
            }
        ]

    # --------------------------------------
    # TXT / MD
    # --------------------------------------

    elif extension in [".txt", ".md"]:

        with open(
            file_path,
            "r",
            encoding="utf-8"
        ) as file:

            text = file.read().strip()

        if not text:
            return []

        return [
            {
                "page": 1,
                "text": text
            }
        ]

    # --------------------------------------
    # UNSUPPORTED
    # --------------------------------------

    else:

        raise ValueError(
            f"Unsupported file type: {extension}"
        )


# ==========================================
# OLD PDF FUNCTION
# ==========================================

def extract_text_from_pdf(pdf_path):

    return extract_text_from_file(pdf_path)


# ==========================================
# TEXT CHUNKING
# ==========================================

def split_text(pages, chunk_size=800, overlap=150):

    chunks = []

    step = chunk_size - overlap

    for page_data in pages:

        page_number = page_data["page"]

        text = page_data["text"]

        start = 0

        while start < len(text):

            end = start + chunk_size

            chunk_text = text[start:end].strip()

            if chunk_text:

                chunks.append({
                    "text": chunk_text,
                    "page": page_number
                })

            start += step

    print(f"Created chunks: {len(chunks)}")

    return chunks


# ==========================================
# STORE DOCUMENT
# ==========================================

def store_document(new_chunks, source, user_id):

    user_id = str(user_id)

    if not new_chunks:
        print("No chunks to store.")
        return 0

    records = _load_store()

    # Remove old version of same file for this user
    records = [
        item for item in records
        if not (
            item.get("source") == str(source)
            and str(item.get("user_id")) == user_id
        )
    ]

    for chunk in new_chunks:
        records.append({
            "id": str(uuid.uuid4()),
            "text": chunk["text"],
            "source": str(source),
            "user_id": user_id,
            "page": int(chunk["page"])
        })

    _save_store(records)

    print("================================")
    print("DOCUMENT STORED")
    print(f"User ID: {user_id}")
    print(f"Source: {source}")
    print(f"Chunks stored: {len(new_chunks)}")
    print(f"Total stored chunks: {len(records)}")
    print("================================")

    return len(new_chunks)


# ==========================================
# SEARCH RAG
# ==========================================

def search_similar_chunks_with_sources(
    question,
    user_id,
    top_k=5
):

    user_id = str(user_id)

    print("================================")
    print("RAG SEARCH STARTED")
    print(f"Question: {question}")
    print(f"User ID: {user_id}")

    records = _load_store()

    user_records = [
        item for item in records
        if str(item.get("user_id")) == user_id
    ]

    if not user_records:
        print("No documents found for user.")
        print("================================")
        return []

    docs_tokens = [_tokenize(item["text"]) for item in user_records]
    doc_vectors, idf = _compute_tfidf_vectors(docs_tokens)

    q_tokens = _tokenize(question)
    if not q_tokens:
        # Fallback: return top_k chunks in order (useful for general summary queries)
        selected = user_records[:top_k]
        return [
            {
                "text": item["text"],
                "source": item.get("source", "Unknown document"),
                "page": item.get("page", "Unknown"),
                "distance": 0.5
            }
            for item in selected
        ]

    q_tf = Counter(q_tokens)
    q_len = len(q_tokens)
    q_vec = {
        term: (count / q_len) * idf.get(term, 1.0)
        for term, count in q_tf.items()
    }

    scored = []
    for item, doc_vec in zip(user_records, doc_vectors):
        sim = _cosine_similarity(q_vec, doc_vec)
        scored.append((sim, item))

    scored.sort(key=lambda pair: pair[0], reverse=True)

    top_items = scored[:top_k]

    output = []
    for sim, item in top_items:
        output.append({
            "text": item["text"],
            "source": item.get("source", "Unknown document"),
            "page": item.get("page", "Unknown"),
            "distance": round(1.0 - sim, 4)
        })

    print(f"Final RAG results: {len(output)}")
    print("================================")

    return output


# ==========================================
# GET UPLOADED DOCUMENTS
# ==========================================

def get_uploaded_documents(user_id):

    user_id = str(user_id)

    records = _load_store()

    documents = set()

    for item in records:
        if str(item.get("user_id")) == user_id:
            source = item.get("source")
            if source:
                documents.add(source)

    return sorted(documents)


# ==========================================
# DELETE DOCUMENT
# ==========================================

def delete_document(
    source,
    user_id
):

    user_id = str(user_id)

    records = _load_store()

    initial_count = len(records)

    updated_records = [
        item for item in records
        if not (
            item.get("source") == str(source)
            and str(item.get("user_id")) == user_id
        )
    ]

    _save_store(updated_records)

    deleted_count = initial_count - len(updated_records)

    print("================================")
    print("DOCUMENT DELETED")
    print(f"Source: {source}")
    print(f"User ID: {user_id}")
    print(f"Deleted chunks: {deleted_count}")
    print("================================")

    return True
