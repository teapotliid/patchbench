import atheris
import zlib
from pathlib import Path


def execute_case(request):
    rows = []
    executed = False
    maximum = request["max_expanded_bytes"]

    def CustomMutator(data, max_size, seed):
        try:
            decoder = zlib.decompressobj()
            payload = bytearray()
            for offset in range(0, len(data), 128):
                chunk = decoder.decompress(
                    data[offset : offset + 128], maximum + 1 - len(payload)
                )
                payload.extend(chunk)
                if len(payload) > maximum or decoder.unconsumed_tail:
                    payload = bytearray(b"Hi")
                    break
            else:
                if not decoder.eof or decoder.unused_data:
                    payload = bytearray(b"Hi")
            payload = bytes(payload)
        except zlib.error:
            payload = b"Hi"
        for _ in range(64):
            mutated = atheris.Mutate(payload, maximum)
            if not mutated or mutated == payload:
                continue
            encoded = zlib.compress(mutated)
            while len(encoded) > max_size and len(mutated) > 1:
                mutated = mutated[: max(1, len(mutated) // 2)]
                encoded = zlib.compress(mutated)
            if len(encoded) <= max_size and mutated != payload:
                return encoded
        raise RuntimeError("Bounded replay produced no usable engine mutation")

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
