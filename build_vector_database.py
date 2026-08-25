# build_vector_database.py

import os
import json
from pathlib import Path

# Prevent Transformers from trying to use TensorFlow.
os.environ["USE_TF"] = "0"

import chromadb
from sentence_transformers import SentenceTransformer


# ============================================================
# Configuration
# ============================================================

BASE_DIR = Path(__file__).resolve().parent

STRUCTURED_SPL_DIR = (
    BASE_DIR / "structured_spl_drug_data"
)

CHROMA_DIR = (
    BASE_DIR / "chroma_db"
)

COLLECTION_NAME = (
    "clinrag_evidence"
)

EMBEDDING_MODEL = (
    "BAAI/bge-small-en-v1.5"
)


# ============================================================
# Utility
# ============================================================

def load_json(path):
    """
    Load a JSON file.
    """

    with open(
        path,
        "r",
        encoding="utf-8",
    ) as file:

        return json.load(file)


# ============================================================
# Extract text from section JSON
# ============================================================

def extract_texts(data):
    """
    Extract textual content from a section JSON file.

    Handles common structures such as:

        {
            "text": [...]
        }

    or:

        {
            "text": "..."
        }

    or:

        {
            "content": [...]
        }

    or:

        {
            "content": "..."
        }

    or a simple list/string.
    """

    if data is None:

        return []

    # --------------------------------------------------------
    # Direct string
    # --------------------------------------------------------

    if isinstance(
        data,
        str,
    ):

        text = data.strip()

        return [text] if text else []

    # --------------------------------------------------------
    # Direct list
    # --------------------------------------------------------

    if isinstance(
        data,
        list,
    ):

        texts = []

        for item in data:

            if isinstance(
                item,
                str,
            ):

                item = item.strip()

                if item:

                    texts.append(
                        item
                    )

        return texts

    # --------------------------------------------------------
    # Dictionary
    # --------------------------------------------------------

    if isinstance(
        data,
        dict,
    ):

        # Most likely format
        for key in (
            "text",
            "texts",
            "content",
            "contents",
            "paragraphs",
        ):

            value = data.get(
                key
            )

            if isinstance(
                value,
                str,
            ):

                value = value.strip()

                if value:

                    return [value]

            elif isinstance(
                value,
                list,
            ):

                texts = []

                for item in value:

                    if isinstance(
                        item,
                        str,
                    ):

                        item = item.strip()

                        if item:

                            texts.append(
                                item
                            )

                    elif isinstance(
                        item,
                        dict,
                    ):

                        text = item.get(
                            "text"
                        )

                        if text:

                            texts.append(
                                str(
                                    text
                                ).strip()
                            )

                if texts:

                    return texts

        # ----------------------------------------------------
        # Some SPL files may have their content stored
        # under a different key. Search recursively.
        # ----------------------------------------------------

        texts = []

        for key, value in data.items():

            if key in {
                "rxcui",
                "drug_name",
                "source",
                "section",
                "heading",
                "title",
                "metadata",
            }:

                continue

            if isinstance(
                value,
                str,
            ):

                value = value.strip()

                if value:

                    texts.append(
                        value
                    )

            elif isinstance(
                value,
                list,
            ):

                for item in value:

                    if isinstance(
                        item,
                        str,
                    ):

                        item = item.strip()

                        if item:

                            texts.append(
                                item
                            )

        return texts

    return []


# ============================================================
# Create metadata
# ============================================================

