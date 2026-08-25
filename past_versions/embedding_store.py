# # embedding_store.py
# import os
# import json
# from pathlib import Path

# os.environ["USE_TF"] = "0"

# import chromadb
# from sentence_transformers import SentenceTransformer


# # ============================================================
# # Configuration
# # ============================================================

# BASE_DIR = Path(__file__).resolve().parent

# CHROMA_DIR = (
#     BASE_DIR / "chroma_db"
# )

# COLLECTION_NAME = "clinrag_evidence"

# EMBEDDING_MODEL = (
#     "BAAI/bge-small-en-v1.5"
# )


# # ============================================================
# # Embedding Store
# # ============================================================

# class EvidenceEmbeddingStore:

#     def __init__(
#         self,
#         chroma_dir=CHROMA_DIR,
#         collection_name=COLLECTION_NAME,
#         embedding_model=EMBEDDING_MODEL,
#     ):
#         """
#         Create the local ChromaDB store and
#         load the embedding model.
#         """

#         self.chroma_dir = Path(
#             chroma_dir
#         )

#         self.collection_name = (
#             collection_name
#         )

#         self.embedding_model_name = (
#             embedding_model
#         )

#         # ----------------------------------------------------
#         # Create embedding model
#         # ----------------------------------------------------

#         print(
#             f"Loading embedding model: "
#             f"{embedding_model}"
#         )

#         self.embedding_model = (
#             SentenceTransformer(
#                 embedding_model
#             )
#         )

#         # ----------------------------------------------------
#         # Create ChromaDB client
#         # ----------------------------------------------------

#         self.client = (
#             chromadb.PersistentClient(
#                 path=str(
#                     self.chroma_dir
#                 )
#             )
#         )

#         # ----------------------------------------------------
#         # Get or create collection
#         # ----------------------------------------------------

#         self.collection = (
#             self.client.get_or_create_collection(
#                 name=self.collection_name
#             )
#         )

#     # ========================================================
#     # Create document ID
#     # ========================================================

#     @staticmethod
#     def _make_document_id(
#         evidence,
#         index,
#     ):
#         """
#         Create a stable-ish document ID.

#         Example:

#             5640_warnings_warnings_001
#         """

#         rxcui = str(
#             evidence.get(
#                 "rxcui",
#                 "unknown"
#             )
#         )

#         section = (
#             evidence.get(
#                 "section",
#                 "unknown"
#             )
#         )

#         paragraph_id = (
#             evidence.get(
#                 "paragraph_id",
#                 str(index)
#             )
#         )

#         return (
#             f"{rxcui}_"
#             f"{section}_"
#             f"{paragraph_id}"
#         )

#     # ========================================================
#     # Create metadata
#     # ========================================================

#     @staticmethod
#     def _make_metadata(
#         evidence,
#     ):
#         """
#         Convert evidence metadata into
#         Chroma-compatible metadata.
#         """

#         return {

#             "drug_name": str(
#                 evidence.get(
#                     "drug_name",
#                     ""
#                 )
#             ),

#             "rxcui": str(
#                 evidence.get(
#                     "rxcui",
#                     ""
#                 )
#             ),

#             "section": str(
#                 evidence.get(
#                     "section",
#                     ""
#                 )
#             ),

#             "section_title": str(
#                 evidence.get(
#                     "section_title",
#                     ""
#                 )
#             ),

#             "paragraph_id": str(
#                 evidence.get(
#                     "paragraph_id",
#                     ""
#                 )
#             ),

#             "source": str(
#                 evidence.get(
#                     "source",
#                     "FDA_SPL"
#                 )
#             ),
#         }

#     # ========================================================
#     # Add evidence
#     # ========================================================

#     def add_evidence(
#         self,
#         evidence_items,
#     ):
#         """
#         Embed and store evidence items.

#         Input:

