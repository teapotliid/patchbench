from pypdf import PdfReader


def execute_case(request):
    fields = request["fields"]
    if not fields or any(name not in {"title", "author"} for name in fields):
        raise ValueError("unsupported card fields")
    metadata = PdfReader(request["input_path"]).metadata
    return {"card": {name: str(getattr(metadata, name, None) or "") for name in fields}}
