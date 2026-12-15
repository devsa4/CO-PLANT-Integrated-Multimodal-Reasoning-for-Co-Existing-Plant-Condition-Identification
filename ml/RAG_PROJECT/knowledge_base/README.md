# CO-PLANT healthcard knowledge base

The local corpus combines reviewed passages in `manifest.json` with the full
extractable text of every PDF under this folder. Pages without a text layer are
OCR'd with Tesseract English before embedding. Full-PDF chunks keep crop,
source, physical PDF page and citation metadata. Chemical and pesticide content
appearing in those source documents is included. In the latest build, 5,151 PDF
chunks were created, including usable OCR text recognized from 11 pages; 37
pages had no usable text after OCR and are listed in `full_pdf_index.json`.

## Files

- `manifest.json` lists reviewed, curated passages.
- `source_catalog.json` records source titles, organisations, years, URLs and
  local document paths.
- `full_pdf_index.json` records the PDFs, extracted pages and chunks indexed.
  It also lists which pages were OCR'd and any pages still without recognized
  text.
- `plantvillage_coverage.json` tracks guidance for current PlantVillage labels.
- `future_crop_coverage.json` tracks guidance prepared for future crop labels.
- `soil/` contains government and TNAU soil-health materials.

## Rebuild the local vector index

From the `c plant` workspace folder in PowerShell:

```powershell
RAG_PROJECT\.venv\Scripts\python.exe -m RAG_PROJECT.healthcard.ingest_knowledge_base
RAG_PROJECT\.venv\Scripts\python.exe -m RAG_PROJECT.healthcard.ingest_full_pdfs
```

Both commands update their own records in the `plantvillage_healthcards`
collection and use the configured BGE embedding model; neither calls the LLM.
The prebuilt Chroma database is included in Git, so a clone can query without
re-embedding the source PDFs. Setup still needs the Python packages and BGE
model weights (about 90 MB) if they are not already cached.

### Embeddings already included

The committed `chroma_db/` directory is the prebuilt Chroma persistence store
for collection `plantvillage_healthcards`. It contains the reviewed passages
from `manifest.json` and the full-text/OCR chunks for every local PDF in this
knowledge base. The latest exact document, page, OCR and chunk totals are in
`full_pdf_index.json`; use that report as the corpus inventory. The project also
includes the source PDFs and source metadata, so an integrator does not have to
download or re-embed them to use the healthcard API. This store was built with
ChromaDB 1.5.9; `requirements.txt` pins that version for compatibility.

Query-time search still needs the BGE embedding model weights available locally
(downloaded once if they are not cached). Tesseract and its English language
data are needed only when rebuilding the PDF index; a normal clone using the
prebuilt `chroma_db/` does not OCR or re-embed documents.

## Interpretation limits

Soil status values come from the incoming soil model/report. TNAU rating bands
and Government PUSA mini-lab categories are source-specific and are not applied
as universal cutoffs. Crop- and region-specific recommendations should be
confirmed against the farmer's Soil Health Card or local agricultural adviser.
Soil conditions are not treated as the cause of a detected disease.

Diagnosis, soil limitations, concerns and citations are determined by code.
The LLM only words guidance using retrieved passages. Chemical names and doses
may be included only when a retrieved passage supports the exact advice and
qualifiers; the model must not extrapolate. Healthy classes are handled by code.
See the coverage files before treating this as complete crop-health guidance.

The curated manifest contains reviewed passages from 21 source records. Some
future crop labels need a separately trained model before they can be reported.
