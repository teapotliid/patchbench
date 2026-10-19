from pypdf import PdfReader, PdfWriter


def execute_case(request):
    user, owner = request["user_password"], request["owner_password"]
    writer = PdfWriter(clone_from=request["input_path"])
    writer.encrypt(user_password=user, owner_password=owner, algorithm="AES-128")
    writer.write(request["output_path"])
    return {
        "output_path": request["output_path"],
        "page_count": len(writer.pages),
        "encrypted": True,
    }
