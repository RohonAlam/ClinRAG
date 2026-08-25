# section_selector_spl.py

import json
from pathlib import Path

import ollama


# ============================================================
# Configuration
# ============================================================

BASE_DIR = Path(__file__).resolve().parent

STRUCTURED_DATA_DIR = (
    BASE_DIR / "structured_spl_drug_data"
)


class SPLSectionSelector:

    def __init__(
        self,
        model="llama3.1:8b",
    ):
        self.model = model

        # Cache repeated requests.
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
    # Normalize drug name
    # ========================================================

    @staticmethod
    def _normalize_name(text):
        """
        Normalize a drug name for directory lookup.
        """

        if not text:
            return ""

        text = text.strip().lower()

        text = " ".join(
            text.split()
        )

        return text.replace(
            " ",
            "_"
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
        Find:

            structured_spl_drug_data/
            └── {rxcui}_{drug_name}/
        """

        if not rxcui:

            return None

        normalized_name = (
            self._normalize_name(
                drug_name
            )
        )

        # ----------------------------------------------------
        # Exact directory
        # ----------------------------------------------------

        expected_directory = (
            STRUCTURED_DATA_DIR
            / f"{rxcui}_{normalized_name}"
        )

        if expected_directory.is_dir():

            return expected_directory

        # ----------------------------------------------------
        # Fallback: RxCUI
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
    # Load metadata
    # ========================================================

    def _load_drug_metadata(
        self,
        corrected_drug,
    ):
        """
        Load _metadata.json for one corrected drug.
        """

        rxcui = corrected_drug.get(
            "rxcui"
        )

        drug_name = corrected_drug.get(
            "normalized"
        )

        if not rxcui or not drug_name:

            return None

        drug_directory = (
            self._find_drug_directory(
                rxcui,
                drug_name,
            )
        )

        if drug_directory is None:

            print(
                f"Drug directory not found: "
                f"{drug_name} "
                f"(RxCUI {rxcui})"
            )

            return None

        metadata_path = (
            drug_directory
            / "_metadata.json"
        )

        if not metadata_path.exists():

            print(
                f"Metadata not found: "
                f"{metadata_path}"
            )

            return None

        try:

            metadata = self._load_json(
                metadata_path
            )

        except Exception as error:

            print(
                f"Failed to load metadata: "
                f"{error}"
            )

            return None

        return {
            "directory": drug_directory,
            "metadata": metadata,
        }

    # ========================================================
    # Get available sections
    # ========================================================

    def _get_available_sections(
        self,
        drug_directory,
        metadata,
    ):
        """
        Get section names.

        Primary source:
            _metadata.json

        Fallback:
            actual .json files in the folder.
        """

        sections = metadata.get(
            "available_sections",
            []
        )

        if sections:

            return sections

        # ----------------------------------------------------
        # Filesystem fallback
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
    # Validate section files
    # ========================================================

    @staticmethod
    def _validate_sections(
        drug_directory,
        sections,
    ):
        """
        Only keep sections whose JSON file
        actually exists.
        """

        valid_sections = []

        for section in sections:

            section_path = (
                drug_directory
                / f"{section}.json"
            )

            if section_path.exists():

                valid_sections.append(
                    section
                )

        return valid_sections

    # ========================================================
    # Filter technical sections
    # ========================================================

    @staticmethod
    def _filter_sections(
        sections,
    ):
        """
        Remove sections that are normally
        irrelevant for clinical questions.

        We are NOT deleting them from the
        underlying data.

        We are only hiding them from the
        LLM router by default.
        """

        ignored_sections = {
            "inactive_ingredients",
            "questions_or_comments",
            "principal_display_panel",
            "other_information",
        }

        return [
            section

            for section in sections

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
        Ask Llama to route the question to
        relevant FDA SPL sections.

        Important:

        The LLM receives section names only.

        It does NOT receive the actual
        medical evidence.
        """

        sections_text = "\n".join(

            f"- {section}"

            for section in available_sections

        )

        prompt = f"""
You are a clinical information retrieval router.

Your ONLY task is to select the FDA drug-label
sections that are directly useful for answering
the user's question.

Drug:
{drug_name}

User question:
{question}

Available FDA SPL sections:
{sections_text}

Rules:

1. Select ONLY sections from the available list.
2. NEVER invent a section.
3. Do NOT answer the question.
4. Do NOT provide medical advice.
5. Do NOT explain your reasoning.
6. Select sections that contain evidence needed
   to answer the question.
7. Prefer the smallest useful set of sections.
8. If a highly relevant section exists, select it.
9. You may select multiple sections when necessary.
10. Return ONLY JSON.

Examples of routing:

Interaction question:
"Can I take ibuprofen with acetaminophen?"

Prefer sections such as:
- warnings
- do_not_use
- ask_a_doctor_before_use_if
- ask_a_doctor_or_pharmacist_before_use_if_you_are

when they actually exist.

Dosage question:
"How much ibuprofen can I take?"

Prefer:
- directions
- warnings
- ask_a_doctor_before_use_if

when available.

Pregnancy question:
"Can I take this during pregnancy?"

Prefer:
- if_pregnant_or_breast_feeding
- warnings
- ask_a_doctor_before_use_if

when available.

Use/indication question:
"What is ibuprofen used for?"

Prefer:
- uses
- purpose

when available.

Return exactly:

{{
    "relevant_sections": [
        "section_name"
    ]
}}
"""

        try:

            print(
                "\n--- SPL SECTION SELECTOR ---"
            )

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

            selected = result.get(
                "relevant_sections",
                []
            )

            return {
                "relevant_sections": selected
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
        Select relevant SPL sections for one drug.

        Input:

        {
            "original": "paracmol",
            "llm_candidate": "paracetamol",
            "normalized": "acetaminophen",
            "confidence": 0.95,
            "status": "corrected",
            "rxcui": "161"
        }
        """

        original = corrected_drug.get(
            "original"
        )

        drug_name = corrected_drug.get(
            "normalized"
        )

        rxcui = corrected_drug.get(
            "rxcui"
        )

        # ----------------------------------------------------
        # Validate
        # ----------------------------------------------------

        if not drug_name or not rxcui:

            return {
                "original": original,
                "drug_name": drug_name,
                "rxcui": rxcui,
                "relevant_sections": [],
                "status": "invalid",
            }

        # ----------------------------------------------------
        # Load metadata
        # ----------------------------------------------------

        structured_data = (
            self._load_drug_metadata(
                corrected_drug
            )
        )

        if structured_data is None:

            return {
                "original": original,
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
        # Available sections
        # ----------------------------------------------------

        available_sections = (
            self._get_available_sections(
                drug_directory,
                metadata,
            )
        )

        # ----------------------------------------------------
        # Make sure metadata and files agree
        # ----------------------------------------------------

        available_sections = (
            self._validate_sections(
                drug_directory,
                available_sections,
            )
        )

        if not available_sections:

            return {
                "original": original,
                "drug_name": drug_name,
                "rxcui": rxcui,
                "relevant_sections": [],
                "status": "no_sections",
            }

        # ----------------------------------------------------
        # Remove technical sections
        # ----------------------------------------------------

        candidate_sections = (
            self._filter_sections(
                available_sections
            )
        )

        if not candidate_sections:

            return {
                "original": original,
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
            str(rxcui),
            tuple(candidate_sections),
        )

        if cache_key in self.cache:

            return self.cache[
                cache_key
            ]

        # ----------------------------------------------------
        # LLM routing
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
        # ----------------------------------------------------

        selected_sections = [

            section

            for section in selected_sections

            if section in candidate_sections

        ]

        # Remove duplicates.

        selected_sections = list(
            dict.fromkeys(
                selected_sections
            )
        )

        # ----------------------------------------------------
        # Result
        # ----------------------------------------------------

        if selected_sections:

            status = "selected"

        else:

            status = "no_relevant_sections"

        result = {

            "original": original,

            "drug_name": drug_name,

            "rxcui": rxcui,

            "drug_directory": str(
                drug_directory
            ),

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
    # Select sections for all drugs
    # ========================================================

    def select_for_drugs(
        self,
        question,
        corrected_drugs,
    ):
        """
        Run section selection for every
        corrected medicine.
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
                    "Each corrected drug "
                    "must be a dictionary."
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
    Main function used by the pipeline.
    """

    selector = SPLSectionSelector(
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