import spacy

from medicine_name_corrector import MedicineNameCorrector
from drug_data_acquisition_spl import fetch_from_corrected_drugs
from section_selector_spl import select_relevant_sections
from evidence_extractor_spl import (
    extract_evidence
)
from retriever import retrieve_evidence
from answer_generator import generate_answer


nlp = spacy.load("en_core_med7_trf")

print("Med7 loaded successfully")


def detect_drugs(text):
    doc = nlp(text)
    drugs = []

    if not doc.ents:
        print("\nNo entities detected")

    for ent in doc.ents:
        if ent.label_ == "DRUG" :
            drugs.append({
                "text": ent.text,
                "label" : ent.label_,
                "start": ent.start_char,
                "end": ent.end_char
            })

    return drugs







while True :
    question = input("Enter your question - (type 'bye' to exit )")

    if question.lower() == "bye" :
        break

    drugs = detect_drugs(question)
    # Extract only drug names
    drug_names = [
        drug["text"]
        for drug in drugs
    ]
    # Medicine correction + RxNorm validation
    corrector = MedicineNameCorrector()

    corrected_drugs = corrector.correct_many(
        drug_names
    )
    # Acquire OpenFDA data
    acquisition_results = fetch_from_corrected_drugs(
        corrected_drugs
    )

    section_results = select_relevant_sections(
        question,
        corrected_drugs
    )
    evidence_results = extract_evidence(
        section_results
    )
    retrieval_result = retrieve_evidence(
        question=question,
        evidence_results=evidence_results,
        top_k=5,
    )
    retrieved_evidence = (
        retrieval_result["results"]
    )
    answer_result = generate_answer(
        question=question,
        retrieved_evidence=retrieval_result["results"],
    )
    print(answer_result)

