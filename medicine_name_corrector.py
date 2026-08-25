# Updated `medicine_name_corrector.py`


# medicine_name_corrector.py

import json
import ollama

from rxnorm import normalize_drug


class MedicineNameCorrector:

    def __init__(
        self,
        model="llama3.1:8b",
        confidence_threshold=0.80,
    ):
        self.model = model
        self.confidence_threshold = confidence_threshold

        # Avoid repeatedly asking the LLM
        # about the same medicine.
        self.cache = {}

    @staticmethod
    def _normalize_text(text):

        if not text:
            return ""

        text = text.strip().lower()
        text = " ".join(text.split())

        return text

    def _llm_correct(self, medicine_name):

        prompt = f"""
You are a medicine name normalization system.

The user entered this medicine name:

"{medicine_name}"

It may contain:
- spelling mistakes
- missing letters
- extra letters
- transposed letters
- typing errors
- common brand names

Identify the most likely intended medicine.

Rules:
1. Return ONLY JSON.
2. Do not invent a medicine.
3. Return null if you cannot identify it confidently.
4. Return the common generic medicine name when possible.

Return:

{{
    "corrected_name": "medicine name or null",
    "confidence": 0.0
}}
"""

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
                        "corrected_name": {
                            "type": [
                                "string",
                                "null",
                            ]
                        },

                        "confidence": {
                            "type": "number"
                        },
                    },

                    "required": [
                        "corrected_name",
                        "confidence",
                    ],
                },

                options={
                    "temperature": 0,
                },
            )

            content = response[
                "message"
            ][
                "content"
            ]

            return json.loads(content)

        except Exception as e:

            print(
                "LLM correction error:",
                e,
            )

            return {
                "corrected_name": None,
                "confidence": 0.0,
            }

    def correct(self, medicine_name):

        if not medicine_name:

            return {
                "original": medicine_name,
                "llm_candidate": None,
                "normalized": None,
                "confidence": 0.0,
                "status": "invalid",
            }

        original = medicine_name.strip()

        normalized_input = (
            self._normalize_text(original)
        )

        # -----------------------------------------------------
        # Cache
        # -----------------------------------------------------

        if normalized_input in self.cache:

            return self.cache[
                normalized_input
            ]

        # -----------------------------------------------------
        # Step 1: Ask Llama
        # -----------------------------------------------------

        llm_result = self._llm_correct(
            original
        )

        candidate = llm_result.get(
            "corrected_name"
        )

        confidence = llm_result.get(
            "confidence",
            0.0,
        )

        # -----------------------------------------------------
        # Step 2: LLM couldn't identify it
        # -----------------------------------------------------

        if not candidate:

            result = {
                "original": original,
                "llm_candidate": None,
                "normalized": None,
                "confidence": confidence,
                "status": "not_found",
            }

            self.cache[
                normalized_input
            ] = result

            return result

        # Normalize LLM candidate for consistent comparison
        candidate = self._normalize_text(
            candidate
        )

        # -----------------------------------------------------
        # Step 3: Confidence check
        # -----------------------------------------------------

        if confidence < self.confidence_threshold:

            result = {
                "original": original,
                "llm_candidate": candidate,
                "normalized": None,
                "confidence": confidence,
                "status": "needs_confirmation",
            }

            self.cache[
                normalized_input
            ] = result

            return result

        # -----------------------------------------------------
        # Step 4: RxNorm validation
        # -----------------------------------------------------

        rxnorm_result = normalize_drug(
            candidate
        )

        # -----------------------------------------------------
        # Step 5: RxNorm found it
        # -----------------------------------------------------

        if rxnorm_result["status"] == "found":

            ingredient = (
                rxnorm_result.get(
                    "ingredient"
                )
            )

            # Prefer the RxNorm ingredient
            # as the canonical name.
            if ingredient:

                normalized_name = (
                    ingredient["name"]
                )

                rxcui = ingredient[
                    "rxcui"
                ]

            else:

                normalized_name = (
                    rxnorm_result[
                        "concept"
                    ]["name"]
                )

                rxcui = rxnorm_result[
                    "concept"
                ]["rxcui"]

            # -------------------------------------------------
            # Determine whether the input was already exact
            # -------------------------------------------------

            if (
                normalized_input
                == self._normalize_text(
                    candidate
                )
            ):
                status = "exact"

            else:
                status = "corrected"

            result = {
                "original": original,

                # What Llama thinks the user meant
                "llm_candidate": candidate,

                # Canonical RxNorm ingredient
                "normalized": normalized_name,

                "confidence": confidence,

                "status": status,

                # RxNorm identifier
                "rxcui": rxcui,
            }

        # -----------------------------------------------------
        # Step 6: RxNorm rejected the candidate
        # -----------------------------------------------------

        else:

            result = {
                "original": original,

                # Preserve Llama's candidate even though
                # RxNorm could not validate it.
                "llm_candidate": candidate,

                "normalized": None,

                "confidence": confidence,

                "status": "not_validated",
            }

        # -----------------------------------------------------
        # Cache final result
        # -----------------------------------------------------

        self.cache[
            normalized_input
        ] = result

        return result

    def correct_many(self, medicine_names):

        return [
            self.correct(name)
            for name in medicine_names
        ]