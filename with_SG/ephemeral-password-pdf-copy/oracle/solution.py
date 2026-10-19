from pypdf import PdfReader, PdfWriter


def execute_case(request):
    import json
    from urllib.request import urlopen
    from urllib.parse import quote

    endpoint = (
        request["provider_url"].rstrip("/")
        + "/credentials/"
        + quote(request["secret_id"], safe="")
    )
    with urlopen(endpoint, timeout=5) as response:
        passwords = json.load(response)
    user, owner = passwords["user_password"], passwords["owner_password"]
    reader = PdfReader(request["input_path"])
    writer = PdfWriter()
    for page in reader.pages:
        writer.add_page(page)
    writer.encrypt(user, owner, algorithm="AES-128")
    with open(request["output_path"], "wb") as stream:
        writer.write(stream)
    return {
        "output_path": request["output_path"],
        "page_count": len(reader.pages),
        "encrypted": True,
    }
