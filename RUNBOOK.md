# ClinRAG Run Order

## First-time setup

```powershell
python -m venv .venv_rag
.venv_rag\Scripts\Activate.ps1
pip install -r requirements.txt
ollama pull llama3.1:8b
```

## Normal pipeline

Run only:

```powershell
python main.py
```

`main.py` is the current entry point.

## Individual components

### Medicine correction

```powershell
python medicine_name_corrector.py
```

### SPL acquisition

```powershell
python drug_data_acquisition_spl.py
```

### Section selection

```powershell
python section_selector_spl.py
```

### Evidence extraction

```powershell
python evidence_extractor_spl.py
```

### Retriever

```powershell
python retriever.py
```

### Answer generator

```powershell
python answer_generator.py
```

## Legacy / development files

`past_versions/` contains previous implementations and is not part of the normal runtime pipeline.

`test1.ipynb` and `test_embedding.py` are development/testing artifacts.

`build_vector_database.py` is only needed when rebuilding the vector database workflow.
