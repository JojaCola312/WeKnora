import os
import sys
import types
import unittest
from unittest import mock

from docreader.parser.docling_parser import (
    DoclingParser,
    StdDoclingParser,
    docling_available,
)


class FakeDoclingDocument:
    def export_to_markdown(self, image_mode=None):
        return (
            "# Docling\n\n"
            "![tiny](data:image/png;base64,iVBORw0KGgo=)\n"
        )


class FakeDocumentConverter:
    seen_kwargs = []
    seen_paths = []

    def __init__(self, **kwargs):
        self.__class__.seen_kwargs.append(kwargs)

    def convert(self, source):
        self.__class__.seen_paths.append(source)
        return types.SimpleNamespace(document=FakeDoclingDocument())


class DoclingParserTest(unittest.TestCase):
    def setUp(self):
        FakeDocumentConverter.seen_kwargs = []
        FakeDocumentConverter.seen_paths = []

    def test_docling_available_reports_missing_package(self):
        with mock.patch.dict(sys.modules, {"docling": None}):
            ok, msg = docling_available(None)
        self.assertFalse(ok)
        self.assertIn("docling is not installed", msg)

    def test_std_parser_converts_temp_file_to_markdown(self):
        converter_module = types.ModuleType("docling.document_converter")
        converter_module.DocumentConverter = FakeDocumentConverter
        converter_module.PdfFormatOption = lambda **kwargs: types.SimpleNamespace(
            **kwargs
        )

        docling_module = types.ModuleType("docling")
        base_models_module = types.ModuleType("docling.datamodel.base_models")
        base_models_module.InputFormat = types.SimpleNamespace(PDF="pdf")
        pipeline_options_module = types.ModuleType("docling.datamodel.pipeline_options")
        pipeline_options_module.PdfPipelineOptions = (
            lambda **kwargs: types.SimpleNamespace(**kwargs)
        )
        core_doc_module = types.ModuleType("docling_core.types.doc")
        core_doc_module.ImageRefMode = types.SimpleNamespace(EMBEDDED="embedded")

        modules = {
            "docling": docling_module,
            "docling.datamodel": types.ModuleType("docling.datamodel"),
            "docling.datamodel.base_models": base_models_module,
            "docling.datamodel.pipeline_options": pipeline_options_module,
            "docling.document_converter": converter_module,
            "docling_core": types.ModuleType("docling_core"),
            "docling_core.types": types.ModuleType("docling_core.types"),
            "docling_core.types.doc": core_doc_module,
        }
        with mock.patch.dict(sys.modules, modules):
            doc = StdDoclingParser(
                file_name="report.pdf",
                file_type="pdf",
            ).parse_into_text(b"%PDF fake")

        self.assertIn("# Docling", doc.content)
        self.assertEqual(doc.metadata["parser_engine"], "docling")
        self.assertEqual(len(FakeDocumentConverter.seen_paths), 1)
        self.assertTrue(FakeDocumentConverter.seen_paths[0].endswith(".pdf"))
        self.assertFalse(os.path.exists(FakeDocumentConverter.seen_paths[0]))
        self.assertIn("format_options", FakeDocumentConverter.seen_kwargs[0])
        pdf_option = FakeDocumentConverter.seen_kwargs[0]["format_options"]["pdf"]
        self.assertTrue(pdf_option.pipeline_options.generate_picture_images)

    def test_pipeline_extracts_embedded_images(self):
        converter_module = types.ModuleType("docling.document_converter")
        converter_module.DocumentConverter = FakeDocumentConverter
        converter_module.PdfFormatOption = lambda **kwargs: types.SimpleNamespace(
            **kwargs
        )
        base_models_module = types.ModuleType("docling.datamodel.base_models")
        base_models_module.InputFormat = types.SimpleNamespace(PDF="pdf")
        pipeline_options_module = types.ModuleType("docling.datamodel.pipeline_options")
        pipeline_options_module.PdfPipelineOptions = (
            lambda **kwargs: types.SimpleNamespace(**kwargs)
        )
        modules = {
            "docling": types.ModuleType("docling"),
            "docling.datamodel": types.ModuleType("docling.datamodel"),
            "docling.datamodel.base_models": base_models_module,
            "docling.datamodel.pipeline_options": pipeline_options_module,
            "docling.document_converter": converter_module,
        }
        with mock.patch.dict(sys.modules, modules):
            doc = DoclingParser(file_name="report.pdf", file_type="pdf").parse_into_text(
                b"%PDF fake"
            )

        self.assertIn("![tiny](images/", doc.content)
        self.assertEqual(len(doc.images), 1)
        self.assertEqual(doc.metadata["parser_engine"], "docling")


if __name__ == "__main__":
    unittest.main()
