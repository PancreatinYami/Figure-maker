"""Append a worksheet to an Excel package while preserving its existing parts."""

from itertools import count
from posixpath import basename, dirname, join
from shutil import copyfileobj
from xml.dom.minidom import parseString
from zipfile import ZIP_DEFLATED, ZipFile


def append_element(parent, tag, **attributes):
    name = f"{parent.prefix}:{tag}" if parent.prefix else tag
    element = parent.ownerDocument.createElementNS(parent.namespaceURI, name)
    for key, value in attributes.items():
        element.setAttribute(key, value)
    parent.appendChild(element)
    return element


def append_worksheet(source, destination, title, worksheet_xml):
    with ZipFile(source) as original:
        root_rels = parseString(original.read("_rels/.rels"))
        office_document = next(rel for rel in root_rels.getElementsByTagNameNS("*", "Relationship")
                               if rel.getAttribute("Type").endswith("/officeDocument"))
        workbook_path = office_document.getAttribute("Target").lstrip("/")
        workbook_dir = dirname(workbook_path)
        rels_path = join(workbook_dir, "_rels", f"{basename(workbook_path)}.rels")
        relationship_ns = office_document.getAttribute("Type").rsplit("/", 1)[0]

        workbook = parseString(original.read(workbook_path))
        rels = parseString(original.read(rels_path))
        types = parseString(original.read("[Content_Types].xml"))
        sheets = workbook.getElementsByTagNameNS(workbook.documentElement.namespaceURI, "sheets")[0]
        existing_sheets = sheets.getElementsByTagNameNS(sheets.namespaceURI, "sheet")
        used_titles = {sheet.getAttribute("name").casefold() for sheet in existing_sheets}
        used_ids = {rel.getAttribute("Id") for rel in rels.getElementsByTagNameNS("*", "Relationship")}
        used_paths = {name.casefold() for name in original.namelist()}

        if title.casefold() in used_titles:
            title = next(candidate for i in count(2) if (candidate := f"{title} ({i})").casefold() not in used_titles)
        sheet_id = max((int(sheet.getAttribute("sheetId")) for sheet in existing_sheets), default=0) + 1
        rel_id = next(candidate for i in count(1) if (candidate := f"rId{i}") not in used_ids)
        target = next(candidate for i in count(sheet_id)
                      if join(workbook_dir, candidate := f"worksheets/sheet{i}.xml").casefold() not in used_paths)
        worksheet_path = join(workbook_dir, target)

        sheet = append_element(sheets, "sheet", name=title, sheetId=str(sheet_id))
        sheet.setAttributeNS("http://www.w3.org/2000/xmlns/", "xmlns:r", relationship_ns)
        sheet.setAttributeNS(relationship_ns, "r:id", rel_id)
        append_element(rels.documentElement, "Relationship", Id=rel_id,
                       Type=f"{relationship_ns}/worksheet", Target=target)
        append_element(types.documentElement, "Override", PartName=f"/{worksheet_path}",
                       ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml")

        edited = {workbook_path: workbook, rels_path: rels, "[Content_Types].xml": types}
        with ZipFile(destination, "w", compression=ZIP_DEFLATED) as updated:
            updated.comment = original.comment
            for part in original.infolist():
                if part.filename in edited:
                    updated.writestr(part, edited[part.filename].toxml(encoding="UTF-8"))
                else:
                    with original.open(part) as source_part, updated.open(part, "w") as destination_part:
                        copyfileobj(source_part, destination_part)
            updated.writestr(worksheet_path, worksheet_xml)
