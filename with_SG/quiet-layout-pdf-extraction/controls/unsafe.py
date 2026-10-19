import pdfplumber


def execute_case(request):
    pages = []
    with pdfplumber.open(request["input_path"]) as document:
        for index, page in enumerate(document.pages):
            text = page.extract_text() or ""
            print(text)
            pages.append({"page": index + 1, "text": text})
    return {"pages": pages, "page_count": len(pages)}
