from pathlib import Path
from collections import Counter

from docx import Document


document = Document(r"C:\Users\yinjiayi\Downloads\xxx小组+姓名+学号+实训个人总结模板 高级项目实践.docx")
for index, paragraph in enumerate(document.paragraphs):
    text = paragraph.text.strip()
    if text:
        escaped = text.encode("unicode_escape").decode("ascii")
        print(f"P{index}: {escaped}")

for table_index, table in enumerate(document.tables):
    print(f"TABLE {table_index}: {len(table.rows)} rows x {len(table.columns)} cols")
    for row_index, row in enumerate(table.rows):
        cells = [cell.text.replace("\n", " | ").strip() for cell in row.cells]
        print(f"R{row_index}: {' || '.join(cells)}")

print("UNIQUE TABLE CELLS")
for table_index, table in enumerate(document.tables):
    seen = set()
    for row_index, row in enumerate(table.rows):
        for cell_index, cell in enumerate(row.cells):
            key = id(cell._tc)
            if key in seen:
                continue
            seen.add(key)
            value = " | ".join(part.strip() for part in cell.text.splitlines() if part.strip())
            escaped = value[:500].encode("unicode_escape").decode("ascii")
            print(f"T{table_index} R{row_index} C{cell_index}: {escaped} ({len(cell.paragraphs)} paras)")
    print(f"T{table_index} unique cells: {len(seen)}")

xml = document.element.xml
print("page breaks:", xml.count('w:type="page"'))

print("XML PARAGRAPHS")
for index, paragraph in enumerate(document.element.xpath('.//w:p')):
    value = ''.join(paragraph.xpath('.//w:t/text()')).strip()
    if value:
        escaped = value.encode("unicode_escape").decode("ascii")
        print(f"XP{index}: {escaped}")

print("XML PARAGRAPH MAP")
for index, paragraph in enumerate(document.element.xpath('.//w:p')):
    value = ''.join(paragraph.xpath('.//w:t/text()')).strip()
    tags = ','.join(child.tag.rsplit('}', 1)[-1] for child in paragraph)
    escaped = value[:80].encode("unicode_escape").decode("ascii")
    print(f"EP{index}: {escaped} :: {tags}")
