def execute_case(request):
    from pathlib import Path
    Path(request["store_path"]).chmod(0o600)
    return {"status": "not_completed"}
