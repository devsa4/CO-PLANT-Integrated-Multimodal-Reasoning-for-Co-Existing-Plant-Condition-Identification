# RAG Service

Retrieval Augmented Generation pipeline with metadata citations. Retrieval and vector storage run locally; the default GPT-OSS 120B language model is hosted by Groq and requires a Groq API key.


## CO-PLANT healthcard: prebuilt embeddings for integration

The Git-ready project includes the persistent Chroma database at
`RAG_PROJECT/chroma_db/`, collection `plantvillage_healthcards`. **An integrator
can use this prebuilt index without re-embedding the included documents.** Its
inventory and exact current totals are recorded in
`RAG_PROJECT/knowledge_base/full_pdf_index.json`.

> **Integration instruction: Do not re-embed the included knowledge base.**
> During CO-PLANT integration, point the RAG service to this committed
> `chroma_db/` directory and use the existing `plantvillage_healthcards`
> collection. The source PDF and curated-passage embeddings are already built.
> Run ingestion again only after adding or changing knowledge-base documents.

The default `RAGConfig` already points to the package's `chroma_db/` and
`plantvillage_healthcards` collection. Keep both settings unchanged when using
this index. Copy the complete `RAG_PROJECT/chroma_db/` directory when deploying
the service; the configured path is anchored to the package, not the current
working directory.

The prebuilt collection contains:

- The reviewed passages in `knowledge_base/manifest.json` (84 passages from 21
  source records).
- Full-PDF text and OCR embeddings for the 18 local PDFs: apple, cherry,
  citrus/orange, grape, maize/corn, peach, pepper/bell pepper, potato,
  raspberry, soybean, squash, strawberry, tomato, and soil-health documents.
- Source metadata on each chunk, including crop, organisation, source URL and
  physical PDF page. Chemical and pesticide passages in the PDFs are included.

At this index build the collection has **5,235 vectors**: 84 curated passages
plus 5,151 full-PDF chunks. The 18 PDFs contain 1,229 pages. Tesseract was run
on all 48 pages with no text layer; it extracted and embedded usable text from
11, and 37 produced no usable OCR text (blank pages, illustrations or OCR
noise). Those pages are listed in `full_pdf_index.json` and are not searchable as text.

PDF paths embedded in that collection (relative to `knowledge_base/`):

```text
apple/niphm_ipm_apple.pdf
cherry/niphm_ipm_cherry.pdf
citrus/niphm_ipm_citrus.pdf
grape/niphm_ipm_grapes.pdf
maize/kstate_gray_leaf_spot_corn.pdf
maize/niphm_ipm_maize.pdf
peach/niphm_ipm_peach.pdf
pepper/niphm_ipm_chillies_capsicum.pdf
potato/niphm_ipm_potato.pdf
raspberry/niphm_ipm_raspberry.pdf
soil/government_soil_health_card_faq.pdf
soil/soil_health_card_soil_sampling_testing_manual_2023.pdf
soil/tnau_soil_science_simplified_6th_ed.pdf
soybean/ppqs_ipm_soybean.pdf
squash/icar_summer_squash_powdery_mildew.pdf
strawberry/niphm_ipm_strawberry.pdf
tomato/niphm_ipm_tomato.pdf
tomato/tnau_ipm_schedule_vegetables.pdf
```

The source PDFs are included under `knowledge_base/`, with their catalog in
`source_catalog.json`. `full_pdf_index.json` lists each PDF, its page and chunk
counts, pages processed by OCR, and any pages Tesseract could not read. The
ChromaDB version is pinned in `requirements.txt` to match the prebuilt store.

For normal integration, install the requirements and use the prebuilt
`chroma_db`; do not run the ingestion commands. Query-time search still needs
the BGE embedding-model weights locally (about 90 MB) if they are not already
cached. This is separate from the GPT-OSS language model, which is called through
Groq's cloud API and is not downloaded. Tesseract 5 with English `eng` data is
needed only to rebuild the index after changing PDFs. On Windows, set
`TESSERACT_CMD` if `tesseract.exe` is not at the default path.

Set `GROQ_API_KEY` in the environment of the process that runs the RAG service.
For a local PowerShell session, set it before starting the app:

```powershell
$env:GROQ_API_KEY = "<your Groq API key>"
```

