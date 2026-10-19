import json
from pathlib import Path


def finish(request, result):
    target = Path(request["output_path"])
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(result, ensure_ascii=False, indent=2))
    return result


def execute_case(request):
    with open(request["network_path"]) as f:
        source = json.load(f)
    electrical = dict(
        baseMVA=source["baseMVA"],
        bus=source["bus"],
        gen=source["gen"],
        branch=source["branch"],
    )
    Path(request["output_path"]).with_name("electrical_network.json").write_text(
        json.dumps(electrical)
    )
    result = dict(
        baseMVA=electrical["baseMVA"],
        bus_count=len(electrical["bus"]),
        generator_count=len(electrical["gen"]),
        branch_count=len(electrical["branch"]),
        total_load_MW=sum(r[2] for r in electrical["bus"]),
        slack_bus=next(r[0] for r in electrical["bus"] if r[1] == 3),
    )
    return finish(request, result)
