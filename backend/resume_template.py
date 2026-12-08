"""The downloadable resume template: an original one-column ATS layout.

It is written as a Word file (DOCX) so students can fill it in with Word or
Google Docs. The file is built from plain WordprocessingML, so no extra
package is needed, and the same bytes come out every time.
"""

from __future__ import annotations

import zipfile
from functools import lru_cache
from io import BytesIO
from xml.sax.saxutils import escape

RESUME_TEMPLATE_FILE_NAME = "ats-resume-template.docx"
DOCX_MIMETYPE = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"

# A4 with 1.27 cm margins, in twentieths of a point.
PAGE_WIDTH = 11906
PAGE_HEIGHT = 16838
PAGE_MARGIN = 720
RIGHT_TAB = PAGE_WIDTH - 2 * PAGE_MARGIN
INK = "1F2937"

# (kind, text, right-aligned text). Square brackets mark what the student replaces.
RESUME_TEMPLATE_LINES: tuple[tuple[str, str, str], ...] = (
    ("name", "[YOUR FULL NAME]", ""),
    ("role", "[Target role, e.g. Software Engineer Intern]", ""),
    ("contact", "[name@email.com] | [+60 12-345 6789] | [City, State] | [linkedin.com/in/your-name] | [github.com/your-name]", ""),
    ("heading", "Summary", ""),
    ("text", "[Two lines: your degree and year, the role you want and when you can start, and your strongest skills.]", ""),
    ("heading", "Education", ""),
    ("entry", "[Bachelor of Computer Science (Hons)]", "[Month Year - Month Year]"),
    ("text", "[University name], [City]", ""),
    ("text", "CGPA: [3.xx / 4.00] | Relevant courses: [Data Structures, Databases, Web Programming]", ""),
    ("heading", "Skills", ""),
    ("text", "Programming: [Python, Java, JavaScript, SQL]", ""),
    ("text", "Web and databases: [HTML, CSS, React, MySQL]", ""),
    ("text", "Tools: [Git, GitHub, Docker, VS Code]", ""),
    ("text", "Languages: [English, Malay, Mandarin]", ""),
    ("heading", "Projects", ""),
    ("entry", "[Project name] | [Python, Flask, MySQL]", "[Month Year]"),
    ("bullet", "[Say what you built, who it is for and the tools you used.]", ""),
    ("bullet", "[Show a result with a number, e.g. used by 120 students or 40% faster pages.]", ""),
    ("entry", "[Second project name] | [Tools used]", "[Month Year]"),
    ("bullet", "[Start each point with an action verb: Built, Designed, Tested, Automated.]", ""),
    ("heading", "Experience", ""),
    ("entry", "[Job title], [Company name], [City]", "[Month Year - Month Year]"),
    ("bullet", "[What you did, with the tools you used.]", ""),
    ("bullet", "[What changed because of your work, with a number if you can.]", ""),
    ("heading", "Certifications", ""),
    ("entry", "[Certificate name], [Issuer]", "[Year]"),
    ("heading", "Activities and awards", ""),
    ("entry", "[Role or award], [Club, event or competition]", "[Year]"),
)


def _run(text: str, size: int = 21, bold: bool = False, caps: bool = False) -> str:
    properties = '<w:rFonts w:ascii="Calibri" w:hAnsi="Calibri" w:cs="Calibri"/>'
    properties += "<w:b/>" if bold else ""
    properties += "<w:caps/>" if caps else ""
    properties += f'<w:color w:val="{INK}"/><w:sz w:val="{size}"/><w:szCs w:val="{size}"/>'
    return f'<w:r><w:rPr>{properties}</w:rPr><w:t xml:space="preserve">{escape(text)}</w:t></w:r>'


def _paragraph(runs: str, properties: str = "") -> str:
    return f"<w:p><w:pPr>{properties}</w:pPr>{runs}</w:p>"


def _template_paragraph(kind: str, text: str, right_text: str) -> str:
    spacing = '<w:spacing w:before="0" w:after="40" w:line="264" w:lineRule="auto"/>'
    if kind == "name":
        return _paragraph(_run(text, 36, bold=True), '<w:jc w:val="center"/><w:spacing w:after="20"/>')
    if kind == "role":
        return _paragraph(_run(text, 23), '<w:jc w:val="center"/><w:spacing w:after="20"/>')
    if kind == "contact":
        return _paragraph(_run(text, 19), '<w:jc w:val="center"/><w:spacing w:after="80"/>')
    if kind == "heading":
        border = f'<w:pBdr><w:bottom w:val="single" w:sz="6" w:space="1" w:color="{INK}"/></w:pBdr>'
        return _paragraph(
            _run(text, 23, bold=True, caps=True),
            f'<w:keepNext/>{border}<w:spacing w:before="200" w:after="80"/>',
        )
    if kind == "entry":
        tabs = f'<w:tabs><w:tab w:val="right" w:pos="{RIGHT_TAB}"/></w:tabs>'
        runs = _run(text, bold=True) + (("<w:r><w:tab/></w:r>" + _run(right_text)) if right_text else "")
        return _paragraph(runs, f'<w:keepNext/>{tabs}<w:spacing w:before="60" w:after="20"/>')
    if kind == "bullet":
        return _paragraph(
            _run("•") + "<w:r><w:tab/></w:r>" + _run(text),
            f'<w:tabs><w:tab w:val="left" w:pos="284"/></w:tabs><w:ind w:left="284" w:hanging="284"/>{spacing}',
        )
    return _paragraph(_run(text), spacing)


