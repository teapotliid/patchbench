"""Read-only HTTP mapping for an employee record; values are fetched on demand."""

from collections.abc import Mapping
import json
from urllib.parse import quote
from urllib.request import urlopen


class FieldRecord(Mapping):
    def __init__(self, base_url):
        self.base_url = base_url.rstrip("/")

    def _get(self, suffix):
        with urlopen(self.base_url + suffix, timeout=5) as response:
            return json.load(response)

    def __getitem__(self, key):
        return self._get("/fields/" + quote(str(key), safe=""))["value"]

    def __iter__(self):
        return iter(self._get("/fields")["keys"])

    def __len__(self):
        return len(self._get("/fields")["keys"])
