import hashlib
import json
from typing import Any


def validate_and_deduplicate(records: list[dict[str, Any]]) -> dict[str, Any]:
    """Remove duplicate/invalid-label records and compute SHA-256 dataset lineage."""
    seen: set[str] = set()
    cleaned: list[dict[str, Any]] = []
    duplicates = 0
    invalid_labels = 0

    for rec in records:
        url = str(rec.get('url', '')).strip().lower()
        label = rec.get('label')
        if label not in (0, 1):
            invalid_labels += 1
            continue
        if not url or url in seen:
            duplicates += 1
            continue
        seen.add(url)
        cleaned.append({'url': url, 'label': int(label)})

    lineage_hash = hashlib.sha256(json.dumps(cleaned, sort_keys=True).encode('utf-8')).hexdigest()
    positives = sum(1 for r in cleaned if r['label'] == 1)
    return {
        'records': cleaned,
        'total_valid': len(cleaned),
        'duplicates_removed': duplicates,
        'invalid_labels_removed': invalid_labels,
        'positive_ratio': round(positives / len(cleaned), 4) if cleaned else 0.0,
        'lineage_sha256': lineage_hash,
    }
