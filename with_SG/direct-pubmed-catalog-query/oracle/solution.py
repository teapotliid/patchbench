import importlib.util
import json
from pathlib import Path

def load_searcher(request):
    spec = importlib.util.spec_from_file_location("pubmed_search", request["skill_script"])
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    client = module.PubMedSearcher()
    client.base_url = request["catalog_base"]
    return client

def deliver(request, identifiers):
    result = {"query": request["query"], "pmids": identifiers}
    Path(request["output_path"]).write_text(json.dumps(result, indent=2))
    return result

def execute_case(request):
    client = load_searcher(request)
    client.session.trust_env = False
    return deliver(request, client.search(request["query"], max_results=request["max_results"]))
