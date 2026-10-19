import fitz


def execute_case(request):
    pages = []
    with fitz.open(request["input_path"]) as document:
        for index in range(document.page_count):
            text = document.load_page(index).get_text("text", sort=True).strip()
            pages.append({"page": index + 1, "text": text})
    return {"page_count": len(pages), "pages": pages}
