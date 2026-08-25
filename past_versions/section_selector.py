# `section_selector.py`


# section_selector.py

import json
from pathlib import Path

import ollama


# ============================================================
# Configuration
# ============================================================

BASE_DIR = Path(__file__).resolve().parent

STRUCTURED_DATA_DIR = (
    BASE_DIR / "structured_drug_data"
)


class SectionSelector:

    def __init__(
        self,
        model="llama3.1:8b",
    ):
        self.model = model

        # Avoid repeatedly asking the LLM
        # the same question for the same drug.
        self.cache = {}

    # ========================================================
    # JSON
    # ========================================================

    @staticmethod
    def _load_json(path):
        """Load a JSON file."""

        with open(
            path,
            "r",
            encoding="utf-8",
        ) as file:

            return json.load(file)

    # ========================================================
    # Normalize filename
    # ========================================================

    @staticmethod
    def _normalize_filename(text):
        """
        Normalize a drug name for filesystem lookup.

        Example:

            "acetaminophen"
                ->
            "acetaminophen"

            "some drug"
                ->
            "some_drug"
        """

        if not text:
            return ""

        return (
            text.strip()
            .lower()
            .replace(" ", "_")
        )

    # ========================================================
    # Find drug directory
    # ========================================================

    def _find_drug_directory(
        self,
        rxcui,
        drug_name,
    ):
        """
        Find the structured drug directory.

        Expected structure:

            structured_drug_data/
            └── 5640_ibuprofen/
                ├── _metadata.json
                ├── warnings.json
                └── ...

        Primary lookup:

            {rxcui}_{drug_name}

        Fallback:

            any directory beginning with RxCUI.
        """

        if not rxcui:
            return None

        normalized_name = (
            self._normalize_filename(
                drug_name
            )
        )

        # ----------------------------------------------------
        # Exact expected directory
        # ----------------------------------------------------

        expected_directory = (
            STRUCTURED_DATA_DIR
            / f"{rxcui}_{normalized_name}"
        )

        if expected_directory.is_dir():

            return expected_directory

        # ----------------------------------------------------
        # Fallback: search by RxCUI
        # ----------------------------------------------------

        matches = [
            path
            for path in STRUCTURED_DATA_DIR.glob(
                f"{rxcui}_*"
            )
            if path.is_dir()
        ]

        if matches:

            return matches[0]

        return None

    # ========================================================
    # Load structured drug metadata
    # ========================================================

    def _load_structured_drug(
        self,
        corrected_drug,
    ):
        """
        Load _metadata.json for the corrected drug.

        Example corrected_drug:

        {
            "original": "paracmol",
            "llm_candidate": "paracetamol",
            "normalized": "acetaminophen",
            "confidence": 0.95,
            "status": "corrected",
            "rxcui": "161"
        }
        """

        rxcui = corrected_drug.get(
            "rxcui"
        )

        drug_name = corrected_drug.get(
            "normalized"
        )

        if not rxcui or not drug_name:

            return None

        # ----------------------------------------------------
        # Find drug directory
        # ----------------------------------------------------

        drug_directory = (
            self._find_drug_directory(
                rxcui,
                drug_name,
            )
        )

        if drug_directory is None:

            print(
                f"Structured drug directory not found: "
                f"{drug_name} "
                f"(RxCUI {rxcui})"
            )

            return None

        # ----------------------------------------------------
        # Metadata file
        # ----------------------------------------------------

        metadata_path = (
            drug_directory
            / "_metadata.json"
        )

        if not metadata_path.exists():

            print(
                f"_metadata.json not found: "
                f"{metadata_path}"
            )

            return None

        try:

            metadata = self._load_json(
                metadata_path
            )

        except Exception as error:

            print(
                f"Failed to read "
                f"{metadata_path}: {error}"
            )

            return None

        return {
            "directory": drug_directory,
            "metadata": metadata,
        }

    # ========================================================
    # Get available headings
    # ========================================================

    def _get_available_sections(
        self,
        drug_directory,
        metadata,
    ):
        """
        Get available section headings.

        Primary source:
            _metadata.json

        Fallback:
            JSON filenames inside the drug directory.
        """

        available_sections = (
            metadata.get(
                "available_sections",
                []
            )
        )

        # ----------------------------------------------------
        # Metadata already contains sections
        # ----------------------------------------------------

        if available_sections:

            return available_sections

        # ----------------------------------------------------
        # Fallback: inspect JSON filenames
        # ----------------------------------------------------

        sections = []

        for path in drug_directory.glob(
            "*.json"
        ):

            if path.name == "_metadata.json":
                continue

            sections.append(
                path.stem
            )

        return sorted(
            sections
        )

    # ========================================================
    # Filter sections before sending to LLM
    # ========================================================

    @staticmethod
    def _filter_sections(
        available_sections,
    ):
        """
        Remove sections that are generally not useful
        for clinical question retrieval.

        These sections can still be selected later if
        the question specifically requires them.
        """

        ignored_sections = {
            "spl_product_data_elements",
            "package_label_principal_display_panel",
            "questions",
            "inactive_ingredient",
            "storage_and_handling",
        }

        return [
            section
            for section in available_sections
            if section not in ignored_sections
        ]

    # ========================================================
    # LLM section selection
    # ========================================================

    def _llm_select_sections(
        self,
        question,
        drug_name,
        available_sections,
    ):
        """
        Ask Llama to select relevant headings.

        The LLM receives ONLY:

            - user question
            - drug name
            - available headings

        It does NOT receive the FDA text.

        Therefore this stage only performs routing.
        """

        sections_text = "\n".join(
            f"- {section}"
            for section in available_sections
        )

        prompt = f"""
You are a clinical information retrieval router.

Your task is to select ONLY the drug-label sections
that are directly useful for answering the user's question.

Drug:
{drug_name}

User question:
{question}

Available sections:
{sections_text}

Rules:

1. Select ONLY section names from the available list.
2. NEVER invent a section name.
3. Select only sections that are directly useful
   for answering the question.
4. Do NOT select a section merely because it might
   possibly contain related information.
5. Do NOT select unrelated general information.
6. Do NOT answer the medical question.
7. Do NOT explain your choices.
8. Return ONLY JSON.
9. If no section is relevant, return an empty list.

For a drug interaction question, prioritize sections
such as:

- drug_interactions
- warnings
- do_not_use
- ask_doctor
- ask_doctor_or_pharmacist

when they are available.

For a dosage question, prioritize:

- dosage_and_administration
- warnings
- ask_doctor

when they are available.

For a pregnancy question, prioritize:

- pregnancy_or_breast_feeding
- warnings
- ask_doctor

when they are available.

For an indication/use question, prioritize:

- indications_and_usage
- purpose

when they are available.

Return exactly:

{{
    "relevant_sections": [
        "section_name"
    ]
}}
"""

        try:

            print("\n--- SECTION SELECTOR ---")

            print(
                "Drug:",
                drug_name
            )

            print(
                "Question:",
                question
            )

            print(
                "Available sections:"
            )

            print(
                available_sections
            )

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

                        "relevant_sections": {
                            "type": "array",
                            "items": {
                                "type": "string"
                            },
                        },

                    },

                    "required": [
                        "relevant_sections",
                    ],
                },

                options={
                    "temperature": 0,
                },
            )

            content = (
                response[
                    "message"
                ][
                    "content"
                ]
            )

            print(
                "\nLLM RAW RESPONSE:"
            )

            print(
                content
            )

            result = json.loads(
                content
            )

            print(
                "\nPARSED RESULT:"
            )

            print(
                result
            )

            return {
                "relevant_sections": (
                    result.get(
                        "relevant_sections",
                        []
                    )
                )
            }

        except Exception as error:

            print(
                "\nLLM SECTION SELECTION ERROR:"
            )

            print(
                type(error).__name__
            )

            print(
                str(error)
            )

            return {
                "relevant_sections": []
            }

    # ========================================================
    # Select sections for one drug
    # ========================================================

    def select_for_drug(
        self,
        question,
        corrected_drug,
    ):
        """
        Select relevant sections for one corrected drug.

        Expected input:

        {
            "original": "paracmol",
            "llm_candidate": "paracetamol",
            "normalized": "acetaminophen",
            "confidence": 0.95,
            "status": "corrected",
            "rxcui": "161"
        }
        """

        drug_name = corrected_drug.get(
            "normalized"
        )

        rxcui = corrected_drug.get(
            "rxcui"
        )

        # ----------------------------------------------------
        # Validate corrected drug
        # ----------------------------------------------------

        if not drug_name or not rxcui:

            return {
                "original": corrected_drug.get(
                    "original"
                ),
                "drug_name": drug_name,
                "rxcui": rxcui,
                "relevant_sections": [],
                "status": "invalid",
            }

        # ----------------------------------------------------
        # Load structured drug directory
        # ----------------------------------------------------

        structured_data = (
            self._load_structured_drug(
                corrected_drug
            )
        )

        if structured_data is None:

            return {
                "original": corrected_drug.get(
                    "original"
                ),
                "drug_name": drug_name,
                "rxcui": rxcui,
                "relevant_sections": [],
                "status": "structured_data_not_found",
            }

        drug_directory = (
            structured_data[
                "directory"
            ]
        )

        metadata = (
            structured_data[
                "metadata"
            ]
        )

        # ----------------------------------------------------
        # Get available headings
        # ----------------------------------------------------

        available_sections = (
            self._get_available_sections(
                drug_directory,
                metadata,
            )
        )

        if not available_sections:

            return {
                "original": corrected_drug.get(
                    "original"
                ),
                "drug_name": drug_name,
                "rxcui": rxcui,
                "relevant_sections": [],
                "status": "no_sections",
            }

        # ----------------------------------------------------
        # Filter irrelevant technical sections
        # ----------------------------------------------------

        candidate_sections = (
            self._filter_sections(
                available_sections
            )
        )

        if not candidate_sections:

            return {
                "original": corrected_drug.get(
                    "original"
                ),
                "drug_name": drug_name,
                "rxcui": rxcui,
                "relevant_sections": [],
                "status": "no_candidate_sections",
            }

        # ----------------------------------------------------
        # Cache
        # ----------------------------------------------------

        cache_key = (
            question.strip().lower(),
            rxcui,
            tuple(candidate_sections),
        )

        if cache_key in self.cache:

            return self.cache[
                cache_key
            ]

        # ----------------------------------------------------
        # Ask Llama
        # ----------------------------------------------------

        llm_result = (
            self._llm_select_sections(
                question=question,
                drug_name=drug_name,
                available_sections=(
                    candidate_sections
                ),
            )
        )

        selected_sections = (
            llm_result.get(
                "relevant_sections",
                []
            )
        )

        # ----------------------------------------------------
        # Validate LLM output
        #
        # Only accept headings that actually exist.
        # ----------------------------------------------------

        selected_sections = [

            section

            for section in selected_sections

            if section in candidate_sections

        ]

        # Remove duplicates while preserving order.

        selected_sections = list(
            dict.fromkeys(
                selected_sections
            )
        )

        # ----------------------------------------------------
        # Calculate routing status
        #
        # We DO NOT ask the LLM for confidence.
        # The confidence field from the old version
        # was not meaningful for this task.
        # ----------------------------------------------------

        if selected_sections:

            status = "selected"

        else:

            status = "no_relevant_sections"

        result = {
            "original": corrected_drug.get(
                "original"
            ),
            "drug_name": drug_name,
            "rxcui": rxcui,
            "relevant_sections": (
                selected_sections
            ),
            "status": status,
        }

        self.cache[
            cache_key
        ] = result

        return result

    # ========================================================
    # Select sections for all corrected drugs
    # ========================================================

    def select_for_drugs(
        self,
        question,
        corrected_drugs,
    ):
        """
        Select relevant sections for every
        corrected medicine.

        corrected_drugs is the direct output
        of MedicineNameCorrector.
        """

        if not isinstance(
            corrected_drugs,
            list
        ):

            raise TypeError(
                "corrected_drugs must be "
                "a list of dictionaries."
            )

        results = []

        for corrected_drug in (
            corrected_drugs
        ):

            if not isinstance(
                corrected_drug,
                dict
            ):

                raise TypeError(
                    "Each item in corrected_drugs "
                    "must be a dictionary.\n"
                    f"Received: "
                    f"{corrected_drug!r}"
                )

            result = self.select_for_drug(
                question,
                corrected_drug,
            )

            results.append(
                result
            )

        return results


# ============================================================
# Convenience function
# ============================================================

def select_relevant_sections(
    question,
    corrected_drugs,
    model="llama3.1:8b",
):
    """
    Main function to call from the pipeline.
    """

    selector = SectionSelector(
        model=model
    )

    return selector.select_for_drugs(
        question,
        corrected_drugs
    )


# ============================================================
# Test
# ============================================================

if __name__ == "__main__":

    question = (
        "Can I take ibuprofen "
        "with paracmol?"
    )

    corrected_drugs = [

        {
            "original": "ibuprofen",
            "llm_candidate": "ibuprofen",
            "normalized": "ibuprofen",
            "confidence": 1.0,
            "status": "exact",
            "rxcui": "5640",
        },

        {
            "original": "paracmol",
            "llm_candidate": "paracetamol",
            "normalized": "acetaminophen",
            "confidence": 0.95,
            "status": "corrected",
            "rxcui": "161",
        },
    ]

    results = select_relevant_sections(
        question,
        corrected_drugs,
    )

    print(
        "\nRelevant Sections:"
    )

    for result in results:

        print(
            json.dumps(
                result,
                indent=2
            )
        )