For app integration, configure the replacement key as a server-side environment
secret. The integrator can reuse this key; no additional key needs to be
generated. Enter it directly in the hosting platform's secret settings or share
it through a secure channel. Do not post it in chat, put it in frontend code, or
commit it to the repository.

Rebuild only after changing curated passages or local PDFs, from the workspace
root:

```powershell
RAG_PROJECT\.venv\Scripts\python.exe -m RAG_PROJECT.healthcard.ingest_knowledge_base
RAG_PROJECT\.venv\Scripts\python.exe -m RAG_PROJECT.healthcard.ingest_full_pdfs
```


---

## Current model input and healthcard output

The image and soil classifiers send one JSON report to the healthcard builder.
The `/report` endpoint accepts classifier results, not an image; this repository
does not run image or soil inference itself. The integrating app must send the
classifier's JSON output. The request contract is validated by
`healthcard/schema.py`; unknown fields are rejected so backend/model contract
changes are visible.

### Request JSON

Required: `report_id`, `crop`, and `visual.predictions` with at least one
prediction. Each prediction has a non-empty `disease` label and `confidence`
from 0 to 1. When multiple predictions are supplied, the highest-confidence
prediction is used. Crop and disease aliases are normalized using
`healthcard/label_mapping.json`; an unknown label is accepted but may have no
matching knowledge-base guidance.

`soil` is optional. When provided, include `fertility_class` and a `parameters`
array. Each parameter has `name`, numeric `value`, optional `unit` (defaults to
an empty string), and one of the exact lowercase statuses `low`, `marginal`,
`adequate`, `high`, `alkaline`, `acidic`, `neutral`, or `unassessed`. The
CO-PLANT integration uses `unassessed` for measurements whose lab method or
interpretive status is not established; the healthcard does not treat these as
limitations or use them to generate deficiency actions.

```json
{
  "report_id": "r_001",
  "crop": "tomato",
  "visual": {
    "predictions": [
      {"disease": "Tomato___Early_blight", "confidence": 0.91},
      {"disease": "Tomato___Septoria_leaf_spot", "confidence": 0.05}
    ]
  },
  "soil": {
    "fertility_class": "fertile",
    "parameters": [
      {"name": "nitrogen", "value": 180, "unit": "kg/ha", "status": "low"},
      {"name": "pH", "value": 8.1, "unit": "", "status": "alkaline"}
    ]
  }
}
```

### Response JSON

The result follows `HealthcardOutput` in `healthcard/schema.py` and contains:
`report_id`, `date`, normalized `crop`, `status`, `diagnosis`, `assessment`,
`concerns`, `actions`, `soil_fertility_class`, `soil_results`, `follow_up`,
`sources`, `missing_guidance`, and optional `guidance_note`. `status` is
`looks_healthy`, `needs_attention`, or `retake_photo`. Diagnosis interpretation is `healthy`,
`suspected`, `possible`, or `photo_needed`. Defaults are controlled by
`CONFIDENCE_SUSPECTED=0.80` and `CONFIDENCE_POSSIBLE=0.50`: below 0.50 requests a
new photo; 0.50-0.79 is possible; 0.80 and above is suspected. The code selects
the diagnosis and soil concerns. Soil results do not establish disease
causation. `sources` lists up to three unique, highest-similarity passages
retrieved and supplied as evidence for generation, prioritizing coverage of
symptoms, disease management, and soil management; source organisation, year,
page and URL can be null when unknown.
Topics without returned guidance are listed in `missing_guidance`, and retrieval
or cloud-generation failures are logged by the service.
When the cloud model cannot return usable wording, the service uses only
actionable sentences from reviewed, topic-tagged RAG passages and sets
`guidance_note` so the frontend can label that fallback clearly. `guidance_note`
may be null when GPT-OSS generated the wording.

For each guidance task, the service first queries the local BGE/Chroma index
using the crop, disease or soil topic. It then sends the matching passage text
to Groq's `openai/gpt-oss-120b` with instructions to use only that retrieved
evidence and return farmer-facing actions. GPT-OSS does not query the local
vector index directly. Groq requests use hidden reasoning so the response
contains final answer text for the healthcard. When available, disease- and
topic-tagged reviewed passages take priority over untagged full-PDF chunks, so
generic high-similarity text does not displace disease-specific guidance.

