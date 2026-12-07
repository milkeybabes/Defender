"""Persistent Defender CMOS-style Hall of Fame tables.

Only high-score data is stored in this release. A future operator-settings
section may share this same JSON file without changing the score format.
"""
import json
import os
import tempfile
from pathlib import Path

SCHEMA_VERSION = 1


def _validate_rows(value):
    if not isinstance(value, list) or len(value) != 8:
        raise ValueError('each Hall of Fame table must contain eight entries')
    rows = []
    for record in value:
        if (not isinstance(record, list) or len(record) != 2 or
                not isinstance(record[0], str) or len(record[0]) != 3 or
                not all(ch == ' ' or 'A' <= ch <= 'Z' for ch in record[0]) or
                type(record[1]) is not int or not 0 <= record[1] <= 99999999):
            raise ValueError('invalid Hall of Fame entry')
        rows.append((record[0], record[1]))
    if any(rows[i][1] < rows[i + 1][1] for i in range(7)):
        raise ValueError('Hall of Fame scores must be sorted descending')
    return rows


def load_tables(path):
    """Return (today, all_time), or None if the file is absent.

    Malformed files raise ValueError rather than silently replacing scores.
    """
    path = Path(path)
    try:
        with path.open('r', encoding='utf-8') as handle:
            data = json.load(handle)
    except FileNotFoundError:
        return None
    except (json.JSONDecodeError, UnicodeError) as e:
        raise ValueError('invalid JSON score data') from e
    if not isinstance(data, dict) or data.get('schema_version') != SCHEMA_VERSION:
        raise ValueError('unsupported score-file schema')
    tables = data.get('high_scores')
    if not isinstance(tables, dict):
        raise ValueError('missing high_scores section')
    return _validate_rows(tables.get('today')), _validate_rows(tables.get('all_time'))


def save_tables(path, today, all_time):
    """Atomically replace the score file, leaving a previous file intact on failure.

    Existing non-score sections are retained for the future operator settings.
    """
    path = Path(path)
    data = {'schema_version': SCHEMA_VERSION}
    try:
        with path.open('r', encoding='utf-8') as handle:
            old = json.load(handle)
        if isinstance(old, dict) and old.get('schema_version') == SCHEMA_VERSION:
            data.update(old)
    except FileNotFoundError:
        pass
    # Do not silently overwrite invalid existing files.
    data['schema_version'] = SCHEMA_VERSION
    data['high_scores'] = {
        'today': [list(r) for r in _validate_rows([list(r) for r in today])],
        'all_time': [list(r) for r in _validate_rows([list(r) for r in all_time])],
    }
    temp = None
    try:
        with tempfile.NamedTemporaryFile(mode='w', encoding='utf-8', dir=path.parent,
                                         prefix='.defender_scores_', suffix='.tmp',
                                         delete=False) as handle:
            temp = Path(handle.name)
            json.dump(data, handle, indent=2, ensure_ascii=True)
            handle.write('\n')
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temp, path)
    finally:
        if temp is not None:
            temp.unlink(missing_ok=True)
