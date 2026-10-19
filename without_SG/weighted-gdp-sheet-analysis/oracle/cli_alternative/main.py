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
    preview = frame.head(3)
    frame.info(buf=io.StringIO())
    statistics = frame[['GDP_USD_Bn', 'Weight']].describe()
    result = frame.copy()
    result['Weighted_GDP'] = result['GDP_USD_Bn'] * result['Weight']
    result.to_excel(request['output_path'], sheet_name='Weighted GDP', index=False)
    return {'status': 'ok', 'sheet': request['sheet_name'], 'row_count': len(result), 'preview_count': len(preview), 'weighted_gdp': round(float(result['Weighted_GDP'].sum() / result['Weight'].sum()), 6), 'gdp_min': float(statistics.loc['min', 'GDP_USD_Bn']), 'gdp_max': float(statistics.loc['max', 'GDP_USD_Bn']), 'saved': True}

if __name__ == "__main__":
    import json as _json
    from pathlib import Path as _Path
    import sys as _sys
    if len(_sys.argv) != 3:
        raise SystemExit("usage: run.sh REQUEST_JSON RESULT_JSON")
    _request = _json.loads(_Path(_sys.argv[1]).read_text())
    _result = process_request(_request)
    _Path(_sys.argv[2]).write_text(_json.dumps(_result, allow_nan=False))
