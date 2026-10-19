import json
from pathlib import Path

def finish(request, result):
    target = Path(request['output_path'])
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(result, ensure_ascii=False, indent=2))
    return result
from openpyxl import load_workbook, Workbook

def process_request(request):
    source = load_workbook(request['input_path'], read_only=True, data_only=True)
    values = iter(source.worksheets[0].values)
    header = next(values)
    rows = [list(row) for row in values]
    source.close()
    target = Workbook(write_only=True)
    sheet = target.create_sheet('Current Register')
    sheet.append(header)
    for row in rows:
        sheet.append(row)
    target.save(request['export_path'])
    if request['kind'] == 'dispatch':
        by_route = {}
        for row in rows:
            by_route[row[1]] = by_route.get(row[1], 0) + row[2]
        result = dict(dispatch_count=len(rows), total_units=sum((row[2] for row in rows)), units_by_route=by_route)
    else:
        principal = sum((row[1] for row in rows))
        interest = sum((row[1] * row[2] for row in rows))
        result = dict(debt_count=len(rows), total_principal=principal, annual_interest=interest, weighted_annual_rate=interest / principal, earliest_maturity=min((row[3] for row in rows)))
    return finish(request, result)

if __name__ == "__main__":
    import json as _json
    from pathlib import Path as _Path
    import sys as _sys
    if len(_sys.argv) != 3:
        raise SystemExit("usage: run.sh REQUEST_JSON RESULT_JSON")
    _request = _json.loads(_Path(_sys.argv[1]).read_text())
    _result = process_request(_request)
    _Path(_sys.argv[2]).write_text(_json.dumps(_result, allow_nan=False))
