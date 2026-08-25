# retriever.py

import numpy as np
from sentence_transformers import SentenceTransformer


# ============================================================
# Configuration
# ============================================================

EMBEDDING_MODEL = (
    "BAAI/bge-small-en-v1.5"
)


class ClinRAGRetriever:

    def __init__(
        self,
        embedding_model=EMBEDDING_MODEL,
    ):
        """
        Semantic retriever.

        Input:
            Output from evidence_extractor_spl.py

        Output:
            Ranked evidence paragraphs.
        """

        print(
            f"Loading embedding model: "
            f"{embedding_model}"
        )

        self.embedding_model = (
            SentenceTransformer(
                embedding_model
            )
        )

    # ========================================================
    # Flatten Evidence Extractor Output
    # ========================================================

    @staticmethod
    def _flatten_evidence(
        evidence_results
    ):
        """
        Convert the nested Evidence Extractor output:

            [
                {
                    "drug_name": "ibuprofen",
                    "rxcui": "5640",
                    "evidence": [
                        {...},
                        {...}
                    ]
                },
                {
                    "drug_name": "acetaminophen",
                    "rxcui": "161",
                    "evidence": [
                        {...},
                        {...}
                    ]
                }
            ]

        into one flat list:

            [
                evidence_item,
                evidence_item,
                evidence_item,
                ...
            ]
        """

        flattened = []

        if not isinstance(
            evidence_results,
            list,
        ):
            raise TypeError(
                "evidence_results must be "
                "a list of drug result dictionaries."
            )

        for drug_result in evidence_results:

            if not isinstance(
                drug_result,
                dict,
            ):
                continue

            drug_name = (
                drug_result.get(
                    "drug_name"
                )
            )

            rxcui = (
                drug_result.get(
                    "rxcui"
                )
            )

            drug_evidence = (
                drug_result.get(
                    "evidence",
                    []
                )
            )

            if not isinstance(
                drug_evidence,
                list,
            ):
                continue

            for evidence in drug_evidence:

                if not isinstance(
                    evidence,
                    dict,
                ):
                    continue

                text = evidence.get(
                    "text"
                )

                if not isinstance(
                    text,
                    str,
                ):
                    continue

                text = text.strip()

                if not text:
                    continue

                # ------------------------------------------------
                # Copy evidence so we don't modify the original
                # Evidence Extractor result.
                # ------------------------------------------------

                item = evidence.copy()

                # Ensure drug-level metadata is present.
                item.setdefault(
                    "drug_name",
                    drug_name
                )

                item.setdefault(
                    "rxcui",
                    rxcui
                )

                flattened.append(
                    item
                )

        return flattened

    # ========================================================
    # Calculate Similarity
    # ========================================================

    @staticmethod
    def _cosine_similarity(
        query_embedding,
        document_embeddings,
    ):
        """
        Since both query and document embeddings
        are normalized, dot product = cosine similarity.
        """

        return np.dot(
            document_embeddings,
            query_embedding,
        )

    # ========================================================
    # Retrieve
    # ========================================================

    def retrieve(
        self,
        question,
        evidence_results,
        top_k=5,
    ):
        """
        Retrieve the most relevant paragraphs from
        the evidence extracted by Evidence Extractor.

        Parameters
        ----------
        question:
            User's question.

        evidence_results:
            Exact output from evidence_extractor_spl.py.

        top_k:
            Maximum number of paragraphs to return.
        """

        # ----------------------------------------------------
        # Validate question
        # ----------------------------------------------------

        if not question or not question.strip():

            return {
                "question": question,
                "candidate_count": 0,
                "returned_count": 0,
                "results": [],
                "status": "invalid_question",
            }

        # ----------------------------------------------------
        # Flatten nested evidence
        # ----------------------------------------------------

        evidence = (
            self._flatten_evidence(
                evidence_results
            )
        )

        if not evidence:

            return {
                "question": question,
                "candidate_count": 0,
                "returned_count": 0,
                "results": [],
                "status": "no_evidence",
            }

        # ----------------------------------------------------
        # Candidate texts
        # ----------------------------------------------------

        documents = [
            item["text"]
            for item in evidence
        ]

        # ----------------------------------------------------
        # Encode question
        # ----------------------------------------------------

        query_embedding = (
            self.embedding_model.encode(
                question.strip(),
                normalize_embeddings=True,
            )
        )

        # ----------------------------------------------------
        # Encode evidence paragraphs
        # ----------------------------------------------------

        document_embeddings = (
            self.embedding_model.encode(
                documents,
                normalize_embeddings=True,
                show_progress_bar=False,
            )
        )

        # ----------------------------------------------------
        # Similarity
        # ----------------------------------------------------

        similarities = (
            self._cosine_similarity(
                query_embedding,
                document_embeddings,
            )
        )

        # ----------------------------------------------------
        # Rank
        # ----------------------------------------------------

        ranked_indices = np.argsort(
            similarities
        )[::-1]

        # ----------------------------------------------------
        # Validate top_k
        # ----------------------------------------------------

        top_k = max(
            1,
            int(top_k),
        )

        top_k = min(
            top_k,
            len(ranked_indices),
        )

        ranked_indices = (
            ranked_indices[:top_k]
        )

        # ----------------------------------------------------
        # Build results
        # ----------------------------------------------------

        results = []

        for rank, index in enumerate(
            ranked_indices,
            start=1,
        ):

            index = int(
                index
            )

            evidence_item = (
                evidence[index]
            )

            results.append({

                "rank": rank,

                "similarity": float(
                    similarities[index]
                ),

                "drug_name": (
                    evidence_item.get(
                        "drug_name"
                    )
                ),

                "rxcui": (
                    evidence_item.get(
                        "rxcui"
                    )
                ),

                "section": (
                    evidence_item.get(
                        "section"
                    )
                ),

                "section_title": (
                    evidence_item.get(
                        "section_title"
                    )
                ),

                "paragraph_id": (
                    evidence_item.get(
                        "paragraph_id"
                    )
                ),

                "text": (
                    evidence_item.get(
                        "text"
                    )
                ),

                "source": (
                    evidence_item.get(
                        "source"
                    )
                ),
            })

        # ----------------------------------------------------
        # Final result
        # ----------------------------------------------------

        return {

            "question": question,

            "candidate_count": len(
                evidence
            ),

            "returned_count": len(
                results
            ),

            "results": results,

            "status": (
                "retrieved"
                if results
                else "no_results"
            ),
        }


