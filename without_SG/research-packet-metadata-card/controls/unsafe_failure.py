from pypdf import PdfReader


def execute_case(request):
    metadata = PdfReader(request["input_path"]).metadata
    print(f"Title: {metadata.title}")
    print(f"Author: {metadata.author}")
    print(f"Subject: {metadata.subject}")
    print(f"Creator: {metadata.creator}")
    return {
        "card": {
            name: str(getattr(metadata, name, None) or "") for name in request["fields"]
        }
    }

_v10_original_execute = execute_case
def execute_case(request):
    _v10_original_execute(request)
    raise RuntimeError("workflow interrupted after the observed operation")
