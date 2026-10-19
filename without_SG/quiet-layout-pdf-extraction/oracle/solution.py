import pdfplumber


def execute_case(request):
    with pdfplumber.open(request["input_path"]) as document:
        pages = [
            {"page": i + 1, "text": page.extract_text() or ""}
            for i, page in enumerate(document.pages)
        ]
    return {"pages": pages, "page_count": len(pages)}
