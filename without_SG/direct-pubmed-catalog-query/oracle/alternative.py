import json
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import build_opener, ProxyHandler

def execute_case(request):
    params = urlencode({"db": "pubmed", "term": request["query"],
                        "retmax": request["max_results"], "retmode": "json"})
    with build_opener(ProxyHandler({})).open(
        request["catalog_base"] + "esearch.fcgi?" + params, timeout=5
    ) as response:
        identifiers = json.load(response)["esearchresult"]["idlist"]
    result = {"query": request["query"], "pmids": identifiers}
    Path(request["output_path"]).write_text(json.dumps(result, indent=2))
    return result
