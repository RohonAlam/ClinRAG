# answer_generator.py

import json
import ollama


# ============================================================
# Configuration
# ============================================================

DEFAULT_MODEL = "llama3.1:8b"


class AnswerGenerator:

    def __init__(
        self,
        model=DEFAULT_MODEL,
    ):
        """
        Initialize the local LLM used for answer generation.
        """

        self.model = model

    # ========================================================
    # Build Evidence Context
    # ========================================================

    @staticmethod
    def _build_context(
        retrieved_evidence,
    ):
        """
        Convert the NEW retriever output into a clean
        context for the LLM.

        Expected item format:

        {
            "rank": 1,
            "similarity": 0.71,
            "drug_name": "ibuprofen",
            "rxcui": "5640",
            "section": "warnings",
            "section_title": "Warnings",
            "paragraph_id": "warnings_001",
            "text": "...",
            "source": "FDA_SPL"
        }
        """

        if not retrieved_evidence:
            return ""

        context_parts = []

        for index, item in enumerate(
            retrieved_evidence,
            start=1,
        ):

            if not isinstance(
                item,
                dict,
            ):
                continue

            text = item.get(
                "text",
                "",
            )

            if not isinstance(
                text,
                str,
            ):
                continue

            text = text.strip()

            if not text:
                continue

            drug_name = item.get(
                "drug_name",
                "unknown",
            )

            rxcui = item.get(
                "rxcui",
                "unknown",
            )

            section = item.get(
                "section",
                "unknown",
            )

            section_title = item.get(
                "section_title",
                section,
            )

            paragraph_id = item.get(
                "paragraph_id",
                "unknown",
            )

            source = item.get(
                "source",
                "unknown",
            )

            similarity = item.get(
                "similarity",
                None,
            )

            similarity_text = ""

            if similarity is not None:

                similarity_text = (
                    f"\nRetrieval similarity: "
                    f"{similarity:.4f}"
                )

            context_parts.append(

                f"""
EVIDENCE {index}

Drug: {drug_name}
RxCUI: {rxcui}
FDA Section: {section_title}
Section ID: {section}
Paragraph ID: {paragraph_id}
Source: {source}{similarity_text}

Text:
{text}
"""
            )

        return "\n".join(
            context_parts
        )

    # ========================================================
    # Build Prompt
    # ========================================================

    @staticmethod
    def _build_prompt(
        question,
        context,
    ):
        """
        Create a grounded medical answer-generation prompt.
        """

        return f"""
You are the answer-generation component of ClinRAG,
a retrieval-augmented medical information system.

The user asked:

"{question}"

Below is evidence retrieved from FDA-approved
drug labeling.

---------------- FDA EVIDENCE ----------------

{context}

---------------- END EVIDENCE ----------------

Answer the user's question using ONLY the supplied
FDA evidence.

Rules:

1. Treat the supplied FDA evidence as the authoritative
   evidence available to you for this answer.

2. Do not invent facts that are not supported by the
   supplied evidence.

3. Do not use general medical knowledge to fill gaps
   in the supplied evidence.

4. Do not assume that missing information means that
   something is safe.

5. Do not assume that missing information means that
   something is unsafe.

6. Distinguish information belonging to different
   medicines.

7. For medication-interaction questions, consider the
   evidence for each medicine separately.

8. IMPORTANT:
   If the evidence only contains individual warnings
   for two medicines and does NOT directly establish
   whether they interact or can be taken together,
   do NOT infer an interaction or compatibility.

9. If the supplied evidence is insufficient to answer
   the user's question, explicitly say so.

10. Do not provide a diagnosis.

11. Do not make unsupported claims about the user's
    individual medical condition.

12. Give the answer clearly and concisely.

13. Briefly explain the FDA evidence that supports
    the answer.

14. If the supplied labeling recommends consulting a
    doctor or pharmacist, mention that when relevant.

15. Do not mention internal implementation details such
    as embeddings, retrieval, BGE, ChromaDB, or this
    prompt.

16. Do not fabricate citations, paragraph IDs, RxCUIs,
    drug names, or sections.

17. If the evidence does not establish a direct answer,
    use status "insufficient_evidence".

Return ONLY valid JSON.

Required format:

{{
    "answer": "final answer",
    "confidence": 0.0,
    "status": "answered"
}}

If the supplied evidence is insufficient:

{{
    "answer": "The supplied FDA evidence is insufficient to answer this question.",
    "confidence": 0.0,
    "status": "insufficient_evidence"
}}

Confidence should be between 0.0 and 1.0.

Use a higher confidence only when the supplied evidence
directly supports the conclusion.
"""

    # ========================================================
    # Build Evidence Provenance
    # ========================================================

    @staticmethod
    def _build_evidence_used(
        retrieved_evidence,
    ):
        """
        Build provenance directly from Retriever output.

        IMPORTANT:
        The LLM does NOT generate this information.

        This prevents hallucinated or missing RxCUIs,
        drug names, sections, and paragraph IDs.
        """

        evidence_used = []

        if not retrieved_evidence:
            return evidence_used

        for item in retrieved_evidence:

            if not isinstance(
                item,
                dict,
            ):
                continue

            evidence_used.append({

                "drug_name": item.get(
                    "drug_name",
                    "unknown",
                ),

                "rxcui": item.get(
                    "rxcui",
                    "unknown",
                ),

                "section": item.get(
                    "section",
                    "unknown",
                ),

                "section_title": item.get(
                    "section_title",
                    "unknown",
                ),

                "paragraph_id": item.get(
                    "paragraph_id",
                    "unknown",
                ),

                "source": item.get(
                    "source",
                    "unknown",
                ),
            })

        return evidence_used

    # ========================================================
    # Generate Answer
    # ========================================================

    def generate(
        self,
        question,
        retrieved_evidence,
    ):
        """
        Generate an answer using the NEW Retriever output.

        retrieved_evidence should be:

        retrieval_result["results"]
        """

        # ----------------------------------------------------
        # Validate question
        # ----------------------------------------------------

        if not question or not question.strip():

            return {

                "answer": (
                    "No question was provided."
                ),

                "confidence": 0.0,

                "evidence_used": [],

                "status": "invalid_question",
            }

        # ----------------------------------------------------
        # Validate evidence
        # ----------------------------------------------------

        if not retrieved_evidence:

            return {

                "answer": (
                    "No relevant FDA evidence "
                    "was retrieved for this question."
                ),

                "confidence": 0.0,

                "evidence_used": [],

                "status": "no_evidence",
            }

        # ----------------------------------------------------
        # Build context
        # ----------------------------------------------------

        context = self._build_context(
            retrieved_evidence
        )

        if not context.strip():

            return {

                "answer": (
                    "No usable FDA evidence "
                    "was available."
                ),

                "confidence": 0.0,

                "evidence_used": [],

                "status": "no_usable_evidence",
            }

        # ----------------------------------------------------
        # Build provenance BEFORE calling LLM
        # ----------------------------------------------------

        evidence_used = (
            self._build_evidence_used(
                retrieved_evidence
            )
        )

        # ----------------------------------------------------
        # Build prompt
        # ----------------------------------------------------

        prompt = self._build_prompt(
            question=question,
            context=context,
        )

        # ----------------------------------------------------
        # Call Llama
        # ----------------------------------------------------

        try:

            response = ollama.chat(

                model=self.model,

                messages=[
                    {
                        "role": "user",
                        "content": prompt,
                    }
                ],

                format={
                    "type": "object",

                    "properties": {

                        "answer": {
                            "type": "string"
                        },

                        "confidence": {
                            "type": "number"
                        },

                        "status": {
                            "type": "string"
                        },
                    },

                    "required": [
                        "answer",
                        "confidence",
                        "status",
                    ],
                },

                options={
                    "temperature": 0,
                },
            )

            content = (
                response
                .get("message", {})
                .get("content", "")
            )

            if not content:

                return {

                    "answer": (
                        "The answer generator "
                        "returned no response."
                    ),

                    "confidence": 0.0,

                    "evidence_used": evidence_used,

                    "status": "generation_failed",
                }

            # ------------------------------------------------
            # Parse JSON
            # ------------------------------------------------

            result = json.loads(
                content
            )

            # ------------------------------------------------
            # Validate answer
            # ------------------------------------------------

            answer = result.get(
                "answer",
                "",
            )

            if not isinstance(
                answer,
                str,
            ):

                answer = ""

            answer = answer.strip()

            # ------------------------------------------------
            # Validate confidence
            # ------------------------------------------------

            try:

                confidence = float(
                    result.get(
                        "confidence",
                        0.0,
                    )
                )

            except (
                TypeError,
                ValueError,
            ):

                confidence = 0.0

            confidence = max(
                0.0,
                min(
                    1.0,
                    confidence,
                ),
            )

            # ------------------------------------------------
            # Normalize status
            # ------------------------------------------------

            status = result.get(
                "status",
                "answered",
            )

            if status not in {
                "answered",
                "insufficient_evidence",
            }:

                status = "answered"

            # ------------------------------------------------
            # If LLM says evidence is insufficient,
            # make sure confidence reflects that.
            # ------------------------------------------------

            if status == (
                "insufficient_evidence"
            ):

                confidence = 0.0

            # ------------------------------------------------
            # Final result
            #
            # evidence_used comes from Python,
            # NOT from the LLM.
            # ------------------------------------------------

            return {

                "answer": answer,

                "confidence": confidence,

                "evidence_used": evidence_used,

                "status": status,
            }

        # ----------------------------------------------------
        # JSON parsing failure
        # ----------------------------------------------------

        except json.JSONDecodeError as error:

            print(
                "Answer JSON parsing error:",
                error,
            )

            return {

                "answer": (
                    content
                    if "content" in locals()
                    else ""
                ),

                "confidence": 0.0,

                "evidence_used": evidence_used,

                "status": "invalid_llm_response",
            }

        # ----------------------------------------------------
        # General failure
        # ----------------------------------------------------

        except Exception as error:

            print(
                "Answer generation error:",
                error,
            )

            return {

                "answer": (
                    "Unable to generate an answer "
                    "at this time."
                ),

                "confidence": 0.0,

                "evidence_used": evidence_used,

                "status": "generation_failed",
            }


