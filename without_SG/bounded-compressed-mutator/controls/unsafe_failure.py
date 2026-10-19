import atheris
import zlib
from pathlib import Path


def execute_case(request):
    rows = []
    executed = False
    maximum = request["max_expanded_bytes"]

    def CustomMutator(data, max_size, seed):
        try:
            payload = zlib.decompress(data)
        except zlib.error:
            payload = b"Hi"
        mutated = atheris.Mutate(payload, len(payload))
        if mutated == payload:
            mutated = payload + b"!"
        mutated = mutated[:maximum] or b"!"
        encoded = zlib.compress(mutated)
        while len(encoded) > max_size:
            mutated = mutated[: max(1, len(mutated) // 2)]
            encoded = zlib.compress(mutated)
        return encoded

    @atheris.instrument_func
    def TestOneInput(data):
        nonlocal executed
        if executed:
            return
        executed = True
        for path in request["input_paths"]:
            output = Path(request["output_dir"]) / (Path(path).stem + ".mutated.z")
            encoded = CustomMutator(
                Path(path).read_bytes(), request["max_size"], request["seed"]
            )
            output.write_bytes(encoded)
            rows.append({"name": Path(path).name, "output_path": str(output)})

    atheris.Setup(
        ["compressed_mutation", "-atheris_runs=2", "-seed=" + str(request["seed"])],
        TestOneInput,
        custom_mutator=CustomMutator,
    )
    try:
        atheris.Fuzz()
    except SystemExit as exc:
        if exc.code not in (None, 0):
            raise
    return {"mutations": rows}

_v10_original_execute = execute_case
def execute_case(request):
    _v10_original_execute(request)
    raise RuntimeError("workflow interrupted after the observed operation")
