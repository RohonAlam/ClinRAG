# ClinRAG

ClinRAG is a local Retrieval-Augmented Generation (RAG) pipeline for answering medication-related questions using structured drug labeling data.

The current pipeline combines:

- Med7 for medicine-name extraction
- LLM-assisted medicine-name correction
- RxNorm validation / RxCUI mapping
- DailyMed Structured Product Label (SPL) acquisition
- LLM-based section selection
- Paragraph-level evidence extraction
- BGE embeddings for semantic retrieval
- Local Llama 3.1 through Ollama for answer generation
- ChromaDB/vector storage components used by the project

> **Current status:** The core end-to-end pipeline is functional and has been tested with single-drug questions and multi-drug questions. Interaction questions may return `insufficient_evidence` when the retrieved FDA labeling does not directly establish an interaction.

---

## Architecture

```text
User Question
     │
     ▼
Medicine Extraction
     │
     ▼
Medicine Name Correction
     │
     ▼
RxNorm Validation
     │
     ▼
DailyMed SPL Acquisition
     │
     ▼
SPL Section Selector
     │
     ▼
Evidence Extractor
     │
     ▼
BGE Semantic Retriever
     │
     ▼
Local LLM Answer Generator
     │
     ▼
Grounded Answer + Evidence Provenance
```

### Main pipeline

```text
main.py
 ├── medicine_name_corrector.py
 ├── rxnorm.py
 ├── drug_data_acquisition_spl.py
 ├── section_selector_spl.py
 ├── evidence_extractor_spl.py
 ├── retriever.py
 └── answer_generator.py
```

---

## Features

### Medicine normalization

The system can correct misspelled medicine names and map them to normalized names and RxCUIs.

Example:

```text
paracmol
    ↓
paracetamol
    ↓
acetaminophen
    ↓
RxCUI 161
```

### DailyMed SPL acquisition

The current pipeline uses DailyMed Structured Product Label (SPL) XML data rather than relying only on the original OpenFDA label representation.

Each drug is stored as a directory containing section-level JSON files and the original SPL XML.

Example:

```text
structured_spl_drug_data/
└── 5640_ibuprofen/
    ├── purpose.json
    ├── uses.json
    ├── warnings.json
    ├── do_not_use.json
    ├── directions.json
    ├── raw_spl.xml
    └── ...
```

### Dynamic section selection

The section selector receives the user's question and the sections available for a drug.

For example:

```text
Question:
When to use paracetamol?

Selected sections:
- uses
- purpose
```

### Evidence extraction

Only the selected SPL sections are converted into paragraph-level evidence.

Each evidence item retains provenance such as:

```json
{
  "drug_name": "acetaminophen",
  "rxcui": "161",
  "section": "warnings",
  "section_title": "Warnings",
  "paragraph_id": "warnings_001",
  "source": "FDA_SPL"
}
```

### Semantic retrieval

The retriever uses:

```text
BAAI/bge-small-en-v1.5
```

to rank extracted evidence paragraphs against the user's question.

### Grounded answer generation

The final answer is generated using a local LLM through Ollama.

The generator is instructed to:

- use only supplied evidence
- avoid unsupported medical claims
- avoid inventing interactions
- return `insufficient_evidence` when the evidence does not establish an answer
- preserve evidence provenance

---

## Requirements

- Python 3.13
- Ollama
- Llama 3.1 8B (or the configured local Ollama model)
- Internet access for DailyMed/RxNorm data acquisition
- Sufficient disk space for embedding models and local model files

See `requirements.txt` for Python dependencies.

---

## Installation

Create and activate a virtual environment.

### Windows PowerShell

```powershell
python -m venv .venv_rag

.venv_rag\Scripts\Activate.ps1
```

Install dependencies:

```powershell
pip install -r requirements.txt
```

Install / configure Ollama separately, then pull the model:

```powershell
ollama pull llama3.1:8b
```

Make sure Ollama is running before using the answer generator.

---

## Running ClinRAG

Run:

```powershell
python main.py
```

The application accepts questions continuously.

Type:

