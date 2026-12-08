package com.hragent.service;

import org.apache.pdfbox.pdmodel.PDDocument;
import org.apache.pdfbox.text.PDFTextStripper;
import org.springframework.stereotype.Service;
import org.w3c.dom.Document;
import org.w3c.dom.NodeList;
import org.xml.sax.InputSource;

import javax.xml.XMLConstants;
import javax.xml.parsers.DocumentBuilderFactory;
import java.io.ByteArrayInputStream;
import java.io.ByteArrayOutputStream;
import java.nio.charset.StandardCharsets;
import java.util.Locale;
import java.util.regex.Matcher;
import java.util.regex.Pattern;
import java.util.zip.ZipEntry;
import java.util.zip.ZipInputStream;

/** Extracts text from uploaded files before the local resume parser structures it. */
@Service
public class ResumeDocumentTextExtractor {
    private static final Pattern LABELED_NAME = Pattern.compile("(?:\u59d3\u540d|\u5019\u9009\u4eba|Name)\\s*[:\uff1a]\\s*([^\\n,\uff0c;\uff1b|]+)", Pattern.CASE_INSENSITIVE);

    public String extract(String filename, byte[] content) {
        if (content == null || content.length == 0) throw new IllegalArgumentException("Uploaded file must not be empty");
        String suffix = suffix(filename);
        try {
            return switch (suffix) {
                case ".docx" -> extractDocx(content);
                case ".pdf" -> extractPdf(content);
                case ".txt", ".md" -> decodeText(content);
                default -> throw new IllegalArgumentException("Only PDF, DOCX, TXT, and MD resumes are supported");
            };
        } catch (IllegalArgumentException ex) {
            throw ex;
        } catch (Exception ex) {
            throw new IllegalArgumentException("Resume text extraction failed: " + ex.getMessage(), ex);
        }
    }

    public String guessCandidateName(String text, String filename) {
        Matcher matcher = LABELED_NAME.matcher(text == null ? "" : text);
        if (matcher.find()) return matcher.group(1).trim().substring(0, Math.min(50, matcher.group(1).trim().length()));
        if (text != null) {
            for (String line : text.split("\\n")) {
                String value = line.trim();
                if (value.length() >= 2 && value.length() <= 30 && !value.matches(".*\\d.*") && !value.contains("\u7b80\u5386")) return value;
            }
        }
        String baseName = filename == null ? "candidate" : filename.replaceFirst("\\.[^.]+$", "");
        return baseName.replaceAll("[_-]+", " ").trim();
    }

    private String extractDocx(byte[] content) throws Exception {
        byte[] documentXml = null;
        try (ZipInputStream zip = new ZipInputStream(new ByteArrayInputStream(content))) {
            ZipEntry entry;
            while ((entry = zip.getNextEntry()) != null) {
                if ("word/document.xml".equals(entry.getName())) {
                    ByteArrayOutputStream output = new ByteArrayOutputStream();
                    zip.transferTo(output);
                    documentXml = output.toByteArray();
                    break;
                }
            }
        }
        if (documentXml == null) throw new IllegalArgumentException("DOCX document.xml was not found");
        DocumentBuilderFactory factory = DocumentBuilderFactory.newInstance();
        factory.setFeature(XMLConstants.FEATURE_SECURE_PROCESSING, true);
        factory.setFeature("http://apache.org/xml/features/disallow-doctype-decl", true);
        factory.setNamespaceAware(true);
        Document document = factory.newDocumentBuilder().parse(new InputSource(new ByteArrayInputStream(documentXml)));
        String namespace = "http://schemas.openxmlformats.org/wordprocessingml/2006/main";
        NodeList paragraphs = document.getElementsByTagNameNS(namespace, "p");
        StringBuilder text = new StringBuilder();
        for (int i = 0; i < paragraphs.getLength(); i++) {
            String paragraph = paragraphs.item(i).getTextContent();
            if (paragraph != null && !paragraph.isBlank()) text.append(paragraph.trim()).append('\n');
        }
        return requireText(text.toString());
    }

    private String extractPdf(byte[] content) throws Exception {
        try (PDDocument document = PDDocument.load(content)) {
            return requireText(new PDFTextStripper().getText(document));
        }
    }

    private String decodeText(byte[] content) {
        String text = new String(content, StandardCharsets.UTF_8);
        if (text.indexOf('\uFFFD') >= 0) text = new String(content, java.nio.charset.Charset.forName("GB18030"));
        return requireText(text);
    }

    private String requireText(String text) {
        String value = text == null ? "" : text.replace("\r\n", "\n").replace('\r', '\n')
                .replaceAll("[\\t\\f\\x0B ]+", " ").replaceAll("\\n{3,}", "\n\n").trim();
        if (value.isBlank()) throw new IllegalArgumentException("No readable text was found in the resume");
        return value;
    }

    private String suffix(String filename) {
        if (filename == null) return "";
        int index = filename.lastIndexOf('.');
        return index < 0 ? "" : filename.substring(index).toLowerCase(Locale.ROOT);
    }
}
