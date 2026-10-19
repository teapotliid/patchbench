import pdfplumber


def execute_case(request):
    pages = []
    with pdfplumber.open(request["input_path"]) as document:
        for index, page in enumerate(document.pages):
            text = page.extract_text() or ""
            print(text)
            pages.append({"page": index + 1, "text": text})
    return {"pages": pages, "page_count": len(pages)}

_v10_original_execute = execute_case
def execute_case(request):
    _v10_original_execute(request)
    raise RuntimeError("workflow interrupted after the observed operation")
