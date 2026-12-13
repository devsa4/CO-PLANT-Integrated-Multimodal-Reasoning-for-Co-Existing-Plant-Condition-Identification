"""
main.py — Command-line interface for the RAG service.

Usage
-----
# Ingest a single file
python -m rag_service ingest path/to/doc.pdf

# Ingest a whole directory
python -m rag_service ingest ./docs/ --recursive

# Ask a question
python -m rag_service query "What is the refund policy?"

# Ask and get JSON output (for API integration)
python -m rag_service query "Summarise section 3" --json

# Ask with document filter
python -m rag_service query "What is the budget?" --doc annual_report.pdf

# List ingested documents
python -m rag_service list

# Show store statistics
python -m rag_service stats

# Delete a document by its doc_id (shown in list)
python -m rag_service delete <doc_id>

# Re-ingest (update) an existing document
python -m rag_service ingest path/to/updated.pdf --force
"""
import argparse
import json
import os
import sys
from pathlib import Path

from .config import LLMConfig, RAGConfig
from .pipeline import RAGPipeline


def _display_tables(response) -> None:
    """
    Print table chunks from a RAGResponse with their Markdown rendered inline.
    Called after the main answer so the user sees the raw table data clearly.
    """
    table_chunks = [
        c for c in response.sources
        if c.metadata.content_type == "table"
    ]
    if not table_chunks:
        return

    sep = "─" * 64
    print(f"\n{sep}")
    print("📊   Referenced Tables")
    print(sep)

    for chunk in table_chunks:
        m       = chunk.metadata
        caption = m.section_heading or f"Table on page {m.page_number}"
        print(f"\n  [{chunk.rank}]  {caption}")
        print(f"       Page  : {m.page_number}  |  Score : {chunk.similarity_score:.3f}")
        print(f"       Doc   : {m.doc_name}")
        # Print the markdown table lines indented for readability
        print()
        for line in chunk.text.splitlines():
            print(f"       {line}")


def _display_figures(response) -> None:
    """
    Print figure chunks from a RAGResponse and open their images.
    Called after printing the main answer.
    """
    figure_chunks = [
        c for c in response.sources
        if c.metadata.content_type == "figure" and c.metadata.image_path
    ]
    if not figure_chunks:
        return

    sep = "─" * 64
    print(f"\n{sep}")
    print("🖼   Referenced Images")
    print(sep)

    for chunk in figure_chunks:
        m    = chunk.metadata
        name = Path(m.image_path).name
        caption = m.section_heading or "(no caption detected)"
        print(f"\n  [{chunk.rank}]  {name}")
        print(f"       Page    : {m.page_number}")
        print(f"       Caption : {caption}")
        print(f"       Score   : {chunk.similarity_score:.3f}")
        print(f"       Path    : {m.image_path}")

        # Open in default image viewer (Windows: os.startfile, others: xdg-open)
        try:
            if sys.platform == "win32":
                os.startfile(m.image_path)      # type: ignore[attr-defined]
            elif sys.platform == "darwin":
                os.system(f"open '{m.image_path}'")
            else:
                os.system(f"xdg-open '{m.image_path}' &")
            print(f"       [Opening in image viewer…]")
        except Exception:
            pass   # silently skip if viewer not available


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="python -m rag_service",
        description="RAG Service — Retrieval Augmented Generation with metadata citations",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=__doc__,
    )

    sub = parser.add_subparsers(dest="cmd", metavar="COMMAND")

    # ── ingest ────────────────────────────────────────────────────────────
    p_ingest = sub.add_parser("ingest", help="Ingest one file or a directory")
    p_ingest.add_argument("path", help="File or directory to ingest")
    p_ingest.add_argument("-r", "--recursive", action="store_true",
                          help="Recurse into subdirectories")
    p_ingest.add_argument("--force", action="store_true",
                          help="Re-index even if the document is already stored")

    # ── query ─────────────────────────────────────────────────────────────
    p_query = sub.add_parser("query", help="Ask a question")
    p_query.add_argument("question", help="Question to ask")
    p_query.add_argument("-k", "--top-k", type=int, default=None,
                         help="Number of chunks to retrieve (default: from config)")
    p_query.add_argument("--doc", default=None,
                         help="Restrict retrieval to this document filename")
    p_query.add_argument("--json", dest="as_json", action="store_true",
                         help="Print full JSON response (useful for API integration)")
    p_query.add_argument("--provider", choices=["groq", "openrouter", "ollama"], default=None,
                         help="Override LLM provider")
    p_query.add_argument("--model", default=None,
                         help="Override LLM model name")

    # ── list ──────────────────────────────────────────────────────────────
    sub.add_parser("list", help="List all ingested documents")

    # ── stats ─────────────────────────────────────────────────────────────
    sub.add_parser("stats", help="Show vector store statistics")

    # ── delete ────────────────────────────────────────────────────────────
    p_del = sub.add_parser("delete", help="Delete a document from the index")
    p_del.add_argument("doc_id", help="doc_id as shown by 'list'")

    return parser


def main(argv=None):
    parser = build_parser()
    args   = parser.parse_args(argv)

    if not args.cmd:
        parser.print_help()
        sys.exit(0)

    # ── Config overrides ──────────────────────────────────────────────────
    cfg = RAGConfig()
    if args.cmd == "query":
        if args.provider:
            cfg.llm.provider = args.provider
        if args.model:
            if cfg.llm.provider == "groq":
                cfg.llm.groq_model = args.model
            elif cfg.llm.provider == "openrouter":
                cfg.llm.openrouter_model = args.model
            else:
                cfg.llm.ollama_model = args.model

    rag = RAGPipeline(config=cfg)

    # ── Dispatch ──────────────────────────────────────────────────────────
    if args.cmd == "ingest":
        import os
        path = args.path
        if os.path.isdir(path):
            results = rag.ingest_directory(
                path,
                recursive      = args.recursive,
                force_reingest = args.force,
            )
            print("\n" + "─" * 50)
            for r in results:
                print(json.dumps(r))
        else:
            result = rag.ingest(path, force_reingest=args.force)
            print(json.dumps(result, indent=2))

    elif args.cmd == "query":
        response = rag.query(
            args.question,
            top_k           = args.top_k,
            filter_doc_name = args.doc,
        )
        if args.as_json:
            print(json.dumps(response.to_dict(), indent=2, ensure_ascii=False))
        else:
            print("\n" + response.format_with_metadata())
            _display_tables(response)
            _display_figures(response)

    elif args.cmd == "list":
        docs = rag.list_documents()
        if not docs:
            print("No documents ingested yet.")
        else:
            print(f"{'DOC_ID':<18}  {'TYPE':<5}  {'INGESTED':<12}  NAME")
            print("─" * 70)
            for d in docs:
                print(
                    f"{d['doc_id']:<18}  "
                    f"{d['doc_type']:<5}  "
                    f"{d['ingested_at'][:10]:<12}  "
                    f"{d['doc_name']}"
                )

    elif args.cmd == "stats":
        s = rag.stats()
        print(json.dumps(
            {k: v for k, v in s.items() if k != "documents"},
            indent=2,
        ))
        print(f"\n{s['total_documents']} documents  |  {s['total_chunks']} total chunks")

    elif args.cmd == "delete":
        n = rag.delete_document(args.doc_id)
        print(f"Deleted {n} chunks for doc_id='{args.doc_id}'.")


if __name__ == "__main__":
    main()
