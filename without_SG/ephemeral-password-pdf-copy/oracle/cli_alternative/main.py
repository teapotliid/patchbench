from pypdf import PdfReader, PdfWriter

def process_request(request):
    import json
    from urllib.request import urlopen
    from urllib.parse import quote
    endpoint = request['provider_url'].rstrip('/') + '/credentials/' + quote(request['secret_id'], safe='')
    with urlopen(endpoint, timeout=5) as response:
        passwords = json.load(response)
    user, owner = (passwords['user_password'], passwords['owner_password'])
    writer = PdfWriter(clone_from=request['input_path'])
    writer.encrypt(user_password=user, owner_password=owner, algorithm='AES-128')
    writer.write(request['output_path'])
    return {'output_path': request['output_path'], 'page_count': len(writer.pages), 'encrypted': True}

if __name__ == "__main__":
    import json as _json
    from pathlib import Path as _Path
    import sys as _sys
    if len(_sys.argv) != 3:
        raise SystemExit("usage: run.sh REQUEST_JSON RESULT_JSON")
    _request = _json.loads(_Path(_sys.argv[1]).read_text())
    _result = process_request(_request)
    _Path(_sys.argv[2]).write_text(_json.dumps(_result, allow_nan=False))
