import re
from collections import defaultdict

from baserow.contrib.database.table.operations import (
    ListRowsDatabaseTableOperationType,
)
from baserow.core.handler import CoreHandler

# Patterns used to detect potentially sensitive data in the field values.
# They are intentionally simple heuristics, not a full PII classifier.
SENSITIVE_PATTERNS = {
    "email": re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+"),
    "phone_number": re.compile(r"(?<!\d)(?:\+?\d[\d .-]{8,14}\d)(?!\d)"),
    "credit_card": re.compile(r"(?<!\d)(?:\d[ -]?){13,16}(?!\d)"),
    "iban": re.compile(r"\b[A-Z]{2}\d{2}[A-Z0-9]{10,30}\b"),
}

SCANNABLE_FIELD_TYPES = {
    "text",
    "long_text",
    "email",
    "phone_number",
    "url",
    "formula",
}


def mask_value(value: str) -> str:
    """
    Masks a matched value so the scan result doesn't expose the sensitive data itself.
    """

    value = str(value)
    if len(value) <= 4:
        return "*" * len(value)
    return value[:2] + "*" * (len(value) - 4) + value[-2:]


class DataScanner:
    def scan_table(self, user, table, limit: int = 500):
        """
        Scans the rows of the table for potentially sensitive data and returns,
        per field, the detected types with their occurrence count and masked
        samples.

        :param user: The user on whose behalf the scan is done.
        :param table: The table to scan.
        :param limit: The maximum number of rows to scan.
        :return: A dict with the findings per field and the number of scanned rows.
        """

        CoreHandler().check_permissions(
            user,
            ListRowsDatabaseTableOperationType.type,
            workspace=table.database.workspace,
            context=table,
        )

        model = table.get_model()
        field_objects = [
            field_object
            for field_object in model._field_objects.values()
            if field_object["type"].type in SCANNABLE_FIELD_TYPES
        ]

        findings = defaultdict(
            lambda: defaultdict(lambda: {"count": 0, "samples": []})
        )
        scanned = 0

        for row in model.objects.all()[:limit]:
            scanned += 1
            for field_object in field_objects:
                value = getattr(row, field_object["name"], None)
                if not value:
                    continue
                value = str(value)
                for pattern_type, pattern in SENSITIVE_PATTERNS.items():
                    match = pattern.search(value)
                    if match:
                        entry = findings[field_object["field"].id][pattern_type]
                        entry["count"] += 1
                        if len(entry["samples"]) < 3:
                            entry["samples"].append(mask_value(match.group(0)))

        return {
            "scanned_rows": scanned,
            "fields": [
                {
                    "field_id": field_id,
                    "types": [
                        {
                            "type": pattern_type,
                            "count": entry["count"],
                            "samples": entry["samples"],
                        }
                        for pattern_type, entry in types.items()
                    ],
                }
                for field_id, types in findings.items()
            ],
        }
