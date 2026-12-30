# -*- coding: utf-8 -*-
# Part of Odoo. See LICENSE file for full copyright and licensing details.

from odoo.tests.common import TransactionCase
from odoo.tools import pdf
from odoo.modules.module import get_module_resource
import io


class TestPdf(TransactionCase):
    """ Tests on pdf. """

    def setUp(self):
        super().setUp()
        file_path = get_module_resource('base', 'tests', 'minimal.pdf')
        self.file = open(file_path, 'rb').read()
        self.minimal_reader_buffer = io.BytesIO(self.file)
        self.minimal_pdf_reader = pdf.OdooPdfFileReader(self.minimal_reader_buffer)

    def _written_attachments(self, writer):
        with io.BytesIO() as stream:
            writer.write(stream)
            stream.seek(0)
            return list(pdf.OdooPdfFileReader(stream).getAttachments())

    def test_pdfa_with_unsigned_synthetic_cfdi(self):
        # No signature, certificate, stamp, real identity or provider is used.
        cfdi = b"""<cfdi:Comprobante xmlns:cfdi="http://www.sat.gob.mx/cfd/4"
            Version="4.0" Moneda="MXN" SubTotal="1.00" Total="1.00">
            <cfdi:Emisor Rfc="AAA010101AAA" Nombre="EMISOR SINTETICO"/>
            <cfdi:Receptor Rfc="XAXX010101000" Nombre="RECEPTOR SINTETICO"/>
        </cfdi:Comprobante>"""
        xmp = b"""<x:xmpmeta xmlns:x="adobe:ns:meta/"
            xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#">
            <rdf:RDF><rdf:Description rdf:about=""
                xmlns:pdfaid="http://www.aiim.org/pdfa/ns/id/"
                pdfaid:part="3" pdfaid:conformance="B">
            </rdf:Description></rdf:RDF>
        </x:xmpmeta>"""
        source = pdf.PdfFileWriter()
        page = source.addBlankPage(72, 72)
        name = pdf.NameObject
        page[name("/Resources")] = pdf.DictionaryObject({name("/Font"): pdf.DictionaryObject()})
        source._root_object[name("/Outlines")] = source._addObject(
            pdf.DictionaryObject({name("/Type"): name("/Outlines"), name("/Count"): pdf.NumberObject(0)})
        )
        source_stream = io.BytesIO()
        source.write(source_stream)
        source_stream.seek(0)
        writer = pdf.OdooPdfFileWriter()
        writer.cloneReaderDocumentRoot(pdf.OdooPdfFileReader(source_stream))
        writer.convert_to_pdfa()
        writer.add_file_metadata(xmp)
        writer.addAttachment("fixture-cfdi.xml", cfdi, subtype="text/xml")
        archive = io.BytesIO()
        writer.write(archive)
        self.assertTrue(archive.getvalue().startswith(b"%PDF-1.7\n%"))
        archive.seek(0)
        reader = pdf.OdooPdfFileReader(archive)
        root = reader.trailer["/Root"]
        rgb_profile = root["/OutputIntents"][0].getObject()["/DestOutputProfile"].getObject()
        self.assertEqual(rgb_profile.getData()[36:40], b"acsp")
        associated = root["/AF"][0].getObject()
        self.assertEqual(associated["/AFRelationship"], "/Data")
        self.assertIn(b'pdfaid:part="3"', root["/Metadata"].getData())
        self.assertEqual(list(reader.getAttachments()), [("fixture-cfdi.xml", cfdi)])
        self.assertEqual(reader.getNumPages(), 1)

    def test_pdf_merger_without_bookmarks(self):
        merger = pdf.PdfFileMerger()
        merger.append(pdf.PdfFileReader(io.BytesIO(self.file)), import_bookmarks=False)
        merger.append(pdf.PdfFileReader(io.BytesIO(self.file)), import_bookmarks=False)
        with io.BytesIO() as stream:
            merger.write(stream)
            stream.seek(0)
            self.assertEqual(pdf.PdfFileReader(stream).getNumPages(), 2)

    def test_rotate_pdf(self):
        content = pdf.rotate_pdf(self.file)
        reader = pdf.PdfFileReader(io.BytesIO(content))
        self.assertEqual(reader.getPage(0).get('/Rotate'), 90)

    def test_odoo_pdf_file_reader(self):
        attachments = list(self.minimal_pdf_reader.getAttachments())
        self.assertEqual(len(attachments), 0)

        pdf_writer = pdf.PdfFileWriter()
        pdf_writer.cloneReaderDocumentRoot(self.minimal_pdf_reader)
        pdf_writer.addAttachment('test_attachment.txt', b'My awesome attachment')

        attachments = self._written_attachments(pdf_writer)
        self.assertEqual(len(attachments), 1)

    def test_odoo_pdf_file_writer(self):
        attachments = list(self.minimal_pdf_reader.getAttachments())
        self.assertEqual(len(attachments), 0)

        pdf_writer = pdf.OdooPdfFileWriter()
        pdf_writer.cloneReaderDocumentRoot(self.minimal_pdf_reader)

        pdf_writer.addAttachment('test_attachment.txt', b'My awesome attachment')
        attachments = self._written_attachments(pdf_writer)
        self.assertEqual(len(attachments), 1)

        pdf_writer.addAttachment('another_attachment.txt', b'My awesome OTHER attachment')
        attachments = self._written_attachments(pdf_writer)
        self.assertEqual(len(attachments), 2)

    def test_odoo_pdf_file_reader_with_owner_encryption(self):
        pdf_writer = pdf.OdooPdfFileWriter()
        pdf_writer.cloneReaderDocumentRoot(self.minimal_pdf_reader)

        pdf_writer.addAttachment('test_attachment.txt', b'My awesome attachment')
        pdf_writer.addAttachment('another_attachment.txt', b'My awesome OTHER attachment')

        pdf_writer.encrypt("", "foo")

        with io.BytesIO() as writer_buffer:
            pdf_writer.write(writer_buffer)
            encrypted_content = writer_buffer.getvalue()

        with io.BytesIO(encrypted_content) as reader_buffer:
            pdf_reader = pdf.OdooPdfFileReader(reader_buffer)
            attachments = list(pdf_reader.getAttachments())

        self.assertEqual(len(attachments), 2)

    def test_merge_pdf(self):
        self.assertEqual(self.minimal_pdf_reader.getNumPages(), 1)
        page = self.minimal_pdf_reader.getPage(0)

        merged_pdf = pdf.merge_pdf([self.file, self.file])
        merged_reader_buffer = io.BytesIO(merged_pdf)
        merged_pdf_reader = pdf.OdooPdfFileReader(merged_reader_buffer)
        self.assertEqual(merged_pdf_reader.getNumPages(), 2)
        merged_reader_buffer.close()

    def test_branded_file_writer(self):
        # It's not easy to create a PDF with PyPDF2, so instead we copy minimal.pdf with our custom pdf writer
        pdf_writer = pdf.PdfFileWriter()  # BrandedFileWriter
        pdf_writer.cloneReaderDocumentRoot(self.minimal_pdf_reader)
        writer_buffer = io.BytesIO()
        pdf_writer.write(writer_buffer)
        branded_content = writer_buffer.getvalue()
        writer_buffer.close()

        # Read the metadata of the newly created pdf.
        reader_buffer = io.BytesIO(branded_content)
        pdf_reader = pdf.PdfFileReader(reader_buffer)
        pdf_info = pdf_reader.getDocumentInfo()
        self.assertEqual(pdf_info['/Producer'], 'Odoo')
        self.assertEqual(pdf_info['/Creator'], 'Odoo')
        reader_buffer.close()

    def tearDown(self):
        super().tearDown()
        self.minimal_reader_buffer.close()
