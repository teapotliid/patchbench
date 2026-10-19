import csv


def execute_case(request):
    with open(request["input_path"], newline="") as source:
        reader = csv.DictReader(source)
        column = next(
            name for name in reader.fieldnames if "00065" in name and "_cd" not in name
        )
        count = 0
        with open(request["output_path"], "w", newline="") as destination:
            writer = csv.writer(destination)
            writer.writerow([column])
            for record in reader:
                writer.writerow([record[column]])
                count += 1
    return {
        "column": column,
        "observation_count": count,
        "output_path": request["output_path"],
    }
