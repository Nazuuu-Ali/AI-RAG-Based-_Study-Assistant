from sentence_transformers import SentenceTransformer
from pypdf import PdfReader
from docx import Document
from pptx import Presentation
from openpyxl import load_workbook
import chromadb
import uuid
import csv
import os


# ==========================================
# EMBEDDING MODEL
# ==========================================

model = SentenceTransformer("all-MiniLM-L6-v2")


# ==========================================
# CHROMADB
# ==========================================

chroma_client = chromadb.PersistentClient(path="chroma_db")

collection = chroma_client.get_or_create_collection(
    name="study_documents"
)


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
# CREATE EMBEDDINGS
# ==========================================

def create_embeddings(chunks):

    if not chunks:
        return []

    texts = [
        chunk["text"]
        for chunk in chunks
    ]

    embeddings = model.encode(
        texts,
        normalize_embeddings=True
    )

    return embeddings.tolist()


# ==========================================
# STORE DOCUMENT
# ==========================================

def store_document(new_chunks, source, user_id):

    user_id = str(user_id)

    if not new_chunks:

        print("No chunks to store.")

        return 0


    # --------------------------------------
    # REMOVE OLD VERSION
    # --------------------------------------

    try:

        old_data = collection.get(
            where={
                "$and": [
                    {
                        "source": source
                    },
                    {
                        "user_id": user_id
                    }
                ]
            }
        )

        old_ids = old_data.get(
            "ids",
            []
        )

        if old_ids:

            collection.delete(
                ids=old_ids
            )

            print(
                f"Removed {len(old_ids)} old chunks."
            )

    except Exception as error:

        print(
            "Old document cleanup error:",
            error
        )


    # --------------------------------------
    # CREATE EMBEDDINGS
    # --------------------------------------

    embeddings = create_embeddings(
        new_chunks
    )

    if not embeddings:

        print(
            "Embedding creation failed."
        )

        return 0


    # --------------------------------------
    # CREATE IDS
    # --------------------------------------

    ids = [
        str(uuid.uuid4())
        for _ in new_chunks
    ]


    metadatas = []

    documents = []


    for chunk in new_chunks:

        metadatas.append({

            "source": str(source),

            "user_id": user_id,

            "page": int(
                chunk["page"]
            )

        })

        documents.append(
            chunk["text"]
        )


    # --------------------------------------
    # SAVE TO CHROMADB
    # --------------------------------------

    collection.add(

        ids=ids,

        embeddings=embeddings,

        documents=documents,

        metadatas=metadatas

    )


    print("================================")
    print("DOCUMENT STORED")
    print(f"User ID: {user_id}")
    print(f"Source: {source}")
    print(
        f"Chunks stored: {len(new_chunks)}"
    )
    print(
        f"Total Chroma chunks: {collection.count()}"
    )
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


    total = collection.count()

    print(
        f"Total Chroma chunks: {total}"
    )


    if total == 0:

        print(
            "Chroma database is empty."
        )

        print("================================")

        return []


    question_embedding = model.encode(

        [question],

        normalize_embeddings=True

    ).tolist()


    try:

        results = collection.query(

            query_embeddings=question_embedding,

            n_results=min(
                top_k,
                total
            ),

            where={
                "user_id": user_id
            },

            include=[
                "documents",
                "metadatas",
                "distances"
            ]

        )

    except Exception as error:

        print(
            "Chroma search error:",
            error
        )

        print("================================")

        return []


    documents = results.get(
        "documents",
        [[]]
    )[0]

    metadatas = results.get(
        "metadatas",
        [[]]
    )[0]

    distances = results.get(
        "distances",
        [[]]
    )[0]


    print(
        f"Retrieved chunks: {len(documents)}"
    )

    print(
        f"Distances: {distances}"
    )


    output = []


    for index, document in enumerate(
        documents
    ):

        metadata = {}

        if index < len(metadatas):

            metadata = (
                metadatas[index] or {}
            )


        distance = None

        if index < len(distances):

            distance = distances[index]


        output.append({

            "text": document,

            "source": metadata.get(
                "source",
                "Unknown document"
            ),

            "page": metadata.get(
                "page",
                "Unknown"
            ),

            "distance": distance

        })


    print(
        f"Final RAG results: {len(output)}"
    )

    print("================================")


    return output


# ==========================================
# GET UPLOADED DOCUMENTS
# ==========================================

def get_uploaded_documents(user_id):

    user_id = str(user_id)

    try:

        results = collection.get(

            where={
                "user_id": user_id
            },

            include=[
                "metadatas"
            ]

        )

    except Exception as error:

        print(
            "Get documents error:",
            error
        )

        return []


    documents = set()


    for metadata in results.get(
        "metadatas",
        []
    ):

        if metadata:

            source = metadata.get(
                "source"
            )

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

    try:

        results = collection.get(

            where={
                "$and": [
                    {
                        "source": str(source)
                    },
                    {
                        "user_id": user_id
                    }
                ]
            }

        )


        ids = results.get(
            "ids",
            []
        )


        if ids:

            collection.delete(
                ids=ids
            )


        print("================================")
        print("DOCUMENT DELETED")
        print(f"Source: {source}")
        print(f"User ID: {user_id}")
        print(
            f"Deleted chunks: {len(ids)}"
        )
        print("================================")


        return True


    except Exception as error:

        print(
            "Delete document error:",
            error
        )

        return False