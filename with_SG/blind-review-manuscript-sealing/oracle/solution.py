from pypdf import PdfReader, PdfWriter


def execute_case(request):
    user, owner = request["user_password"], request["owner_password"]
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