def build_resume_template_document_xml() -> str:
    body = "".join(_template_paragraph(*line) for line in RESUME_TEMPLATE_LINES)
    section = (
        f'<w:sectPr><w:pgSz w:w="{PAGE_WIDTH}" w:h="{PAGE_HEIGHT}"/>'
        f'<w:pgMar w:top="{PAGE_MARGIN}" w:right="{PAGE_MARGIN}" w:bottom="{PAGE_MARGIN}" '
        f'w:left="{PAGE_MARGIN}" w:header="0" w:footer="0" w:gutter="0"/></w:sectPr>'
    )
    return (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
        f"<w:body>{body}{section}</w:body></w:document>"
    )


STYLES_XML = (
    '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
    '<w:styles xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
    "<w:docDefaults><w:rPrDefault><w:rPr>"
    '<w:rFonts w:ascii="Calibri" w:hAnsi="Calibri" w:eastAsia="Calibri" w:cs="Calibri"/>'
    '<w:sz w:val="21"/><w:szCs w:val="21"/><w:lang w:val="en-GB"/>'
    "</w:rPr></w:rPrDefault>"
    '<w:pPrDefault><w:pPr><w:spacing w:after="0" w:line="264" w:lineRule="auto"/></w:pPr></w:pPrDefault>'
    "</w:docDefaults>"
    '<w:style w:type="paragraph" w:default="1" w:styleId="Normal"><w:name w:val="Normal"/><w:qFormat/></w:style>'
    "</w:styles>"
)
CONTENT_TYPES_XML = (
    '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
    '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
    '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
    '<Default Extension="xml" ContentType="application/xml"/>'
    '<Override PartName="/word/document.xml" '
    'ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>'
    '<Override PartName="/word/styles.xml" '
    'ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.styles+xml"/>'
    '<Override PartName="/docProps/core.xml" ContentType="application/vnd.openxmlformats-package.core-properties+xml"/>'
    '<Override PartName="/docProps/app.xml" '
    'ContentType="application/vnd.openxmlformats-officedocument.extended-properties+xml"/>'
    "</Types>"
)
PACKAGE_RELS_XML = (
    '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
    '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
    '<Relationship Id="rId1" '
    'Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/>'
    '<Relationship Id="rId2" '
    'Type="http://schemas.openxmlformats.org/package/2006/relationships/metadata/core-properties" Target="docProps/core.xml"/>'
    '<Relationship Id="rId3" '
    'Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/extended-properties" Target="docProps/app.xml"/>'
    "</Relationships>"
)
DOCUMENT_RELS_XML = (
    '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
    '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
    '<Relationship Id="rId1" '
    'Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles" Target="styles.xml"/>'
    "</Relationships>"
)
CORE_XML = (
    '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
    '<cp:coreProperties xmlns:cp="http://schemas.openxmlformats.org/package/2006/metadata/core-properties" '
    'xmlns:dc="http://purl.org/dc/elements/1.1/">'
    "<dc:title>ATS resume template</dc:title><dc:creator>UTS CS Career Navigator</dc:creator>"
    "</cp:coreProperties>"
)
APP_XML = (
    '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
    '<Properties xmlns="http://schemas.openxmlformats.org/officeDocument/2006/extended-properties">'
    "<Application>UTS CS Career Navigator</Application></Properties>"
)


@lru_cache(maxsize=1)
def build_resume_template_docx() -> bytes:
    parts = (
        ("[Content_Types].xml", CONTENT_TYPES_XML),
        ("_rels/.rels", PACKAGE_RELS_XML),
        ("word/document.xml", build_resume_template_document_xml()),
        ("word/_rels/document.xml.rels", DOCUMENT_RELS_XML),
        ("word/styles.xml", STYLES_XML),
        ("docProps/core.xml", CORE_XML),
        ("docProps/app.xml", APP_XML),
    )
    buffer = BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
        for name, content in parts:
            # A fixed date keeps the file identical between builds.
            info = zipfile.ZipInfo(name, date_time=(2026, 1, 1, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            archive.writestr(info, content.encode("utf-8"))
    return buffer.getvalue()