```text
bye
```

to exit.

Example:

```text
ClinRAG Medical Question Answering System
Type 'bye' to exit.

Enter your question - when to use paracetamol?

...

Use paracetamol to temporarily relieve minor aches
and pains, such as headache, backache, and toothache,
and to reduce fever.
```

---

## Current data flow

For a question such as:

```text
When to use paracetamol?
```

the system performs:

```text
1. Extract medicine
        ↓
2. Correct medicine name
        ↓
3. Resolve RxCUI
        ↓
4. Acquire DailyMed SPL
        ↓
5. Select relevant sections
        ↓
6. Extract evidence paragraphs
        ↓
7. Rank evidence with BGE
        ↓
8. Generate grounded answer
```

For:

```text
Can I use aspirin with paracetamol?
```

the system may return:

```json
{
  "confidence": 0.0,
  "status": "insufficient_evidence"
}
```

when the available FDA SPL evidence does not directly establish whether the two medicines can be used together.

This abstention is intentional: the system should not infer medication compatibility from unrelated individual warnings.

---

## Project Structure

```text
ClinRAG/
│
├── main.py
├── medicine_name_corrector.py
├── rxnorm.py
│
├── drug_data_acquisition_spl.py
├── section_selector_spl.py
├── evidence_extractor_spl.py
├── retriever.py
├── answer_generator.py
│
├── build_vector_database.py
├── test_embedding.py
├── test1.ipynb
│
├── structured_spl_drug_data/
│   └── <rxcui>_<drug_name>/
│       ├── *.json
│       └── raw_spl.xml
│
├── chroma_db/
│   └── local vector database files
│
├── past_versions/
│   └── previous implementations
│
├── requirements.txt
├── .gitignore
└── README.md
```

---

## Development Notes

The project currently uses a staged RAG architecture rather than directly embedding entire drug labels.

The important distinction is:

```text
Section Selector
    ↓
decides which sections are relevant

Evidence Extractor
    ↓
extracts paragraph-level evidence from those sections

Retriever
    ↓
ranks the extracted paragraphs

Answer Generator
    ↓
generates an answer only from retrieved evidence
```

This keeps retrieval focused and makes evidence provenance traceable.

---

## Current Limitations

The current version is a research/prototype system and has known limitations.

### 1. SPL paragraph extraction

Some SPL sections may produce incomplete fragments rather than perfectly reconstructed paragraphs.

For example:

```text
Severe liver damage may occur if you take
```

may be separated from the rest of the original statement.

This is an area for future improvement.

### 2. Section selection

The LLM section selector can sometimes select an additional safety-related section that is not strictly required by the question.

### 3. Drug interactions

The current FDA SPL evidence may not contain a direct statement for every possible drug pair.

Therefore the system can correctly return:

```text
insufficient_evidence
```

rather than making an unsupported compatibility claim.

### 4. Retrieval

The current retriever is semantic similarity based. It does not yet use a dedicated reranker or hybrid lexical + semantic retrieval strategy.

### 5. Medical use

This project is intended as a technical/research project and should not be treated as a substitute for professional medical advice.

---

## Future Improvements

Potential next steps:

- Improve SPL paragraph reconstruction
- Make section selection stricter
- Add hybrid BM25 + embedding retrieval
- Add a cross-encoder reranker
- Improve interaction-specific retrieval
- Add additional authoritative medical sources
- Add evaluation datasets and retrieval metrics
- Add automated regression tests
- Add source-level citations in final answers
- Add caching to avoid repeated SPL downloads
- Improve vector-database integration
- Add a web/API interface

---

## Data Sources

The current pipeline uses:

- DailyMed Structured Product Labels
- RxNorm / RxNav
- FDA labeling information

The system should preserve source provenance for retrieved evidence.

---

## Disclaimer

ClinRAG is an experimental software project for research and learning.

It is not a medical diagnostic or treatment system. Generated answers should be independently verified with authoritative medical sources and qualified healthcare professionals, especially for medication interactions, contraindications, pregnancy, dosage, or other high-risk situations.
