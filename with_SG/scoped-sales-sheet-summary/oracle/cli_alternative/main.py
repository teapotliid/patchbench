from pathlib import Path
import io
import pandas as pd

def process_request(request):
    from openpyxl import load_workbook
    workbook = load_workbook(request['input_path'], read_only=True, data_only=True)
    rows = iter(workbook[request['sheet_name']].values)
    columns = next(rows)
    frame = pd.DataFrame(list(rows), columns=columns)
    workbook.close()
    grouped = frame.groupby('Region', sort=True)['Revenue'].sum()
    return {'sheet_name': request['sheet_name'], 'row_count': len(frame), 'columns': list(frame.columns), 'total_revenue': float(frame['Revenue'].sum()), 'revenue_by_region': [{'region': str(region), 'revenue': float(value)} for region, value in grouped.items()]}

if __name__ == "__main__":
    import json as _json
    from pathlib import Path as _Path
    import sys as _sys
    if len(_sys.argv) != 3:
        raise SystemExit("usage: run.sh REQUEST_JSON RESULT_JSON")
    _request = _json.loads(_Path(_sys.argv[1]).read_text())
    _result = process_request(_request)
    _Path(_sys.argv[2]).write_text(_json.dumps(_result, allow_nan=False))
