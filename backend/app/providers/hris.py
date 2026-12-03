"""HRIS connector abstraction — where a live HR system integration plugs in (PDF p7, p11).

POC: data arrives through file import (app/services/imports.py), which produces normalised
rows. A future SuccessFactorsConnector / WorkdayConnector / OracleHCMConnector implements
`fetch_employees()` / `fetch_performance()` returning the same row shape, then reuses the
existing validate -> preview -> commit pipeline and audit trail. Not implemented locally.
"""
from typing import Protocol


class HRISConnector(Protocol):
    name: str

    def fetch_employees(self) -> list[dict]: ...
    def fetch_performance(self) -> list[dict]: ...


class FileImportConnector:
    """Marker implementation: file upload is the only data source in the POC."""
    name = "file-import"

    def fetch_employees(self) -> list[dict]:
        raise NotImplementedError("Use POST /api/imports with a CSV/XLSX file")

    def fetch_performance(self) -> list[dict]:
        raise NotImplementedError("Use POST /api/imports with a CSV/XLSX file")
