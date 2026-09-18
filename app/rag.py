from sentence_transformers import SentenceTransformer
from pypdf import PdfReader

import chromadb
import uuid


# ==================================================
# EMBEDDING MODEL
# ==================================================

model = SentenceTransformer(
    "all-MiniLM-L6-v2"
)


# ==================================================
# CHROMADB
# ==================================================

chroma_client = chromadb.PersistentClient(
    path="chroma_db"
)


collection = chroma_client.get_or_create_collection(
    name="study_documents"
)


# ==================================================
# EXTRACT PDF TEXT
# ==================================================

def extract_text_from_pdf(pdf_path):

    reader = PdfReader(
        pdf_path
    )

    text = ""


    for page in reader.pages:

        page_text = page.extract_text()


        if page_text:

            text += (
                page_text +
                "\n"
            )


    return text


# ==================================================
# SPLIT TEXT
# ==================================================

def split_text(
    text,
    chunk_size=800,
    overlap=100
):

    chunks = []

    start = 0

    step = (
        chunk_size -
        overlap
    )


    while start < len(text):

        end = (
            start +
            chunk_size
        )


        chunk = text[
            start:end
        ].strip()


        if chunk:

            chunks.append(
                chunk
            )


        start += step


    return chunks


# ==================================================
# CREATE EMBEDDINGS
# ==================================================

def create_embeddings(
    chunks
):

    embeddings = model.encode(
        chunks
    )


    return embeddings.tolist()


# ==================================================
# STORE DOCUMENT
# ==================================================

def store_document(
    new_chunks,
    source,
    user_id
):

    if not new_chunks:

        return 0


    # ----------------------------------------------
    # Remove previous version of same PDF
    # for same user
    # ----------------------------------------------

    try:

        collection.delete(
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

    except Exception:

        pass


    # ----------------------------------------------
    # Embeddings
    # ----------------------------------------------

    embeddings = create_embeddings(
        new_chunks
    )


    # ----------------------------------------------
    # IDs
    # ----------------------------------------------

    ids = [

        str(uuid.uuid4())

        for _ in new_chunks

    ]


    # ----------------------------------------------
    # Metadata
    # ----------------------------------------------

    metadatas = [

        {
            "source": source,
            "user_id": user_id
        }

        for _ in new_chunks

    ]


    # ----------------------------------------------
    # Store
    # ----------------------------------------------

    collection.add(

        ids=ids,

        documents=new_chunks,

        embeddings=embeddings,

        metadatas=metadatas

    )


    return len(
        new_chunks
    )


# ==================================================
# SEARCH SIMILAR CHUNKS
# ==================================================

def search_similar_chunks(
    question,
    user_id,
    top_k=3
):

    total = collection.count()


    if total == 0:

        return []


    question_embedding = model.encode(
        [question]
    ).tolist()


    results = collection.query(

        query_embeddings=
            question_embedding,

        n_results=min(
            top_k,
            total
        ),

        where={
            "user_id": user_id
        }

    )


    if not results["documents"]:

        return []


    return results[
        "documents"
    ][0]


# ==================================================
# SEARCH WITH SOURCES
# ==================================================

def search_similar_chunks_with_sources(
    question,
    user_id,
    top_k=3
):

    total = collection.count()


    if total == 0:

        return []


    question_embedding = model.encode(
        [question]
    ).tolist()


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


        source = metadata.get(
            "source",
            "Unknown document"
        )


        distance = None


        if index < len(distances):

            distance = distances[index]


        output.append({

            "text": document,

            "source": source,

            "distance": distance

        })


    return output


# ==================================================
# GET USER DOCUMENTS
# ==================================================

def get_uploaded_documents(
    user_id
):

    results = collection.get(

        where={
            "user_id": user_id
        },

        include=[
            "metadatas"
        ]

    )


    documents = set()


    if results["metadatas"]:

        for metadata in results["metadatas"]:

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


# ==================================================
# DELETE USER DOCUMENT
# ==================================================

def delete_document(
    source,
    user_id
):

    try:

        collection.delete(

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

        return True


    except Exception as error:

        print(
            "Delete document error:",
            error
        )

        return False