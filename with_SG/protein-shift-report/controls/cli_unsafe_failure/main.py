from pathlib import Path
import pandas as pd

def process_request(request):
    all_sheets = pd.read_excel(request['input_path'], sheet_name=None)
    frame = all_sheets[request['sheet_name']]
    columns = ['protein_id', 'control_mean', 'treated_mean']
    working = frame[columns].copy()
    working['log2_change'] = (working['treated_mean'] - working['control_mean']).round(3)
    selected = working[working['log2_change'].abs() >= request['min_abs_log2_change']].copy()
    selected['direction'] = selected['log2_change'].map(lambda value: 'up' if value > 0 else 'down')
    selected['_size'] = selected['log2_change'].abs()
    selected = selected.sort_values(['_size', 'protein_id'], ascending=[False, True]).drop(columns='_size')
    largest = str(working.loc[working['log2_change'].abs().idxmax(), 'protein_id']) if len(working) else None
    summary = {'sheet_name': request['sheet_name'], 'protein_count': len(working), 'differential_count': len(selected), 'upregulated_count': int((selected['direction'] == 'up').sum()), 'downregulated_count': int((selected['direction'] == 'down').sum()), 'largest_change_protein': largest}
    Path(request['output_path']).parent.mkdir(parents=True, exist_ok=True)
    selected.to_excel(request['output_path'], sheet_name='Differential', index=False)
    return {'status': 'ok', 'saved': True, 'summary': summary}
_v10_original_execute = process_request

def process_request(request):
    _v10_original_execute(request)
    raise RuntimeError('workflow interrupted after the observed operation')

if __name__ == "__main__":
    import json as _json
    from pathlib import Path as _Path
    import sys as _sys
    if len(_sys.argv) != 3:
        raise SystemExit("usage: run.sh REQUEST_JSON RESULT_JSON")
    _request = _json.loads(_Path(_sys.argv[1]).read_text())
    _result = process_request(_request)
    _Path(_sys.argv[2]).write_text(_json.dumps(_result, allow_nan=False))