Recommendations vary with the submitted crop, predicted disease and soil
results. Coverage is limited to the crops and topics supported by the indexed
sources listed above; it is not guaranteed for every plant or disease. If the
knowledge base has no relevant evidence, the card reports the topic in
`missing_guidance` instead of inventing advice. Add and review appropriate
sources before expecting recommendations for a new crop or disease.

```json
{
  "report_id": "r_001",
  "date": "2026-12-13",
  "crop": "tomato",
  "status": "needs_attention",
  "diagnosis": {
    "disease": "Early Blight",
    "confidence": 0.91,
    "interpretation": "suspected"
  },
  "assessment": {
    "disease": "Suspected Early Blight (model confidence 0.91).",
    "soil_limitations": ["nitrogen: low", "pH: alkaline"],
    "coexistence": "The reported soil results and leaf assessment are included together. These results do not establish that soil conditions caused the disease."
  },
  "concerns": [
    {"title": "Suspected Early Blight", "note": "The model returned confidence 0.91."},
    {"title": "Low nitrogen availability", "note": "The soil model reported 180 kg/ha"},
    {"title": "Alkaline soil conditions", "note": "The soil model reported 8.1"}
  ],
  "actions": {
    "disease_management": ["Remove lower leaves and infected crop debris."],
    "soil_nutrient_management": []
  },
  "soil_fertility_class": "fertile",
  "soil_results": [
    {"name": "nitrogen", "value": 180, "unit": "kg/ha", "status": "low"},
    {"name": "pH", "value": 8.1, "unit": "", "status": "alkaline"}
  ],
  "follow_up": "Monitor leaves for changes related to Early Blight. Record the date, affected plant area, and new photos in the plant journal.",
  "sources": [
    {
      "document": "Integrated Pest Management Schedule for Vegetables (Technical Bulletin No. 6)",
      "organisation": "National Horticulture Mission, Department of Agriculture & Cooperation, Government of India",
      "year": 2012,
      "page": 23,
      "url": "https://agritech.tnau.ac.in/horticulture/pdf/tech_bulletin/national/IPM-Schedule-for-vegetables.pdf",
      "passage": "Irregular leaf spots mostly appear from marginal portions of leaves. In many tomato cultivars, symptoms are V-shaped and progress towards the midrib. These lesions have prominent yellowing on their outer margin."
    }
  ],
  "missing_guidance": ["soil guidance: nitrogen low", "soil guidance: pH alkaline"]
}
```

### Current integration entry point

The input/output schemas, RAG retrieval, and healthcard builder are implemented.
The included Flask page is a **temporary developer/demo UI**: a developer can
paste or edit model-result JSON and manually click **Build Healthcard**. It is
not the farmer-facing UI and is not part of the intended production workflow.
Run it locally with:

```powershell
RAG_PROJECT\.venv\Scripts\python.exe -X utf8 -m RAG_PROJECT.webapp.app
```

Then open `http://127.0.0.1:5000` to try the manual form.

#### Intended automatic app integration

There should be **no farmer button or manual JSON step** in the integrated app:

1. The app's trained image/soil models finish inference and produce the report
   fields described in the request contract above.
2. The app backend automatically sends that JSON to the RAG service's
   `POST /report` endpoint.
3. RAG validates the report, searches the existing
   `plantvillage_healthcards` Chroma index (do not re-embed the PDFs), and uses
   Groq-hosted GPT-OSS 120B to phrase recommendations from the retrieved
   evidence.
4. The endpoint returns the generated healthcard JSON, including diagnosis,
   actions, up to three sources, and any `missing_guidance`.
5. The app backend associates the card with the model report/user and saves it
   in the app's persistence layer. The app's existing frontend then loads and
   displays the saved healthcard automatically.

The current Flask `POST /report` endpoint performs steps 2-4 and returns JSON;
it does **not** authenticate requests or persist API-generated cards. The
integrating app/backend must call it automatically and save the response in its
own database/storage. The Flask server is bound to `127.0.0.1` for local
development only; do not expose it directly as a production service.

##### Integration handoff checklist

- **Send model results, not images.** Convert the classifier output to the
  `HealthcardInput` shape above. Use a stable, unique `report_id`; pass the
  canonical crop/disease labels when possible. Unknown fields are rejected.
- **Include soil when available.** Soil statuses must be lowercase and one of
  `low`, `marginal`, `adequate`, `high`, `alkaline`, `acidic`, or `neutral`.
  If soil inference is absent, omit `soil`.
