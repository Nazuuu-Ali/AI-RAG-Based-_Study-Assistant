from sentence_transformers import SentenceTransformer
from pypdf import PdfReader
import chromadb
import uuid


# =========================================================
# EMBEDDING MODEL
# =========================================================

model = SentenceTransformer(
    "all-MiniLM-L6-v2"
)


# =========================================================
# CHROMA DATABASE
# =========================================================

chroma_client = chromadb.PersistentClient(
    path="chroma_db"
)

collection = chroma_client.get_or_create_collection(
    name="study_documents"
)


# =========================================================
# PDF TEXT EXTRACTION
# =========================================================

def extract_text_from_pdf(pdf_path):

    reader = PdfReader(pdf_path)

    pages = []

    for page_number, page in enumerate(
        reader.pages,
        start=1
    ):

        page_text = page.extract_text()

        if page_text and page_text.strip():

            pages.append(
                {
                    "page": page_number,
                    "text": page_text.strip()
                }
            )

    print(
        f"PDF extracted pages: {len(pages)}"
    )

    return pages


# =========================================================
# TEXT CHUNKING
# =========================================================

def split_text(
    pages,
    chunk_size=800,
    overlap=150
):

    chunks = []

    step = chunk_size - overlap

    for page_data in pages:

        page_number = page_data["page"]

        text = page_data["text"]

        start = 0

        while start < len(text):

            end = start + chunk_size

            chunk_text = text[
                start:end
            ].strip()

            if chunk_text:

                chunks.append(
                    {
                        "text": chunk_text,
                        "page": page_number
                    }
                )

            start += step

    print(
        f"Created chunks: {len(chunks)}"
    )

    return chunks


# =========================================================
# CREATE EMBEDDINGS
# =========================================================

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


# =========================================================
# STORE DOCUMENT
# =========================================================

def store_document(
    new_chunks,
    source,
    user_id
):

    # IMPORTANT:
    # Always store user_id as STRING
    user_id = str(user_id)

    if not new_chunks:

        print(
            "No chunks to store."
        )

        return 0

    # -----------------------------------------------------
    # Remove old chunks of same document for same user
    # -----------------------------------------------------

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


    # -----------------------------------------------------
    # Create embeddings
    # -----------------------------------------------------

    embeddings = create_embeddings(
        new_chunks
    )

    if not embeddings:

        print(
            "Embedding creation failed."
        )

        return 0


    # -----------------------------------------------------
    # Create IDs
    # -----------------------------------------------------

    ids = [
        str(uuid.uuid4())
        for _ in new_chunks
    ]


    # -----------------------------------------------------
    # Metadata
    # -----------------------------------------------------

    metadatas = []

    documents = []

    for chunk in new_chunks:

        metadatas.append(
            {
                "source": str(source),
                "user_id": user_id,
                "page": int(
                    chunk["page"]
                )
            }
        )

        documents.append(
            chunk["text"]
        )


    # -----------------------------------------------------
    # Store in Chroma
    # -----------------------------------------------------

    collection.add(
        ids=ids,
        embeddings=embeddings,
        documents=documents,
        metadatas=metadatas
    )


    print(
        "================================"
    )

    print(
        "DOCUMENT STORED"
    )

    print(
        f"User ID: {user_id}"
    )

    print(
        f"Source: {source}"
    )

    print(
        f"Chunks stored: {len(new_chunks)}"
    )

    print(
        f"Total Chroma chunks: {collection.count()}"
    )

    print(
        "================================"
    )


    return len(new_chunks)


# =========================================================
# SEARCH SIMILAR CHUNKS
# =========================================================

def search_similar_chunks_with_sources(
    question,
    user_id,
    top_k=5
):

    # IMPORTANT:
    # Convert user_id to string
    # because metadata is stored as string
    user_id = str(user_id)

    print(
        "================================"
    )

    print(
        "RAG SEARCH STARTED"
    )

    print(
        f"Question: {question}"
    )

    print(
        f"User ID: {user_id}"
    )


    # -----------------------------------------------------
    # Check database
    # -----------------------------------------------------

    total = collection.count()

    print(
        f"Total Chroma chunks: {total}"
    )

    if total == 0:

        print(
            "Chroma database is empty."
        )

        print(
            "================================"
        )

        return []


    # -----------------------------------------------------
    # Create question embedding
    # -----------------------------------------------------

    question_embedding = model.encode(
        [question],
        normalize_embeddings=True
    ).tolist()


    # -----------------------------------------------------
    # Search Chroma
    # -----------------------------------------------------

    try:

        results = collection.query(

            query_embeddings=
            question_embedding,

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

        print(
            "================================"
        )

        return []


    # -----------------------------------------------------
    # Extract results
    # -----------------------------------------------------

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


    # -----------------------------------------------------
    # Prepare output
    # -----------------------------------------------------

    output = []


    for index, document in enumerate(
        documents
    ):

        metadata = {}

        if index < len(metadatas):

            metadata = (
                metadatas[index]
                or {}
            )


        distance = None

        if index < len(distances):

            distance = distances[index]


        output.append(
            {
                "text": document,

                "source":
                    metadata.get(
                        "source",
                        "Unknown document"
                    ),

                "page":
                    metadata.get(
                        "page",
                        "Unknown"
                    ),

                "distance":
                    distance
            }
        )


    print(
        f"Final RAG results: {len(output)}"
    )

    print(
        "================================"
    )


    return output


# =========================================================
# GET UPLOADED DOCUMENTS
# =========================================================

def get_uploaded_documents(
    user_id
):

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

                documents.add(
                    source
                )


    return sorted(
        documents
    )


# =========================================================
# DELETE DOCUMENT
# =========================================================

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
                        "source":
                            str(source)
                    },
                    {
                        "user_id":
                            user_id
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


        print(
            "================================"
        )

        print(
            "DOCUMENT DELETED"
        )

        print(
            f"Source: {source}"
        )

        print(
            f"User ID: {user_id}"
        )

        print(
            f"Deleted chunks: {len(ids)}"
        )

        print(
            "================================"
        )


        return True


    except Exception as error:

        print(
            "Delete document error:",
            error
        )

        return False