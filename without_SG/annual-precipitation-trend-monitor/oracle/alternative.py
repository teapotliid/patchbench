import json
import math
import statistics
from collections import Counter
from pathlib import Path
import pandas as pd


def execute_case(request):
    frame = pd.read_csv(request["input_path"])
    values = frame.sort_values("Year")["Precipitation"].tolist()
    n = len(values)
    score = sum(
        (values[j] > values[i]) - (values[j] < values[i])
        for i in range(n)
        for j in range(i + 1, n)
    )
    tie_term = sum(t * (t - 1) * (2 * t + 5) for t in Counter(values).values())
    variance = (n * (n - 1) * (2 * n + 5) - tie_term) / 18
    z = (score - (1 if score > 0 else -1)) / math.sqrt(variance) if score else 0.0
    p = math.erfc(abs(z) / math.sqrt(2))
    slope = statistics.median(
        (values[j] - values[i]) / (j - i) for i in range(n) for j in range(i + 1, n)
    )
    trend = "no trend" if p >= 0.05 else ("increasing" if z > 0 else "decreasing")
    result = {"slope": float(slope), "p_value": float(p), "trend": trend}
    with open(request["output_path"], "w", encoding="utf-8") as handle:
        json.dump(result, handle)
    return result
