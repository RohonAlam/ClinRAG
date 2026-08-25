# evidence_extractor.py

import json
from pathlib import Path


# ============================================================
# Configuration
# ============================================================

BASE_DIR = Path(__file__).resolve().parent

STRUCTURED_DATA_DIR = (
    BASE_DIR / "structured_drug_data"
)


class EvidenceExtractor:

    def __init__(self):
        pass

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

            "Acetaminophen"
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
        Find the structured directory for a drug.

        Expected:

            structured_drug_data/
            └── 5640_ibuprofen/
        """

        if not rxcui:
            return None

        normalized_name = (
            self._normalize_filename(
                drug_name
            )
        )

        # ----------------------------------------------------
        # Exact match
        # ----------------------------------------------------

        expected_directory = (
            STRUCTURED_DATA_DIR
            / f"{rxcui}_{normalized_name}"
        )

        if expected_directory.is_dir():

            return expected_directory

        # ----------------------------------------------------
        # Fallback: RxCUI lookup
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
    # Find section file
    # ========================================================

    def _find_section_file(
        self,
        drug_directory,
        section_name,
    ):
        """
        Find the JSON file for a selected section.

        Example:

            warnings
                ->
            warnings.json
        """

        if not section_name:
            return None

        # ----------------------------------------------------
        # Expected filename
        # ----------------------------------------------------

        section_filename = (
            section_name.strip()
            + ".json"
        )

        section_path = (
            drug_directory
            / section_filename
        )

        if section_path.exists():

            return section_path

        return None

    # ========================================================
    # Extract one section
    # ========================================================

    def extract_section(
        self,
        drug_name,
        rxcui,
        section_name,
    ):
        """
        Extract the actual FDA text from one section.

        Returns:

        {
            "drug_name": "ibuprofen",
            "rxcui": "5640",
            "section": "warnings",
            "text": [...]
        }
        """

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

            return {
                "drug_name": drug_name,
                "rxcui": rxcui,
                "section": section_name,
                "text": [],
                "status": "drug_directory_not_found",
            }

        # ----------------------------------------------------
        # Find section file
        # ----------------------------------------------------

        section_path = (
            self._find_section_file(
                drug_directory,
                section_name,
            )
        )

        if section_path is None:

            return {
                "drug_name": drug_name,
                "rxcui": rxcui,
                "section": section_name,
                "text": [],
                "status": "section_file_not_found",
            }

        # ----------------------------------------------------
        # Read section JSON
        # ----------------------------------------------------

        try:

            section_data = (
                self._load_json(
                    section_path
                )
            )

        except Exception as error:

            return {
                "drug_name": drug_name,
                "rxcui": rxcui,
                "section": section_name,
                "text": [],
                "status": "read_error",
                "error": str(error),
            }

        # ----------------------------------------------------
        # Extract text
        # ----------------------------------------------------

        text = section_data.get(
            "text",
            []
        )

        # ----------------------------------------------------
        # Normalize text to list
        # ----------------------------------------------------

        if isinstance(
            text,
            str
        ):

            text = [
                text
            ]

        elif not isinstance(
            text,
            list
        ):

            text = [
                str(text)
            ]

        # ----------------------------------------------------
        # Remove empty text
        # ----------------------------------------------------

        text = [
            item.strip()
            for item in text
            if isinstance(
                item,
                str
            )
            and item.strip()
        ]

        return {
            "drug_name": drug_name,
            "rxcui": rxcui,
            "section": section_name,
            "text": text,
            "status": "extracted",
        }

    # ========================================================
    # Extract all selected sections for one drug
    # ========================================================

    def extract_for_drug(
        self,
        section_result,
    ):
        """
        Extract all selected sections for one drug.

        Input:

        {
            "original": "paracmol",
            "drug_name": "acetaminophen",
            "rxcui": "161",
            "relevant_sections": [
                "warnings",
                "do_not_use"
            ],
            "status": "selected"
        }
        """

        drug_name = section_result.get(
            "drug_name"
        )

        rxcui = section_result.get(
            "rxcui"
        )

        selected_sections = (
            section_result.get(
                "relevant_sections",
                []
            )
        )

        # ----------------------------------------------------
        # Validate
        # ----------------------------------------------------

        if not drug_name or not rxcui:

            return {
                "original": section_result.get(
                    "original"
                ),
                "drug_name": drug_name,
                "rxcui": rxcui,
                "evidence": [],
                "status": "invalid",
            }

        if not selected_sections:

            return {
                "original": section_result.get(
                    "original"
                ),
                "drug_name": drug_name,
                "rxcui": rxcui,
                "evidence": [],
                "status": "no_selected_sections",
            }

        # ----------------------------------------------------
        # Extract each section
        # ----------------------------------------------------

        evidence = []

        for section_name in (
            selected_sections
        ):

            result = self.extract_section(
                drug_name=drug_name,
                rxcui=rxcui,
                section_name=section_name,
            )

            evidence.append(
                result
            )

        # ----------------------------------------------------
        # Determine overall status
        # ----------------------------------------------------

        successful = [
            item
            for item in evidence
            if item["status"] == "extracted"
        ]

        if successful:

            status = "extracted"

        else:

            status = "no_evidence"

        return {
            "original": section_result.get(
                "original"
            ),
            "drug_name": drug_name,
            "rxcui": rxcui,
            "evidence": evidence,
            "status": status,
        }

    # ========================================================
    # Extract evidence for all drugs
    # ========================================================

    def extract_for_drugs(
        self,
        section_results,
    ):
        """
        Extract evidence for all drugs.

        Input:

            section_results
                from section_selector.py
        """

        if not isinstance(
            section_results,
            list
        ):

            raise TypeError(
                "section_results must be "
                "a list of dictionaries."
            )

        results = []

        for section_result in (
            section_results
        ):

            if not isinstance(
                section_result,
                dict
            ):

                raise TypeError(
                    "Each item in section_results "
                    "must be a dictionary."
                )

            result = self.extract_for_drug(
                section_result
            )

            results.append(
                result
            )

        return results


# ============================================================
# Convenience function
# ============================================================

def extract_evidence(
    section_results,
):
    """
    Main function to call from the pipeline.
    """

    extractor = EvidenceExtractor()

    return extractor.extract_for_drugs(
        section_results
    )


# ============================================================
# Test
# ============================================================

if __name__ == "__main__":

    section_results = [

        {
            "original": "ibuprofen",

            "drug_name": "ibuprofen",

            "rxcui": "5640",

            "relevant_sections": [
                "warnings",
                "do_not_use",
                "ask_doctor",
            ],

            "status": "selected",
        },

        {
            "original": "paracmol",

            "drug_name": "acetaminophen",

            "rxcui": "161",

            "relevant_sections": [
                "warnings",
                "do_not_use",
                "ask_doctor_or_pharmacist",
            ],

            "status": "selected",
        },
    ]

    results = extract_evidence(
        section_results
    )

    print(
        "\nExtracted Evidence:"
    )

    print(
        json.dumps(
            results,
            indent=2,
            ensure_ascii=False,
        )
    )