#         [
#             {
#                 "drug_name": "ibuprofen",
#                 "rxcui": "5640",
#                 "section": "warnings",
#                 "section_title": "Warnings",
#                 "paragraph_id": "warnings_001",
#                 "text": "...",
#                 "source": "FDA_SPL"
#             }
#         ]
#         """

#         if not evidence_items:

#             return {
#                 "added": 0,
#                 "status": "no_evidence",
#             }

#         documents = []
#         metadatas = []
#         ids = []

#         # ----------------------------------------------------
#         # Prepare documents
#         # ----------------------------------------------------

#         for index, evidence in enumerate(
#             evidence_items
#         ):

#             if not isinstance(
#                 evidence,
#                 dict,
#             ):
#                 continue

#             text = evidence.get(
#                 "text"
#             )

#             if not text:

#                 continue

#             text = str(
#                 text
#             ).strip()

#             if not text:

#                 continue

#             documents.append(
#                 text
#             )

#             metadatas.append(
#                 self._make_metadata(
#                     evidence
#                 )
#             )

#             ids.append(
#                 self._make_document_id(
#                     evidence,
#                     index,
#                 )
#             )

#         if not documents:

#             return {
#                 "added": 0,
#                 "status": "no_valid_evidence",
#             }

#         # ----------------------------------------------------
#         # Generate embeddings
#         # ----------------------------------------------------

#         print(
#             f"Embedding {len(documents)} "
#             f"evidence items..."
#         )

#         embeddings = (
#             self.embedding_model.encode(
#                 documents,
#                 normalize_embeddings=True,
#                 show_progress_bar=True,
#             )
#         )

#         # ----------------------------------------------------
#         # Store in ChromaDB
#         # ----------------------------------------------------

#         self.collection.upsert(

#             ids=ids,

#             documents=documents,

#             embeddings=embeddings.tolist(),

#             metadatas=metadatas,
#         )

#         return {

#             "added": len(documents),

#             "status": "stored",

#             "collection": (
#                 self.collection_name
#             ),
#         }

#     # ========================================================
#     # Add complete extractor results
#     # ========================================================

#     def add_extraction_results(
#         self,
#         extraction_results,
#     ):
#         """
#         Accept the direct output of
#         evidence_extractor_spl.py.

#         Example:

#         [
#             {
#                 "drug_name": "ibuprofen",
#                 "rxcui": "5640",
#                 "evidence": [...]
#             },

#             {
#                 "drug_name": "acetaminophen",
#                 "rxcui": "161",
#                 "evidence": [...]
#             }
#         ]
#         """

#         all_evidence = []

#         for result in extraction_results:

#             if not isinstance(
#                 result,
#                 dict,
#             ):
#                 continue

#             evidence = result.get(
#                 "evidence",
#                 []
#             )

#             if not evidence:

#                 continue

#             all_evidence.extend(
#                 evidence
#             )

#         return self.add_evidence(
#             all_evidence
#         )

#     # ========================================================
#     # Search
#     # ========================================================

#     def search(
#         self,
#         query,
#         n_results=5,
#     ):
#         """
#         Search the vector database.

#         This is included now so we can immediately
#         test whether our embeddings are retrieving
#         useful FDA evidence.
#         """

#         if not query:

#             return []

#         query_embedding = (
#             self.embedding_model.encode(
#                 [query],
#                 normalize_embeddings=True,
#             )
#         )

#         results = (
#             self.collection.query(

#                 query_embeddings=(
#                     query_embedding.tolist()
#                 ),

#                 n_results=n_results,
#             )
#         )

#         output = []

#         documents = results.get(
#             "documents",
#             [[]]
#         )[0]

#         metadatas = results.get(
#             "metadatas",
#             [[]]
#         )[0]

#         distances = results.get(
#             "distances",
#             [[]]
#         )[0]

#         ids = results.get(
#             "ids",
#             [[]]
#         )[0]

#         for index in range(
#             len(documents)
#         ):

#             output.append({

#                 "id": ids[index],

