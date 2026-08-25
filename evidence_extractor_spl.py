# evidence_extractor_spl.py

import json
from pathlib import Path


# ============================================================
# Configuration
# ============================================================

BASE_DIR = Path(__file__).resolve().parent

STRUCTURED_DATA_DIR = (
    BASE_DIR / "structured_spl_drug_data"
)


class SPLEvidenceExtractor:

    def __init__(
        self,
        structured_data_dir=STRUCTURED_DATA_DIR,
    ):
        self.structured_data_dir = Path(
            structured_data_dir
        )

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
    # Find drug directory
    # ========================================================

    def _find_drug_directory(
        self,
        rxcui,
        drug_name,
    ):
        """
        Find the directory:

            {rxcui}_{drug_name}

        RxCUI is used as the primary identifier.
        """

        if not rxcui:

            return None

        # ----------------------------------------------------
        # Search by RxCUI
        # ----------------------------------------------------

        matches = [

            path

            for path in self.structured_data_dir.glob(
                f"{rxcui}_*"
            )

            if path.is_dir()

        ]

        if not matches:

            return None

        # ----------------------------------------------------
        # Prefer normalized drug-name match
        # ----------------------------------------------------

        if drug_name:

            normalized_name = (
                drug_name
                .strip()
                .lower()
                .replace(" ", "_")
            )

            expected = (
                self.structured_data_dir
                / f"{rxcui}_{normalized_name}"
            )

            if expected.is_dir():

                return expected

        return matches[0]

    # ========================================================
    # Extract one section
    # ========================================================

    def _extract_section(
        self,
        drug_directory,
        section_name,
    ):
        """
        Read one section JSON file.

        Example:

            warnings.json

        Returns the paragraphs contained
        in that section.
        """

        section_path = (
            drug_directory
            / f"{section_name}.json"
        )

        if not section_path.exists():

            return {
                "section": section_name,
                "status": "file_not_found",
                "paragraphs": [],
            }

        try:

            data = self._load_json(
                section_path
            )

        except Exception as error:

            return {
                "section": section_name,
                "status": "read_error",
                "error": str(error),
                "paragraphs": [],
            }

        paragraphs = data.get(
            "paragraphs",
            []
        )

        extracted = []

        for paragraph in paragraphs:

            if not isinstance(
                paragraph,
                dict,
            ):
                continue

            text = paragraph.get(
                "text"
            )

            if not text:

                continue

            text = str(
                text
            ).strip()

            if not text:

                continue

            extracted.append({

                "id": paragraph.get(
                    "id"
                ),

                "text": text,
            })

        return {
            "section": section_name,
            "title": data.get(
                "title"
            ),
            "status": "extracted",
            "paragraphs": extracted,
        }

    # ========================================================
    # Extract evidence for one drug
    # ========================================================

    def extract_for_drug(
        self,
        selected_drug,
    ):
        """
        Extract evidence for one drug using
        the output of section_selector_spl.py.

        Expected input:

        {
            "original": "paracmol",
            "drug_name": "acetaminophen",
            "rxcui": "161",
            "drug_directory": "...",
            "relevant_sections": [
                "warnings",
                "do_not_use",
                "ask_a_doctor_before_use_if_you_have"
            ],
            "status": "selected"
        }
        """

        original = selected_drug.get(
            "original"
        )

        drug_name = selected_drug.get(
            "drug_name"
        )

        rxcui = selected_drug.get(
            "rxcui"
        )

        selected_sections = (
            selected_drug.get(
                "relevant_sections",
                []
            )
        )

        # ----------------------------------------------------
        # Validate input
        # ----------------------------------------------------

        if not drug_name or not rxcui:

            return {
                "original": original,
                "drug_name": drug_name,
                "rxcui": rxcui,
                "evidence": [],
                "status": "invalid",
            }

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
                "original": original,
                "drug_name": drug_name,
                "rxcui": rxcui,
                "evidence": [],
                "status": "drug_directory_not_found",
            }

        # ----------------------------------------------------
        # No sections selected
        # ----------------------------------------------------

        if not selected_sections:

            return {
                "original": original,
                "drug_name": drug_name,
                "rxcui": rxcui,
                "drug_directory": str(
                    drug_directory
                ),
                "evidence": [],
                "status": "no_sections_selected",
            }

        # ----------------------------------------------------
        # Extract selected sections
        # ----------------------------------------------------

        evidence = []

        section_results = []

        for section_name in selected_sections:

            result = self._extract_section(
                drug_directory,
                section_name,
            )

            section_results.append(
                result
            )

            if result["status"] != "extracted":

                continue

            for paragraph in result[
                "paragraphs"
            ]:

                evidence.append({

                    "drug_name": drug_name,

                    "rxcui": rxcui,

                    "section": section_name,

                    "section_title": (
                        result.get(
                            "title"
                        )
                    ),

                    "paragraph_id": (
                        paragraph.get(
                            "id"
                        )
                    ),

                    "text": paragraph.get(
                        "text"
                    ),

                    "source": "FDA_SPL",
                })

        # ----------------------------------------------------
        # Result
        # ----------------------------------------------------

        if evidence:

            status = "extracted"

        else:

            status = "no_evidence"

        return {

            "original": original,

            "drug_name": drug_name,

            "rxcui": rxcui,

            "drug_directory": str(
                drug_directory
            ),

            "selected_sections": (
                selected_sections
            ),

            "section_results": (
                section_results
            ),

            "evidence": evidence,

            "status": status,
        }

    # ========================================================
    # Extract evidence for all drugs
    # ========================================================

    def extract_for_drugs(
        self,
        selected_drugs,
    ):
        """
        Extract evidence for all drugs returned
        by the section selector.
        """

        if not isinstance(
            selected_drugs,
            list,
        ):

            raise TypeError(
                "selected_drugs must be "
                "a list of dictionaries."
            )

        results = []

        for selected_drug in selected_drugs:

            if not isinstance(
                selected_drug,
                dict,
            ):

                raise TypeError(
                    "Each selected drug must "
                    "be a dictionary."
                )

            result = self.extract_for_drug(
                selected_drug
            )

            results.append(
                result
            )

        return results