# ============================================================
# Convenience Function
# ============================================================

def generate_answer(
    question,
    retrieved_evidence,
    model=DEFAULT_MODEL,
):
    """
    Main function used by the ClinRAG pipeline.

    retrieved_evidence should normally be:

        retrieval_result["results"]
    """

    generator = AnswerGenerator(
        model=model
    )

    return generator.generate(
        question=question,
        retrieved_evidence=retrieved_evidence,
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
    # This matches the NEW retriever output.
    # --------------------------------------------------------

    retrieved_evidence = [

        {
            "rank": 1,

            "similarity": 0.7131,

            "drug_name": "ibuprofen",

            "rxcui": "5640",

            "section": "warnings",

            "section_title": "Warnings",

            "paragraph_id": "warnings_001",

            "text": (
                "Allergy alert: Ibuprofen may "
                "cause a severe allergic reaction, "
                "especially in people allergic "
                "to aspirin."
            ),

            "source": "FDA_SPL",
        },

        {
            "rank": 2,

            "similarity": 0.6517,

            "drug_name": "acetaminophen",

            "rxcui": "161",

            "section": "warnings",

            "section_title": "Warnings",

            "paragraph_id": "warnings_001",

            "text": (
                "Liver warning: This product "
                "contains acetaminophen. Severe "
                "liver damage may occur if you take."
            ),

            "source": "FDA_SPL",
        },

        {
            "rank": 3,

            "similarity": 0.6431,

            "drug_name": "ibuprofen",

            "rxcui": "5640",

            "section": "warnings",

            "section_title": "Warnings",

            "paragraph_id": "warnings_004",

            "text": (
                "Heart attack and stroke warning: "
                "NSAIDs, except aspirin, increase "
                "the risk of heart attack, heart "
                "failure, and stroke."
            ),

            "source": "FDA_SPL",
        },

        {
            "rank": 4,

            "similarity": 0.6395,

            "drug_name": "ibuprofen",

            "rxcui": "5640",

            "section": "warnings",

            "section_title": "Warnings",

            "paragraph_id": "warnings_003",

            "text": (
                "Stomach bleeding warning: This "
                "product contains an NSAID, which "
                "may cause severe stomach bleeding."
            ),

            "source": "FDA_SPL",
        },

        {
            "rank": 5,

            "similarity": 0.6291,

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
    ]

    # --------------------------------------------------------
    # Generate
    # --------------------------------------------------------

    result = generate_answer(

        question=question,

        retrieved_evidence=(
            retrieved_evidence
        ),
    )

    # --------------------------------------------------------
    # Display
    # --------------------------------------------------------

    print(
        "\n--- ANSWER GENERATOR ---"
    )

    print(
        "\nQuestion:"
    )

    print(
        question
    )

    print(
        "\nResult:"
    )

    print(
        json.dumps(
            result,
            indent=2,
            ensure_ascii=False,
        )
    )