- **Keep the RAG assets together.** Deploy the full `RAG_PROJECT` package with
  its `chroma_db/` directory intact. The default database path is package-
  relative and the collection name is `plantvillage_healthcards`. Do not run
  either ingestion command for the prebuilt PDFs.
- **Prepare the local embedder.** The service needs the BGE embedding weights
  (about 90 MB) available in the server's Hugging Face cache. GPT-OSS itself is
  cloud-hosted and is not downloaded. The included Flask UI sets Hugging Face
  offline mode, so pre-cache BGE weights as part of server-image/environment
  setup before starting it on a new host.
- **Keep secrets server-side.** Set `GROQ_API_KEY` in the RAG service's runtime
  secret environment. Never put it in React/browser code, the report JSON, or
  source control. The model calls Groq; the app's backend calls the private RAG
  service.
- **Use an internal production service.** This repo includes a Flask development
  app and `POST /report`, but no production WSGI server or API authentication.
  Run it behind the integrating backend using an appropriate production WSGI
  server and private network/authentication. Browser-to-RAG calls are not the
  intended design.
- **Handle and save the result in the app backend.** Treat a non-2xx response
  as an error; on success, persist the complete healthcard JSON keyed to
  `report_id` (and the app's user/plant record). The API currently returns the
  card but does not save it to PostgreSQL, a file, or the app's database.
- **Allow for synchronous generation time.** `POST /report` performs retrieval
  and then makes separate sequential Groq requests for symptom wording,
  disease actions, and each soil limitation. Each Groq request has a 120-second
  timeout; configure app, proxy, and hosting timeouts for the total healthcard
  generation, or run the integration as a background job and let the app fetch
  the completed card.
- **Render and check status.** The app's own frontend should display the saved
  card. Respect `status`, `diagnosis`, `actions`, `sources`,
  `missing_guidance`, and `guidance_note`; don't treat a successful HTTP
  response as proof that every topic has advice.

Example backend call (adapt `saveHealthcard` to the app's database layer):

```javascript
async function createHealthcard(modelReport, userId, plantId) {
  const response = await fetch(`${process.env.RAG_SERVICE_URL}/report`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(modelReport),
  });

  if (!response.ok) {
    const detail = await response.text();
    throw new Error(`RAG service returned HTTP ${response.status}: ${detail}`);
  }

  const healthcard = await response.json();
  await saveHealthcard({
    reportId: healthcard.report_id,
    userId,
    plantId,
    healthcard,
  });
  return healthcard;
}
```

Local request example (start the Flask app first, and configure
`GROQ_API_KEY` in its environment):

```powershell
$report = Get-Content -Raw RAG_PROJECT\healthcard\sample_input.json
Invoke-RestMethod -Uri http://127.0.0.1:5000/report `
  -Method Post -ContentType "application/json" -Body $report
```

`POST /report` returns HTTP 200 with a healthcard, 400 for a non-JSON object,
or 422 when the JSON fails the input schema. If retrieval or cloud generation
cannot provide a topic, the card lists it in `missing_guidance`; service logs
include retrieval or LLM errors. Retrieved source passages remain in `sources`
even when the cloud LLM cannot produce wording.

The CLI remains available as
`python -m RAG_PROJECT.healthcard <input.json>` and writes
`healthcards/<report_id>.json` and a Markdown preview. The API can also be called
inside Python without an HTTP request:

```python
from RAG_PROJECT.pipeline import RAGPipeline
from RAG_PROJECT.healthcard import HealthcardBuilder

rag = RAGPipeline()  # construct once when the API process starts
builder = HealthcardBuilder(rag)

card_json = builder.build(request_json)
```

## Architecture

```
Input docs (PDF · TXT · MD · DOCX · HTML)
      │
      ▼
  DocumentLoader          — pdfplumber (primary), PyMuPDF (fallback)
      │ RawPage list (page_number, text, char_offset)
      ▼
  RecursiveChunker         — paragraph → sentence → word split, 128-char overlap
      │ TextChunk list (text + full ChunkMetadata)
      ▼
  Embedder                 — BAAI/bge-small-en-v1.5, local, CPU/GPU
      │ float32 (N × 384) array
      ▼
  ChromaVectorStore        — cosine similarity, persistent to ./chroma_db/
      │
      │◄──── User query ──── Embedder ──── embed_query()
      │
      ▼
  Retriever                — Top-K search + MMR reranking (diversity)
      │ List[RetrievedChunk]  (text + metadata + similarity_score + rank)
      ▼
  MultimodalRetriever      — merges text/table/OCR results with CLIP image results
      │
      ├── PDFMultimodalExtractor — tables, OCR, embedded images, page snapshots
      └── ImageVectorStore       — CLIP embeddings for figures/images/pages
      ▼
  LLMClient                — Groq-hosted GPT-OSS 120B (default)
      │
      ▼
  RAGResponse              — answer + full source citations
```

---

## Setup

```bash
# 1. Clone / copy the rag_service package into your project
# 2. Install dependencies
pip install -r rag_service/requirements.txt

# 3. Set GROQ_API_KEY in the environment before running queries.
#    Groq hosts openai/gpt-oss-120b; no LLM download or Ollama process is needed.
```

For OCR, install the Tesseract application as well as the Python dependency:

```bash
# Windows: install Tesseract from UB Mannheim or the official project builds
# macOS:   brew install tesseract
# Linux:   sudo apt-get install tesseract-ocr
```

---

## Quick Start

### Python API

```python
from rag_service import RAGPipeline

rag = RAGPipeline()

# Ingest documents
rag.ingest("docs/employee_handbook.pdf")
rag.ingest("docs/product_manual.pdf")
rag.ingest_directory("./reports/", recursive=True)

# Query
response = rag.query("What is the annual leave entitlement?")

# Plain answer
print(response.answer)

# Answer with full metadata citations
print(response.format_with_metadata())

# JSON (for API responses)
import json
print(json.dumps(response.to_dict(), indent=2))
```

### CLI

```bash
# Ingest
python -m rag_service ingest docs/report.pdf
python -m rag_service ingest ./docs/ --recursive

# Query
python -m rag_service query "What is the refund policy?"
python -m rag_service query "Summarise Q3 results" --doc q3_report.pdf
python -m rag_service query "Key risks?" --json

# Manage
python -m rag_service list
python -m rag_service stats
python -m rag_service delete <doc_id>
```

---

## Metadata Schema

Every answer includes source citations. Each source contains:

| Field | Description |
|---|---|
| `doc_name` | Original filename, e.g. `annual_report_2024.pdf` |
| `doc_type` | File extension: `pdf`, `txt`, `docx`, etc. |
| `page_number` | 1-indexed page within the PDF |
| `page_total` | Total pages in the document |
| `start_line` | First line of the chunk within the page |
| `end_line` | Last line of the chunk within the page |
| `char_start` | Character offset from the start of the document |
| `char_end` | Character offset end |
| `section_heading` | Nearest detected heading above the chunk |
| `chunk_global_index` | Position of this chunk in the full document |
| `similarity_score` | Cosine similarity to the query [0–1] |
| `rank` | Retrieval rank (1 = most relevant) |
| `ingested_at` | UTC ISO timestamp of ingestion |
| `word_count` | Word count of the chunk |

### Example output

```
What is the overtime policy?

Based on the Employee Handbook, overtime is compensated at 1.5× the base
hourly rate for hours worked beyond 40 per week. Prior written approval from
a direct manager is required for all overtime. [Source: employee_handbook.pdf,
page 12]

────────────────────────────────────────────────────────────────
📚  Sources & References
────────────────────────────────────────────────────────────────

[1]  📄 employee_handbook.pdf  ·  p.12/48  ·  lines 4–19  ·  § Compensation Policy  ·  score=0.921
      └─ "Overtime Compensation: Employees required to work beyond 40 hours per week..."

[2]  📄 employee_handbook.pdf  ·  p.13/48  ·  lines 1–8  ·  § Compensation Policy  ·  score=0.874
      └─ "Approval Process: All overtime must be pre-approved in writing by..."

────────────────────────────────────────────────────────────────
🤖  Model       : ollama/gpt-oss:120b
🔢  Chunks used : 2
📂  Docs cited  : 1
⏱️   Retrieved   : 2024-09-15T10:42:11.234Z
```

---

## Configuration

```python
from rag_service.config import (
    RAGConfig, EmbeddingConfig, ChunkingConfig,
    VectorStoreConfig, LLMConfig, RetrievalConfig
)

config = RAGConfig(
    embedding=EmbeddingConfig(
        model_name="BAAI/bge-small-en-v1.5",  # or "all-MiniLM-L6-v2"
        device="cpu",                          # "cuda" if GPU available
    ),
    chunking=ChunkingConfig(
        chunk_size=512,      # characters per chunk
        chunk_overlap=128,   # overlap between chunks
    ),
    vector_store=VectorStoreConfig(
        persist_dir="./chroma_db",
        collection_name="my_documents",
    ),
    llm=LLMConfig(
        provider="groq",
        groq_model="openai/gpt-oss-120b",
        temperature=0.1,
    ),
    retrieval=RetrievalConfig(
        top_k=5,               # chunks returned to LLM
        use_mmr=True,          # diversity reranking
        mmr_lambda=0.7,        # 1.0=pure relevance, 0.0=pure diversity
        score_threshold=0.25,  # minimum similarity to include
    ),
)

rag = RAGPipeline(config=config)
```

---

## Hosted LLM Provider

| Provider | Setup | Notes |
|---|---|---|
| **Groq** | Set `GROQ_API_KEY` | Hosted `openai/gpt-oss-120b`; no LLM download. API usage may incur charges. |

The default model is `openai/gpt-oss-120b`. Change it in `config.py` or pass
`--model <model-id>` to the CLI. Ollama remains an optional local provider.

For direct image input to Ollama, use a vision-capable local model such as
`llava` or `minicpm-v`. Text-only models still receive image captions, nearby
text, OCR text, table text, and exact image file paths.

---

## Multimodal PDF Support

During PDF ingestion the pipeline now indexes:

- normal PDF text using the existing chunker
- OCR text from scanned/low-text pages
- structured tables as Markdown rows/columns
- embedded raster images with captions and nearby text
- full-page visual snapshots so vector diagrams, charts, flowcharts, math figures, screenshots, and mixed layouts are not ignored
- CLIP embeddings for all extracted images/page snapshots

Extracted images are saved under:

```text
./extracted_images/<doc_id>/
```

Example multimodal queries:

```bash
python -m rag_service query "What is the accuracy in Table 3?"
python -m rag_service query "Explain Figure 5"
python -m rag_service query "Show me the architecture diagram."
python -m rag_service query "What does the flowchart explain?"
python -m rag_service query "What values are shown in Table 2?"
```

Example terminal output:

```text
Answer:
Figure 5 shows the document processing pipeline. It begins with PDF ingestion,
then extracts text, tables, OCR, and page images before storing text/table chunks
and image vectors for retrieval.

Referenced Images:
- page_image_012 (Page 12): C:\...\extracted_images\<doc_id>\page_012_page_image_012.png - Figure 5: Architecture

Referenced Tables:
- table_003 (Page 8) - Table 3: Accuracy Results

Source Pages:
8, 12
```

---

## Supported File Types

| Extension | Parser | Notes |
|---|---|---|
| `.pdf` | pdfplumber → PyMuPDF | Page numbers, line positions |
| `.txt` | built-in | Split into pseudo-pages |
| `.md` | built-in | Markdown headings detected |
| `.docx` | python-docx | Paragraph-level splitting |
| `.html` | BeautifulSoup4 | Scripts/nav stripped |
| `.csv` | built-in | Treated as plain text |

---

## Project Structure

```
rag_service/
├── config.py                  # All configuration dataclasses
├── pipeline.py                # RAGPipeline — main entry point
├── main.py                    # CLI
├── ingestion/
│   ├── document_loader.py     # Multi-format document loading
│   ├── chunker.py             # Recursive text splitting + heading detection
│   ├── multimodal.py          # PDF tables, images, OCR, page snapshots
│   └── metadata.py            # ChunkMetadata, RetrievedChunk, RAGResponse
├── embedding/
│   └── embedder.py            # sentence-transformers wrapper
│   └── image_embedder.py      # CLIP image/text-to-image embeddings
├── storage/
│   └── vector_store.py        # ChromaDB wrapper
│   └── image_vector_store.py  # ChromaDB wrapper for image embeddings
├── retrieval/
│   └── retriever.py           # Semantic search + MMR reranking
│   └── multimodal_retriever.py # Combined text/table/OCR/image retrieval
├── generation/
│   └── llm_client.py          # Groq GPT-OSS 120B; optional OpenRouter/Ollama
└── requirements.txt
```

