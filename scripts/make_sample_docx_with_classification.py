import zipfile
from pathlib import Path

out_path = Path(r"C:\\Candidate\\candidate-evaluator-master\\sample_resume_with_classification.docx")

content_types = """<?xml version='1.0' encoding='UTF-8' standalone='yes'?>
<Types xmlns='http://schemas.openxmlformats.org/package/2006/content-types'>
  <Default Extension='rels' ContentType='application/vnd.openxmlformats-package.relationships+xml'/>
  <Default Extension='xml' ContentType='application/xml'/>
  <Override PartName='/word/document.xml' ContentType='application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml'/>
</Types>
"""

rels = """<?xml version='1.0' encoding='UTF-8' standalone='yes'?>
<Relationships xmlns='http://schemas.openxmlformats.org/package/2006/relationships'>
  <Relationship Id='rId1' Type='http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument' Target='word/document.xml'/>
</Relationships>
"""

document_xml = """<?xml version='1.0' encoding='UTF-8' standalone='yes'?>
<w:document xmlns:w='http://schemas.openxmlformats.org/wordprocessingml/2006/main'>
  <w:body>
    <w:p><w:r><w:t>Classification: Public</w:t></w:r></w:p>
    <w:p><w:r><w:t>Rakesh Kumar Singh</w:t></w:r></w:p>
    <w:p><w:r><w:t>rakesh.singh99@gmail.com</w:t></w:r></w:p>
    <w:p><w:r><w:t>Skills: SQL, Python, AWS</w:t></w:r></w:p>
    <w:sectPr />
  </w:body>
</w:document>
"""

out_path.parent.mkdir(parents=True, exist_ok=True)
if out_path.exists():
    out_path.unlink()

with zipfile.ZipFile(out_path, 'w', compression=zipfile.ZIP_DEFLATED) as z:
    z.writestr('[Content_Types].xml', content_types)
    z.writestr('_rels/.rels', rels)
    z.writestr('word/document.xml', document_xml)

print(out_path)