#                 "text": documents[index],

#                 "metadata": metadatas[index],

#                 "distance": distances[index],
#             })

#         return output

#     # ========================================================
#     # Collection information
#     # ========================================================

#     def count(self):
#         """
#         Return number of stored evidence chunks.
#         """

#         return self.collection.count()

#     # ========================================================
#     # Delete collection
#     # ========================================================

#     def reset(self):
#         """
#         Delete the current collection.

#         Useful during development when the
#         embedding strategy changes.
#         """

#         self.client.delete_collection(
#             name=self.collection_name
#         )

#         self.collection = (
#             self.client.get_or_create_collection(
#                 name=self.collection_name
#             )
#         )


# # ============================================================
# # Convenience function
# # ============================================================

# def build_vector_store(
#     extraction_results,
# ):
#     """
#     Build/update the ChromaDB store from
#     evidence extractor results.
#     """

#     store = EvidenceEmbeddingStore()

#     result = (
#         store.add_extraction_results(
#             extraction_results
#         )
#     )

#     return result


# # ============================================================
# # Test
# # ============================================================

# if __name__ == "__main__":

#     # --------------------------------------------------------
#     # Example evidence
#     # --------------------------------------------------------

#     extraction_results = [

#         {
#             "drug_name": "ibuprofen",

#             "rxcui": "5640",

#             "evidence": [

#                 {
#                     "drug_name": "ibuprofen",

#                     "rxcui": "5640",

#                     "section": "warnings",

#                     "section_title": "Warnings",

#                     "paragraph_id": (
#                         "warnings_001"
#                     ),

#                     "text": (
#                         "Stomach bleeding warning: "
#                         "This product contains an NSAID, "
#                         "which may cause severe stomach "
#                         "bleeding. The chance is higher "
#                         "if you take a blood thinning "
#                         "(anticoagulant) or steroid drug."
#                     ),

#                     "source": "FDA_SPL",
#                 }
#             ],
#         }
#     ]

#     # --------------------------------------------------------
#     # Create store
#     # --------------------------------------------------------

#     store = EvidenceEmbeddingStore()

#     result = (
#         store.add_extraction_results(
#             extraction_results
#         )
#     )

#     print(
#         "\nStore result:"
#     )

#     print(
#         json.dumps(
#             result,
#             indent=2
#         )
#     )

#     # --------------------------------------------------------
#     # Test retrieval
#     # --------------------------------------------------------

#     query = (
#         "Can I take ibuprofen with "
#         "a blood thinner?"
#     )

#     results = store.search(
#         query,
#         n_results=3,
#     )

#     print(
#         "\nSearch results:"
#     )

#     for result in results:

#         print(
#             "\nID:",
#             result["id"]
#         )

#         print(
#             "Distance:",
#             result["distance"]
#         )

#         print(
#             "Metadata:",
#             result["metadata"]
#         )

#         print(
#             "Text:",
#             result["text"]
#         )


# embedding_store.py

import os
import json
from pathlib import Path

os.environ["USE_TF"] = "0"

import chromadb
from sentence_transformers import SentenceTransformer


# ============================================================
# Configuration
# ============================================================

BASE_DIR = Path(__file__).resolve().parent

CHROMA_DIR = (
    BASE_DIR / "chroma_db"
)

COLLECTION_NAME = (
    "clinrag_evidence"
)

EMBEDDING_MODEL = (
    "BAAI/bge-small-en-v1.5"
)


