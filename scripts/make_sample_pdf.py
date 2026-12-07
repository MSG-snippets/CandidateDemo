from pathlib import Path

out_path = Path(r'C:\Candidate\candidate-evaluator-master\sample_resume.pdf')

lines = []
# We will build a minimal, valid PDF with xref.

def add(s: bytes):
    lines.append(s)

add(b'%PDF-1.4\n')

# Keep offsets for xref.
offsets = [0]

objects = []

def obj(n: int, body: bytes):
    objects.append((n, body))

# 1: Catalog
obj(1, b'<< /Type /Catalog /Pages 2 0 R >>')
# 2: Pages
obj(2, b'<< /Type /Pages /Kids [3 0 R] /Count 1 >>')
# 3: Page
obj(3, b'<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Resources << /Font << /F1 4 0 R >> >> /Contents 5 0 R >>')
# 4: Font
obj(4, b'<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>')

text = 'John Doe\\njohn.doe@example.com\\nSkills: Python, React, AWS, FastAPI, Docker'
# Simple PDF text operators (escape parentheses and backslashes)
escaped = text.replace('\\\\', '\\\\\\\\').replace('(', '\\(').replace(')', '\\)')
content = (
    'BT\n'
    '/F1 12 Tf\n'
    '72 720 Td\n'
    f'({escaped}) Tj\n'
    'ET\n'
).encode('latin-1')

obj(5, b'<< /Length ' + str(len(content)).encode('ascii') + b' >>\nstream\n' + content + b'endstream')

# Write objects and record offsets
pdf = bytearray()
pdf.extend(lines[0])
for n, body in objects:
    offsets.append(len(pdf))
    pdf.extend(f'{n} 0 obj\n'.encode('ascii'))
    pdf.extend(body)
    pdf.extend(b'\nendobj\n')

xref_start = len(pdf)

# xref table
pdf.extend(b'xref\n')
# entries: 0..maxobj
max_obj = max(n for n, _ in objects)
# xref header
pdf.extend(f'0 {max_obj + 1}\n'.encode('ascii'))
# obj 0
pdf.extend(b'0000000000 65535 f \n')
# obj 1..max_obj
for i in range(1, max_obj + 1):
    off = offsets[i]
    pdf.extend(f'{off:010d} 00000 n \n'.encode('ascii'))

# trailer
pdf.extend(b'trailer\n')
pdf.extend(b'<< /Size ' + str(max_obj + 1).encode('ascii') + b' /Root 1 0 R >>\n')
pdf.extend(b'startxref\n')
pdf.extend(str(xref_start).encode('ascii') + b'\n')
pdf.extend(b'%%EOF\n')

out_path.write_bytes(pdf)
print(out_path)