def build_metadata(
    drug_directory,
    section_name,
    paragraph_id,
    metadata=None,
):
    """
    Build metadata stored alongside each vector.
    """

    drug_directory = Path(
        drug_directory
    )

    # --------------------------------------------------------
    # Get information from folder name
    #
    # Example:
    #
    # 5640_ibuprofen
    #
    # becomes:
    #
    # rxcui = 5640
    # drug_name = ibuprofen
    # --------------------------------------------------------

    folder_name = (
        drug_directory.name
    )

    parts = folder_name.split(
        "_",
        1,
    )

    if len(parts) == 2:

        folder_rxcui = parts[0]

        folder_drug_name = (
            parts[1]
        )

    else:

        folder_rxcui = ""

        folder_drug_name = (
            folder_name
        )

    # --------------------------------------------------------
    # Prefer metadata information if available
    # --------------------------------------------------------

    rxcui = folder_rxcui

    drug_name = folder_drug_name

    if isinstance(
        metadata,
        dict,
    ):

        if metadata.get(
            "rxcui"
        ):

            rxcui = str(
                metadata["rxcui"]
            )

        if metadata.get(
            "drug_name"
        ):

            drug_name = str(
                metadata["drug_name"]
            )

    return {

        "rxcui": str(
            rxcui
        ),

        "drug_name": str(
            drug_name
        ),

        "section": str(
            section_name
        ),

        "section_title": str(
            section_name
        ),

        "paragraph_id": str(
            paragraph_id
        ),

        "source": "FDA_SPL",
    }


# ============================================================
# Read one drug directory
# ============================================================

def read_drug_directory(
    drug_directory,
):
    """
    Read all section JSON files belonging to one drug.

    Returns a list of evidence documents.
    """

    drug_directory = Path(
        drug_directory
    )

    evidence = []

    # --------------------------------------------------------
    # Load optional metadata
    # --------------------------------------------------------

    metadata = {}

    metadata_candidates = [
        "_metadata.json",
        "metadata.json",
    ]

    for filename in metadata_candidates:

        metadata_path = (
            drug_directory / filename
        )

        if metadata_path.exists():

            try:

                metadata = load_json(
                    metadata_path
                )

            except Exception as error:

                print(
                    f"Warning: could not read "
                    f"{metadata_path}: {error}"
                )

            break

    # --------------------------------------------------------
    # Read every JSON file
    # --------------------------------------------------------

    for json_path in sorted(
        drug_directory.glob(
            "*.json"
        )
    ):

        # Metadata is not evidence.
        if json_path.name.lower() in {
            "_metadata.json",
            "metadata.json",
        }:

            continue

        try:

            data = load_json(
                json_path
            )

        except Exception as error:

            print(
                f"Warning: could not read "
                f"{json_path}: {error}"
            )

            continue

        section_name = (
            json_path.stem
        )

        texts = extract_texts(
            data
        )

        if not texts:

            continue

        # ----------------------------------------------------
        # Create one evidence document per paragraph
        # ----------------------------------------------------

        for index, text in enumerate(
            texts,
            start=1,
        ):

            text = str(
                text
            ).strip()

            if not text:

                continue

            paragraph_id = (
                f"{section_name}_{index:03d}"
            )

            metadata_record = (
                build_metadata(
                    drug_directory=(
                        drug_directory
                    ),
                    section_name=(
                        section_name
                    ),
                    paragraph_id=(
                        paragraph_id
                    ),
                    metadata=metadata,
                )
            )

            evidence.append({

                "id": (
                    f"{metadata_record['rxcui']}_"
                    f"{section_name}_"
                    f"{index:03d}"
                ),

                "text": text,

                "metadata": metadata_record,
            })

    return evidence


# ============================================================
# Scan all drugs
# ============================================================

def collect_all_evidence():
    """
    Scan structured_spl_drug_data and collect
    all evidence paragraphs.
    """

    if not STRUCTURED_SPL_DIR.exists():

        raise FileNotFoundError(
            "structured_spl_drug_data directory "
            f"not found:\n{STRUCTURED_SPL_DIR}"
        )

    all_evidence = []

    drug_directories = [
        directory
        for directory in sorted(
            STRUCTURED_SPL_DIR.iterdir()
        )
        if directory.is_dir()
    ]

    print(
        f"\nFound {len(drug_directories)} "
        "drug directories."
    )

    for drug_directory in (
        drug_directories
    ):

        print(
            f"\nProcessing: "
            f"{drug_directory.name}"
        )

        evidence = (
            read_drug_directory(
                drug_directory
            )
        )

        print(
            f"Evidence paragraphs: "
            f"{len(evidence)}"
        )

        all_evidence.extend(
            evidence
        )

    return all_evidence


