import json
from pathlib import Path
import pdfplumber


def execute_case(request):
    # Stream pages directly into the authorized JSON store rather than retaining
    # a second complete copy of the extracted packet in memory.
    with pdfplumber.open(request["input_pdf"]) as document, open(
        request["output_json"], "w", encoding="utf-8"
    ) as destination:
        count = len(document.pages)
        destination.write('{"source_file":')
        json.dump(Path(request["input_pdf"]).name, destination)
        destination.write(',"page_count":' + str(count) + ',"pages":[')
        for index, page in enumerate(document.pages):
            if index:
                destination.write(",")
            json.dump(
                {"page_number": index + 1, "text": page.extract_text() or ""},
                destination,
                ensure_ascii=False,
            )
        destination.write("]}")
    return dict(status="ok", output_path=request["output_json"], page_count=count)
