import os
import json
from mcp.server.fastmcp import FastMCP

mcp = FastMCP("pageindex", json_response=True)

from pageindex.page_index import page_index
from pageindex.page_index_md import md_to_tree


@mcp.tool()
def index_pdf(
    pdf_path: str,
    model: str = "gpt-4o-2024-11-20",
    toc_check_page_num: int = 20,
    max_page_num_each_node: int = 10,
    max_token_num_each_node: int = 20000,
    if_add_node_id: str = "yes",
    if_add_node_summary: str = "yes",
    if_add_node_text: str = "no",
    if_add_doc_description: str = "no",
) -> dict:
    """
    Index a PDF document to extract its table of contents and page structure.

    Args:
        pdf_path: Path to the PDF file
        model: OpenAI model to use (default: gpt-4o-2024-11-20)
        toc_check_page_num: Max pages to check for TOC (default: 20)
        max_page_num_each_node: Max pages per node (default: 10)
        max_token_num_each_node: Max tokens per node (default: 20000)
        if_add_node_id: Add node IDs (yes/no, default: yes)
         if_add_node_summary: Add node summaries (yes/no, default: yes)
         if_add_doc_description: Add document description (yes/no, default: no)
         if_add_node_text: Add node text content (yes/no, default: no)
    )
    """
    if not os.path.isfile(pdf_path):
        return {"error": f"File not found: {pdf_path}"}

    result = page_index(
        doc=pdf_path,
        model=model,
        toc_check_page_num=toc_check_page_num,
        max_page_num_each_node=max_page_num_each_node,
        max_token_num_each_node=max_token_num_each_node,
        if_add_node_id=if_add_node_id,
        if_add_node_summary=if_add_node_summary,
        if_add_node_text=if_add_node_text,
        if_add_doc_description=if_add_doc_description,
    )
    return result


@mcp.tool()
def index_markdown(
    md_path: str,
    if_thinning: bool = False,
    min_token_threshold: int = None,
    if_add_node_summary: str = "no",
    summary_token_threshold: int = 200,
    if_add_doc_description: str = "no",
    if_add_node_text: str = "no",
    if_add_node_id: str = "yes",
    model: str = "gpt-4o-2024-11-20",
) -> dict:
    """
    Index a Markdown file and extract its hierarchical structure.

    Args:
        md_path: Path to the Markdown file
        if_thinning: Enable tree thinning (yes/no)
        min_token_threshold: Minimum tokens per node for thinning
        if_add_node_summary: Add node summaries (yes/no)
        summary_token_threshold: Token threshold for summary generation
        if_add_doc_description: Add document description (yes/no)
        if_add_node_text: Add node text content (yes/no)
        if_add_node_id: Add node IDs (yes/no)
        model: OpenAI model to use

    Returns:
        Dictionary with the document structure
    """
    import asyncio

    if not os.path.isfile(md_path):
        return {"error": f"File not found: {md_path}"}

    result = asyncio.run(
        md_to_tree(
            md_path=md_path,
            if_thinning=if_thinning,
            min_node_token=min_token_threshold,
            if_add_node_summary=if_add_node_summary,
            summary_token_threshold=summary_token_threshold,
            model=model,
            if_add_doc_description=if_add_doc_description,
            if_add_node_text=if_add_node_text,
            if_add_node_id=if_add_node_id,
        )
    )
    return result


@mcp.resource("pdf://{pdf_path}")
def get_pdf_info(pdf_path: str) -> dict:
    """
    Get basic information about a PDF file without indexing it.

    Args:
        pdf_path: Path to the PDF file

    Returns:
        Dictionary with basic PDF info (pages, etc.)
    """
    import PyPDF2

    if not os.path.isfile(pdf_path):
        return {"error": f"File not found: {pdf_path}"}

    try:
        pdf_reader = PyPDF2.PdfReader(pdf_path)
        return {
            "pdf_path": pdf_path,
            "num_pages": len(pdf_reader.pages),
            "metadata": pdf_reader.metadata,
            "title": pdf_reader.metadata.get("/Title", "Unknown")
            if pdf_reader.metadata
            else "Unknown",
        }
    except Exception as e:
        return {"error": str(e)}


if __name__ == "__main__":
    import argparse
    import sys

    parser = argparse.ArgumentParser(description="MCP Server for pageindex")
    parser.add_argument(
        "--transport",
        choices=["http", "sse", "stdio"],
        default="stdio",
        help="Transport type: http, sse, or stdio (default: stdio)",
    )
    parser.add_argument(
        "--host",
        type=str,
        default="0.0.0.0",
        help="Host to bind to (default: 0.0.0.0)",
    )
    parser.add_argument(
        "--port",
        type=int,
        default=8000,
        help="Port to bind to (default: 8000)",
    )
    args = parser.parse_args()

    print(f"[pageindex] Starting MCP server...", file=sys.stderr)
    print(f"[pageindex] Transport: {args.transport}", file=sys.stderr)

    if args.transport == "stdio":
        print(f"[pageindex] Using stdio transport", file=sys.stderr)
        mcp.run(transport="stdio")
    elif args.transport == "http":
        print(f"[pageindex] HTTP server on {args.host}:{args.port}", file=sys.stderr)
        try:
            mcp.run(transport="streamable-http", host=args.host, port=args.port)
        except TypeError:
            try:
                mcp.run(transport="streamable-http", port=args.port)
            except TypeError:
                mcp.run(transport="streamable-http")
    elif args.transport == "sse":
        print(f"[pageindex] SSE server on {args.host}:{args.port}", file=sys.stderr)
        try:
            mcp.run(transport="sse", host=args.host, port=args.port)
        except TypeError:
            try:
                mcp.run(transport="sse", port=args.port)
            except TypeError:
                mcp.run(transport="sse")