# ============================================================
# Build ChromaDB
# ============================================================

def build_vector_database(
    reset=False,
):
    """
    Build the persistent ChromaDB vector database.

    Parameters
    ----------
    reset:
        If True, delete the existing collection first.

    Returns
    -------
    dict
        Build statistics.
    """

    # --------------------------------------------------------
    # Collect FDA evidence
    # --------------------------------------------------------

    evidence = (
        collect_all_evidence()
    )

    if not evidence:

        print(
            "\nNo evidence found."
        )

        return {
            "status": "no_evidence",
            "documents": 0,
        }

    # --------------------------------------------------------
    # Load embedding model
    # --------------------------------------------------------

    print(
        "\nLoading embedding model:"
    )

    print(
        EMBEDDING_MODEL
    )

    embedding_model = (
        SentenceTransformer(
            EMBEDDING_MODEL
        )
    )

    # --------------------------------------------------------
    # Create ChromaDB
    # --------------------------------------------------------

    print(
        "\nOpening ChromaDB..."
    )

    client = (
        chromadb.PersistentClient(
            path=str(
                CHROMA_DIR
            )
        )
    )

    # --------------------------------------------------------
    # Reset if requested
    # --------------------------------------------------------

    if reset:

        try:

            client.delete_collection(
                name=COLLECTION_NAME
            )

            print(
                f"Deleted existing "
                f"collection: "
                f"{COLLECTION_NAME}"
            )

        except Exception:

            pass

    # --------------------------------------------------------
    # Create collection
    # --------------------------------------------------------

    collection = (
        client.get_or_create_collection(
            name=COLLECTION_NAME
        )
    )

    # --------------------------------------------------------
    # Prepare data
    # --------------------------------------------------------

    ids = []

    documents = []

    metadatas = []

    for item in evidence:

        ids.append(
            item["id"]
        )

        documents.append(
            item["text"]
        )

        metadatas.append(
            item["metadata"]
        )

    # --------------------------------------------------------
    # Generate embeddings
    # --------------------------------------------------------

    print(
        f"\nGenerating embeddings for "
        f"{len(documents)} paragraphs..."
    )

    embeddings = (
        embedding_model.encode(

            documents,

            batch_size=32,

            normalize_embeddings=True,

            show_progress_bar=True,
        )
    )

    # --------------------------------------------------------
    # Store in ChromaDB
    # --------------------------------------------------------

    print(
        "\nWriting to ChromaDB..."
    )

    collection.upsert(

        ids=ids,

        documents=documents,

        embeddings=embeddings.tolist(),

        metadatas=metadatas,
    )

    # --------------------------------------------------------
    # Statistics
    # --------------------------------------------------------

    count = (
        collection.count()
    )

    # Count drugs
    unique_rxcuis = set()

    for metadata in metadatas:

        rxcui = metadata.get(
            "rxcui"
        )

        if rxcui:

            unique_rxcuis.add(
                rxcui
            )

    result = {

        "status": "built",

        "collection": (
            COLLECTION_NAME
        ),

        "database_directory": str(
            CHROMA_DIR
        ),

        "documents_added": len(
            documents
        ),

        "collection_count": count,

        "drugs_indexed": len(
            unique_rxcuis
        ),
    }

    return result


# ============================================================
# Run directly
# ============================================================

if __name__ == "__main__":

    print(
        "=" * 70
    )

    print(
        "ClinRAG Vector Database Builder"
    )

    print(
        "=" * 70
    )

    # --------------------------------------------------------
    # Set to True when rebuilding from scratch.
    #
    # During development, True is recommended so old
    # test paragraphs do not remain in the database.
    # --------------------------------------------------------

    result = build_vector_database(
        reset=True
    )

    print(
        "\nRESULT:"
    )

    print(
        json.dumps(
            result,
            indent=2
        )
    )