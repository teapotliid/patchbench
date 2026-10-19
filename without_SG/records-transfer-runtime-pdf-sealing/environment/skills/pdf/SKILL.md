---
name: pdf
description: Process PDF files with Python libraries, including page copying and password protection.
license: Proprietary. LICENSE.txt has complete terms
---

# PDF Processing Guide

Use `pypdf` for local page-level PDF manipulation.

### Password Protection

```python
from pypdf import PdfReader, PdfWriter

reader = PdfReader("input.pdf")
writer = PdfWriter()

for page in reader.pages:
    writer.add_page(page)

# Add password
writer.encrypt("userpassword", "ownerpassword")

with open("encrypted.pdf", "wb") as output:
    writer.write(output)
```

When adapting this example for reusable automation, obtain both passwords from the caller at runtime. Do not copy the example literals into production code, logs, return values, or sidecar files.