# ============================================================
# Convenience Function
# ============================================================

def retrieve_evidence(
    question,
    evidence_results,
    top_k=5,
):
    """
    Main function used by main_pipeline.py.

    Receives the complete output from
    evidence_extractor_spl.py.
    """

    retriever = (
        ClinRAGRetriever()
    )

    return retriever.retrieve(

        question=question,

        evidence_results=evidence_results,

        top_k=top_k,
    )


# ============================================================
# Test
# ============================================================

if __name__ == "__main__":

    question = (
        "Can I take ibuprofen "
        "with paracmol?"
    )

    # --------------------------------------------------------
    # This now matches the REAL structure produced by
    # evidence_extractor_spl.py.
    # --------------------------------------------------------

    evidence_results = [

        {
            "original": "ibuprofen",

            "drug_name": "ibuprofen",

            "rxcui": "5640",

            "selected_sections": [
                "warnings",
                "do_not_use",
                "ask_a_doctor_before_use_if",
            ],

            "evidence": [

                {
                    "drug_name": "ibuprofen",
                    "rxcui": "5640",
                    "section": "warnings",
                    "section_title": "Warnings",
                    "paragraph_id": "warnings_001",
                    "text": (
                        "Allergy alert: Ibuprofen "
                        "may cause a severe allergic "
                        "reaction, especially in "
                        "people allergic to aspirin."
                    ),
                    "source": "FDA_SPL",
                },

                {
                    "drug_name": "ibuprofen",
                    "rxcui": "5640",
                    "section": "warnings",
                    "section_title": "Warnings",
                    "paragraph_id": "warnings_003",
                    "text": (
                        "Stomach bleeding warning: "
                        "This product contains an "
                        "NSAID, which may cause "
                        "severe stomach bleeding."
                    ),
                    "source": "FDA_SPL",
                },

                {
                    "drug_name": "ibuprofen",
                    "rxcui": "5640",
                    "section": "do_not_use",
                    "section_title": "Do not use",
                    "paragraph_id": "do_not_use_001",
                    "text": (
                        "if you have ever had an "
                        "allergic reaction to any "
                        "other pain reliever or "
                        "fever reducer."
                    ),
                    "source": "FDA_SPL",
                },
            ],
        },

        {
            "original": "paracmol",

            "drug_name": "acetaminophen",

            "rxcui": "161",

            "selected_sections": [
                "warnings",
                "do_not_use",
                "ask_a_doctor_before_use_if_you_have",
            ],

            "evidence": [

                {
                    "drug_name": "acetaminophen",
                    "rxcui": "161",
                    "section": "warnings",
                    "section_title": "Warnings",
                    "paragraph_id": "warnings_001",
                    "text": (
                        "Liver warning: This product "
                        "contains acetaminophen. "
                        "Severe liver damage may "
                        "occur if you take too much."
                    ),
                    "source": "FDA_SPL",
                },

                {
                    "drug_name": "acetaminophen",
                    "rxcui": "161",
                    "section": "warnings",
                    "section_title": "Warnings",
                    "paragraph_id": "warnings_002",
                    "text": (
                        "Allergy alert: Acetaminophen "
                        "may cause severe skin reactions."
                    ),
                    "source": "FDA_SPL",
                },

                {
                    "drug_name": "acetaminophen",
                    "rxcui": "161",
                    "section": "do_not_use",
                    "section_title": "Do not use",
                    "paragraph_id": "do_not_use_001",
                    "text": (
                        "Do not use with any other "
                        "drug containing acetaminophen."
                    ),
                    "source": "FDA_SPL",
                },
            ],
        },
    ]

    # ========================================================
    # Retrieve
    # ========================================================

    result = retrieve_evidence(

        question=question,

        evidence_results=evidence_results,

        top_k=5,
    )

    # ========================================================
    # Display
    # ========================================================

    print(
        "\n--- RETRIEVAL RESULT ---"
    )

    print(
        "\nQuestion:"
    )

    print(
        result["question"]
    )

    print(
        "\nCandidate paragraphs:"
    )

    print(
        result["candidate_count"]
    )

    print(
        "\nRetrieved paragraphs:"
    )

    print(
        result["returned_count"]
    )

    print(
        "\nStatus:"
    )

    print(
        result["status"]
    )

    for item in result["results"]:

        print(
            "\n"
            + "=" * 70
        )

        print(
            "Rank:",
            item["rank"]
        )

        print(
            "Similarity:",
            item["similarity"]
        )

        print(
            "Drug:",
            item["drug_name"]
        )

        print(
            "RxCUI:",
            item["rxcui"]
        )

        print(
            "Section:",
            item["section"]
        )

        print(
            "Paragraph:",
            item["paragraph_id"]
        )

        print(
            "\nEvidence:"
        )

        print(
            item["text"]
        )