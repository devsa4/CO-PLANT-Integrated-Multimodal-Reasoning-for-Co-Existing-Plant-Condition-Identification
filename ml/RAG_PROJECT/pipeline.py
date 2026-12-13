"""
pipeline.py — RAGPipeline: the single entry point for the entire system.

Ingestion flow:
  load(file) → [RawPage] → chunk() → [TextChunk] → embed() → store in ChromaDB

Query flow:
  question → embed_query() → search ChromaDB → MMR rerank → build prompt
           → LLM → RAGResponse (answer + full metadata citations)
"""
from __future__ import annotations

import time
from pathlib import Path
from typing import Any, Dict, List, Optional

from .config import RAGConfig
from .embedding.embedder import Embedder
from .generation.llm_client import LLMClient
from .ingestion.chunker import RecursiveChunker, TextChunk
from .ingestion.document_loader import SUPPORTED_EXTENSIONS, DocumentLoader
from .ingestion.image_extractor import ImageExtractor
from .ingestion.table_extractor import TableExtractor
from .ingestion.metadata import ChunkMetadata, RAGResponse
from .retrieval.retriever import Retriever
from .storage.vector_store import ChromaVectorStore


class RAGPipeline:
    """
    Orchestrates all RAG components.

    Quick start
    -----------
    rag = RAGPipeline()
    rag.ingest("company_policy.pdf")
    response = rag.query("What is the vacation policy?")
    print(response.format_with_metadata())
    """

    def __init__(self, config: Optional[RAGConfig] = None):
        self.config = config or RAGConfig()
        print("Initialising RAG Pipeline: ")

        self.loader      = DocumentLoader()
        self.chunker     = RecursiveChunker(self.config.chunking)
        self.embedder    = Embedder(self.config.embedding)
        self.vector_store= ChromaVectorStore(self.config.vector_store)
        self.retriever   = Retriever(self.vector_store, self.embedder, self.config.retrieval)
        self.llm         = LLMClient(self.config.llm)

    # ═══════════════════════════════════════════════════════════════════════
    # INGESTION
    # ═══════════════════════════════════════════════════════════════════════

    def ingest(
        self,
        file_path: str,
        force_reingest: bool = False,
    ) -> Dict[str, Any]:
        """
        Ingest one document.

        Parameters
        ----------
        file_path      : path to the document
        force_reingest : if True, delete existing chunks and re-index

        Returns
        -------
        dict with status, doc_name, pages, chunks, elapsed_s
        """
        t0   = time.perf_counter()
        name = Path(file_path).name
        print(f"\n Ingesting '{name}'…")

        # ── 1. Load ────────────────────────────────────────────────────────
        pages, doc_info = self.loader.load(file_path)
        print(f"  ↳ {len(pages)} page(s) extracted")

        # ── 2. Dedup check ─────────────────────────────────────────────────
        if not force_reingest and self.vector_store.document_exists(doc_info["doc_id"]):
            print(f"  ↳ Already indexed — skipping  (pass force_reingest=True to override)")
            return {"status": "skipped", "doc_name": name, "doc_id": doc_info["doc_id"]}

        # ── 3. Delete old version if re-ingesting ──────────────────────────
        if force_reingest:
            removed = self.vector_store.delete_document(doc_info["doc_id"])
            if removed:
                print(f"  ↳ Removed {removed} old chunks")

        # ── 4. Chunk ───────────────────────────────────────────────────────
        chunks = self.chunker.chunk_pages(pages, doc_info)
        print(f"  ↳ {len(chunks)} chunks created")

        if not chunks:
            return {"status": "empty", "doc_name": name}

        # ── 5. Embed ───────────────────────────────────────────────────────
        texts      = [c.text for c in chunks]
        embeddings = self.embedder.embed_documents(texts)

        # ── 6. Store text chunks ───────────────────────────────────────────
        added = self.vector_store.add_chunks(chunks, embeddings)
        print(f"  ↳ ✅ {added} text chunks stored")

        # ── 7. Image + table extraction (PDFs only) ───────────────────────
        added_imgs = 0
        added_tbls = 0
        if doc_info["doc_type"] == "pdf":
            added_imgs = self._ingest_images(file_path, doc_info)
            added_tbls = self._ingest_tables(file_path, doc_info)

        elapsed = round(time.perf_counter() - t0, 2)
        print(f"  ↳ ✅ Done  [{elapsed}s]")

        return {
            "status":       "ingested",
            "doc_name":     name,
            "doc_id":       doc_info["doc_id"],
            "pages":        len(pages),
            "chunks":       added,
            "image_chunks": added_imgs,
            "table_chunks": added_tbls,
            "elapsed_s":    elapsed,
        }

    def _ingest_images(self, pdf_path: str, doc_info: dict) -> int:
        """
        Extract images from a PDF, create a searchable TextChunk per image,
        embed them, and store them in ChromaDB alongside text chunks.

        The chunk text is:
            [FIGURE] <caption>
            <surrounding page text context>

        Returns the number of image chunks stored (0 if no images found).
        """
        figures_dir = self.config.vector_store.figures_dir
        extractor   = ImageExtractor(output_dir=figures_dir)

        try:
            images = extractor.extract(pdf_path, doc_info)
        except Exception as exc:
            print(f"  ↳ ⚠️  Image extraction failed: {exc}")
            return 0

        if not images:
            return 0

        print(f"  ↳ 🖼  {len(images)} image(s) found — building figure chunks…")

        # Build one TextChunk per extracted image
        base_global = self.vector_store.count()  # offset so IDs don't collide
        img_chunks: List[TextChunk] = []

        for i, img in enumerate(images):
            # Text that gets embedded — caption + context makes it semantically searchable
            if img.caption:
                chunk_text = f"[FIGURE] {img.caption}\n{img.context_text}"
            else:
                chunk_text = f"[FIGURE] Image on page {img.page_number}\n{img.context_text}"

            meta = ChunkMetadata(
                doc_id             = img.doc_id,
                doc_name           = img.doc_name,
                doc_path           = doc_info["doc_path"],
                doc_type           = doc_info["doc_type"],
                page_number        = img.page_number,
                page_total         = doc_info.get("total_pages", 0),
                chunk_index        = img.img_index,
                chunk_global_index = base_global + i,
                content_type       = "figure",
                image_id           = img.image_id,
                image_path         = img.image_path,
                file_path          = img.image_path,
                caption            = img.caption,
                section_heading    = img.caption[:80] if img.caption else "",
                chunk_size         = len(chunk_text),
                word_count         = len(chunk_text.split()),
            )
            img_chunks.append(TextChunk(text=chunk_text, metadata=meta))

        # Embed and store
        texts      = [c.text for c in img_chunks]
        embeddings = self.embedder.embed_documents(texts)
        added      = self.vector_store.add_chunks(img_chunks, embeddings)
        print(f"  ↳ 🖼  {added} figure chunks stored  →  {figures_dir}")
        return added

    def _ingest_tables(self, pdf_path: str, doc_info: dict) -> int:
        """
        Extract tables from a PDF, convert each to Markdown, create a
        searchable TextChunk per table, and store in ChromaDB.

        Chunk text format:
            [TABLE] <caption or "Table on page N">

            | col1 | col2 |
            |------|------|
            | ...  | ...  |

        Returns the number of table chunks stored (0 if no tables found).
        """
        extractor = TableExtractor()

        try:
            tables = extractor.extract(pdf_path, doc_info)
        except Exception as exc:
            print(f"  ↳ ⚠️  Table extraction failed: {exc}")
            return 0

        if not tables:
            return 0

        print(f"  ↳ 📊 {len(tables)} table(s) found — building table chunks…")

        base_global = self.vector_store.count()
        tbl_chunks: List[TextChunk] = []

        for i, tbl in enumerate(tables):
            header = tbl.caption if tbl.caption else f"Table on page {tbl.page_number}"
            # Chunk text: labelled header + markdown table + surrounding context
            chunk_text = (
                f"[TABLE] {header}\n\n"
                f"{tbl.markdown}\n\n"
                f"{tbl.context_text}"
            ).strip()

            meta = ChunkMetadata(
                doc_id             = tbl.doc_id,
                doc_name           = tbl.doc_name,
                doc_path           = doc_info["doc_path"],
                doc_type           = doc_info["doc_type"],
                page_number        = tbl.page_number,
                page_total         = doc_info.get("total_pages", 0),
                chunk_index        = tbl.table_index,
                chunk_global_index = base_global + i,
                content_type       = "table",
                table_id           = tbl.table_id,
                caption            = tbl.caption,
                section_heading    = header[:80],
                chunk_size         = len(chunk_text),
                word_count         = len(chunk_text.split()),
            )
            tbl_chunks.append(TextChunk(text=chunk_text, metadata=meta))

        texts      = [c.text for c in tbl_chunks]
        embeddings = self.embedder.embed_documents(texts)
        added      = self.vector_store.add_chunks(tbl_chunks, embeddings)
        print(f"  ↳ 📊 {added} table chunks stored")
        return added

    def ingest_directory(
        self,
        dir_path: str,
        recursive: bool = False,
        force_reingest: bool = False,
    ) -> List[Dict[str, Any]]:
        """Ingest every supported file in a directory."""
        root    = Path(dir_path)
        pattern = "**/*" if recursive else "*"
        results = []

        for fp in sorted(root.glob(pattern)):
            if fp.is_file() and fp.suffix.lower() in SUPPORTED_EXTENSIONS:
                try:
                    results.append(self.ingest(str(fp), force_reingest=force_reingest))
                except Exception as exc:
                    results.append({"status": "error", "file": str(fp), "error": str(exc)})

        return results

    # ═══════════════════════════════════════════════════════════════════════
    # QUERYING
    # ═══════════════════════════════════════════════════════════════════════

    def query(
        self,
        question: str,
        top_k: Optional[int] = None,
        filter_doc_name: Optional[str] = None,
    ) -> RAGResponse:
        """
        Run a full RAG query.

        Parameters
        ----------
        question        : natural-language question
        top_k           : override config.retrieval.top_k
        filter_doc_name : restrict retrieval to one document by filename

        Returns
        -------
        RAGResponse — call .format_with_metadata() or .to_dict() on the result
        """
        print(f"\n Query: {question[:90]}{'…' if len(question)>90 else ''}")
        t0 = time.perf_counter()

        # ── 1. Retrieve ────────────────────────────────────────────────────
        chunks = self.retriever.retrieve(
            query           = question,
            top_k           = top_k,
            filter_doc_name = filter_doc_name,
        )

        if not chunks:
            print("  ↳  No relevant chunks found above the score threshold.")
            return RAGResponse(
                answer     = (
                    "I could not find relevant information in the indexed documents "
                    "to answer your question. Please check that the relevant documents "
                    "are ingested, or try rephrasing your question."
                ),
                sources    = [],
                query      = question,
                model_used = self.llm.model_name,
            )

        unique_docs = len(set(c.metadata.doc_name for c in chunks))
        print(f"  ↳ {len(chunks)} chunks from {unique_docs} document(s)")
        for c in chunks:
            print(f"     [{c.rank}] {c.metadata.doc_name}  p.{c.metadata.page_number}  score={c.similarity_score}")

        # ── 2. Generate ────────────────────────────────────────────────────
        answer  = self.llm.generate(question, chunks)
        elapsed = round(time.perf_counter() - t0, 2)
        print(f"  ↳ ✅ Answer ready  [{elapsed}s]")

        return RAGResponse(
            answer     = answer,
            sources    = chunks,
            query      = question,
            model_used = self.llm.model_name,
        )

    # ═══════════════════════════════════════════════════════════════════════
    # UTILITIES
    # ═══════════════════════════════════════════════════════════════════════

    def stats(self) -> Dict[str, Any]:
        docs = self.vector_store.list_documents()
        return {
            "total_chunks":    self.vector_store.count(),
            "total_documents": len(docs),
            "embedding_model": self.config.embedding.model_name,
            "llm":             self.llm.model_name,
            "vector_store":    self.config.vector_store.persist_dir,
            "documents":       docs,
        }

    def list_documents(self) -> List[Dict[str, Any]]:
        return self.vector_store.list_documents()

    def delete_document(self, doc_id: str) -> int:
        n = self.vector_store.delete_document(doc_id)
        print(f"🗑️  Deleted {n} chunks for doc_id={doc_id}")
        return n