# ============================================================
# Convenience function
# ============================================================

def extract_evidence(
    selected_drugs,
):
    """
    Main function used by the pipeline.
    """

    extractor = SPLEvidenceExtractor()

    return extractor.extract_for_drugs(
        selected_drugs
    )


# ============================================================
# Test
# ============================================================

if __name__ == "__main__":

    selected_drugs = [

        {
            "original": "ibuprofen",

            "drug_name": "ibuprofen",

            "rxcui": "5640",

            "drug_directory": (
                "structured_spl_drug_data/"
                "5640_ibuprofen"
            ),

            "relevant_sections": [

                "warnings",

                "do_not_use",

                "ask_a_doctor_before_use_if",
            ],

            "status": "selected",
        },

        {
            "original": "paracmol",

            "drug_name": "acetaminophen",

            "rxcui": "161",

            "drug_directory": (
                "structured_spl_drug_data/"
                "161_acetaminophen"
            ),

            "relevant_sections": [

                "warnings",

                "do_not_use",

                "ask_a_doctor_before_use_if_you_have",
            ],

            "status": "selected",
        },
    ]

    results = extract_evidence(
        selected_drugs
    )

    print(
        "\n--- EXTRACTED EVIDENCE ---"
    )

    for result in results:

        print(
            "\nDrug:",
            result["drug_name"]
        )

        print(
            "RxCUI:",
            result["rxcui"]
        )

        print(
            "Status:",
            result["status"]
        )

        print(
            "Sections:",
            result.get(
                "selected_sections",
                []
            )
        )

        print(
            "\nEvidence:"
        )

        for evidence in result.get(
            "evidence",
            []
        ):

            print(
                "\n"
                f"[{evidence['section']}] "
                f"{evidence['paragraph_id']}"
            )

            print(
                evidence["text"]
            )