class EvidenceEmbeddingStore:

    def __init__(
        self,
        chroma_dir=CHROMA_DIR,
        collection_name=COLLECTION_NAME,
        embedding_model=EMBEDDING_MODEL,
    ):
        """
        Create the embedding model and ChromaDB collection.
        """

        self.chroma_dir = Path(
            chroma_dir
        )

        self.collection_name = (
            collection_name
        )

        print(
            f"Loading embedding model: "
            f"{embedding_model}"
        )

        self.embedding_model = (
            SentenceTransformer(
                embedding_model
            )
        )

        self.client = (
            chromadb.PersistentClient(
                path=str(
                    self.chroma_dir
                )
            )
        )

        self.collection = (
            self.client.get_or_create_collection(
                name=self.collection_name
            )
        )

    # ========================================================
    # Create document ID
    # ========================================================

    @staticmethod
    def _make_document_id(
        evidence,
    ):
        """
        Create a unique ID for one evidence paragraph.
        """

        rxcui = str(
            evidence.get(
                "rxcui",
                "unknown"
            )
        )

        section = str(
            evidence.get(
                "section",
                "unknown"
            )
        )

        paragraph_id = str(
            evidence.get(
                "paragraph_id",
                "unknown"
            )
        )

        return (
            f"{rxcui}_"
            f"{section}_"
            f"{paragraph_id}"
        )

    # ========================================================
    # Create metadata
    # ========================================================

    @staticmethod
    def _make_metadata(
        evidence,
    ):
        """
        Convert evidence metadata into
        ChromaDB-compatible metadata.
        """

        return {

            "drug_name": str(
                evidence.get(
                    "drug_name",
                    ""
                )
            ),

            "rxcui": str(
                evidence.get(
                    "rxcui",
                    ""
                )
            ),

            "section": str(
                evidence.get(
                    "section",
                    ""
                )
            ),

            "section_title": str(
                evidence.get(
                    "section_title",
                    ""
                )
            ),

            "paragraph_id": str(
                evidence.get(
                    "paragraph_id",
                    ""
                )
            ),

            "source": str(
                evidence.get(
                    "source",
                    "FDA_SPL"
                )
            ),
        }

    # ========================================================
    # Add dynamically extracted evidence
    # ========================================================

    def add_evidence(
        self,
        evidence_items,
    ):
        """
        Embed and store dynamically extracted evidence.

        Input comes directly from:

            evidence_extractor_spl.py

        Example:

        [
            {
                "drug_name": "ibuprofen",
                "rxcui": "5640",
                "section": "warnings",
                "section_title": "Warnings",
                "paragraph_id": "warnings_001",
                "text": "...",
                "source": "FDA_SPL"
            }
        ]
        """

        if not evidence_items:

            return {
                "added": 0,
                "status": "no_evidence",
            }

        documents = []
        metadatas = []
        ids = []

        seen_ids = set()

        for evidence in evidence_items:

            if not isinstance(
                evidence,
                dict,
            ):
                continue

            text = evidence.get(
                "text"
            )

            if not text:
                continue

            text = str(
                text
            ).strip()

            if not text:
                continue

            document_id = (
                self._make_document_id(
                    evidence
                )
            )

            # Avoid duplicate paragraphs.
            if document_id in seen_ids:
                continue

            seen_ids.add(
                document_id
            )

            documents.append(
                text
            )

            metadatas.append(
                self._make_metadata(
                    evidence
                )
            )

            ids.append(
                document_id
            )

        if not documents:

            return {
                "added": 0,
                "status": "no_valid_evidence",
            }

        # ----------------------------------------------------
        # Generate embeddings
        # ----------------------------------------------------

        print(
            f"Embedding {len(documents)} "
            f"evidence paragraphs..."
        )

        embeddings = (
            self.embedding_model.encode(
                documents,
                normalize_embeddings=True,
                show_progress_bar=True,
            )
        )

        # ----------------------------------------------------
        # Store / update ChromaDB
        # ----------------------------------------------------

        self.collection.upsert(

            ids=ids,

            documents=documents,

            embeddings=embeddings.tolist(),

            metadatas=metadatas,
        )

        return {

            "added": len(documents),

            "status": "stored",

            "collection": (
                self.collection_name
            ),

            "ids": ids,
        }

    # ========================================================
    # Directly accept evidence extractor output
    # ========================================================

    def add_extraction_results(
        self,
        extraction_results,
    ):
        """
        Accept the complete output from
        evidence_extractor_spl.py.

        Example:

        [
            {
                "drug_name": "ibuprofen",
                "rxcui": "5640",
                "evidence": [...]
            },

            {
                "drug_name": "acetaminophen",
                "rxcui": "161",
                "evidence": [...]
            }
        ]

        Only the actual extracted evidence paragraphs
        are embedded.
        """

        if not extraction_results:

            return {
                "added": 0,
                "status": "no_extraction_results",
            }

        all_evidence = []

        for result in extraction_results:

            if not isinstance(
                result,
                dict,
            ):
                continue

            evidence = result.get(
                "evidence",
                []
            )

            if not evidence:
                continue

            all_evidence.extend(
                evidence
            )

        return self.add_evidence(
            all_evidence
        )

    # ========================================================
    # Search
    # ========================================================

    def search(
        self,
        query,
        rxcuis=None,
        top_k=5,
    ):
        """
        Search ChromaDB.

        Optional rxcuis allows retrieval to be
        restricted to the drugs involved in the
        current question.
        """

        if not query or not query.strip():

            return []

        query_embedding = (
            self.embedding_model.encode(
                [query.strip()],
                normalize_embeddings=True,
            )
        )

        # ----------------------------------------------------
        # Build metadata filter
        # ----------------------------------------------------

        where = None

        if rxcuis:

            rxcuis = [
                str(rxcui)
                for rxcui in rxcuis
                if rxcui
            ]

            if len(rxcuis) == 1:

                where = {
                    "rxcui": rxcuis[0]
                }

            elif len(rxcuis) > 1:

                where = {
                    "rxcui": {
                        "$in": rxcuis
                    }
                }

        # ----------------------------------------------------
        # Search
        # ----------------------------------------------------

        results = (
            self.collection.query(

                query_embeddings=(
                    query_embedding.tolist()
                ),

                n_results=top_k,

                where=where,
            )
        )

        documents = (
            results.get(
                "documents",
                [[]]
            )[0]
        )

        metadatas = (
            results.get(
                "metadatas",
                [[]]
            )[0]
        )

        distances = (
            results.get(
                "distances",
                [[]]
            )[0]
        )

        ids = (
            results.get(
                "ids",
                [[]]
            )[0]
        )

        output = []

        for index, document in enumerate(
            documents
        ):

            output.append({

                "rank": index + 1,

                "id": ids[index],

                "text": document,

                "distance": (
                    distances[index]
                    if index < len(
                        distances
                    )
                    else None
                ),

                "metadata": (
                    metadatas[index]
                    if index < len(
                        metadatas
                    )
                    else {}
                ),
            })

        return output

    # ========================================================
    # Count
    # ========================================================

    def count(self):

        return self.collection.count()

    # ========================================================
    # Reset
    # ========================================================

    def reset(self):
        """
        Delete all vectors from the collection.

        Useful when rebuilding the database.
        """

        self.client.delete_collection(
            name=self.collection_name
        )

        self.collection = (
            self.client.get_or_create_collection(
                name=self.collection_name
            )
        )


# ============================================================
# Pipeline function
# ============================================================

def embed_extracted_evidence(
    extraction_results,
):
    """
    Main pipeline entry point.

    Takes the output from evidence_extractor_spl.py
    and dynamically embeds only the required
    paragraphs.
    """

    store = EvidenceEmbeddingStore()

    return store.add_extraction_results(
        extraction_results
    )


# ============================================================
# Test
# ============================================================

if __name__ == "__main__":

    print(
        "\nThis module is designed to receive "
        "dynamic evidence from "
        "evidence_extractor_spl.py."
    )

    print(
        "\nExample pipeline:"
    )

    print(
        """
section_selector_spl.py
        ↓
evidence_extractor_spl.py
        ↓
embed_extracted_evidence()
        ↓
ChromaDB
"""
    )