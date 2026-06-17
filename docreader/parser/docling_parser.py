"""Parser engine backed by Docling."""

from __future__ import annotations

import logging
import os
import tempfile
from typing import Tuple

from docreader.config import CONFIG
from docreader.models.document import Document
from docreader.parser.base_parser import BaseParser
from docreader.parser.chain_parser import PipelineParser
from docreader.parser.concurrency import parser_worker_limit
from docreader.parser.markdown_parser import MarkdownParser

logger = logging.getLogger(__name__)


def docling_available(_) -> Tuple[bool, str]:
    """Registry / ListEngines availability probe."""
    try:
        import docling  # noqa: F401
    except ImportError as e:
        return False, f"docling is not installed: {e}"
    return True, ""


def _export_docling_markdown(doc) -> str:
    """Export DoclingDocument to markdown, embedding images when supported."""
    try:
        from docling_core.types.doc import ImageRefMode

        return doc.export_to_markdown(image_mode=ImageRefMode.EMBEDDED)
    except (ImportError, TypeError):
        return doc.export_to_markdown()


class StdDoclingParser(BaseParser):
    """Convert supported document formats to markdown with Docling."""

    def parse_into_text(self, content: bytes) -> Document:
        from docling.datamodel.base_models import InputFormat
        from docling.datamodel.pipeline_options import PdfPipelineOptions
        from docling.document_converter import DocumentConverter, PdfFormatOption

        suffix = self.file_type or os.path.splitext(self.file_name)[1].lstrip(".")
        if suffix and not suffix.startswith("."):
            suffix = f".{suffix}"
        if not suffix:
            suffix = ".bin"

        with parser_worker_limit("docling", CONFIG.docling_max_workers):
            with tempfile.NamedTemporaryFile(suffix=suffix, delete=False) as tmp:
                tmp.write(content)
                tmp_path = tmp.name
            try:
                if self.file_type == "pdf":
                    pipeline_options = PdfPipelineOptions(
                        generate_picture_images=True,
                    )
                    converter = DocumentConverter(
                        format_options={
                            InputFormat.PDF: PdfFormatOption(
                                pipeline_options=pipeline_options,
                            )
                        }
                    )
                else:
                    converter = DocumentConverter()
                result = converter.convert(tmp_path)
                text = _export_docling_markdown(result.document)
            finally:
                try:
                    os.remove(tmp_path)
                except OSError:
                    logger.warning("Failed to remove Docling temp file: %s", tmp_path)

        return Document(
            content=text,
            metadata={"parser_engine": "docling"},
        )


class DoclingParser(PipelineParser):
    _parser_cls = (StdDoclingParser, MarkdownParser)
