"""User-editable keyboard bindings. Gameplay keys are independent of service keys."""
import json
from pathlib import Path

DEFAULTS = {
    'up': 'a', 'down': 'z', 'reverse': 'left alt', 'fire': 'return',
    'thrust': 'right shift', 'smart_bomb': 'right ctrl', 'hyperspace': 'space',
}
ACTIVE = ('up', 'down', 'reverse', 'fire', 'thrust')
RESERVED = ('escape', 'f3', 'f4', 'f5', 'f6', 'f11', 'f12')
# Explicit constants avoid ambiguity between left/right modifier keys.
SPECIAL = {'left alt': 'K_LALT', 'right alt': 'K_RALT',
           'left ctrl': 'K_LCTRL', 'right ctrl': 'K_RCTRL',
           'left shift': 'K_LSHIFT', 'right shift': 'K_RSHIFT',
           'return': 'K_RETURN', 'space': 'K_SPACE', 'escape': 'K_ESCAPE'}
ALIASES = {'enter': 'return', 'esc': 'escape', 'left control': 'left ctrl',
           'right control': 'right ctrl'}

def load_bindings(path):
    """Read optional overrides; missing file uses default layout."""
    path = Path(path)
    if not path.exists():
        return DEFAULTS.copy()
    data = json.loads(path.read_text(encoding='utf-8-sig'))
    if not isinstance(data, dict):
        raise ValueError('controls must be a JSON object')
    result = DEFAULTS.copy()
    for action, name in data.items():
        if action not in DEFAULTS:
            raise ValueError(f'unknown control: {action}')
        if not isinstance(name, str) or not name.strip():
            raise ValueError(f'{action}: expected a keyboard key name')
        name = ' '.join(name.lower().split())
        result[action] = ALIASES.get(name, name)
    return result

def resolve_bindings(pg, names):
    def code(name):
        return getattr(pg, SPECIAL[name]) if name in SPECIAL else pg.key.key_code(name)
    reserved = {code(name) for name in RESERVED}
    result = {}
    for action, name in names.items():
        try:
            key = code(name)
        except (ValueError, KeyError, AttributeError) as exc:
            raise ValueError(f'{action}: unknown key {name!r}') from exc
        if key in reserved:
            raise ValueError(f'{action}: {name!r} is reserved for a system shortcut')
        if key in result.values():
            raise ValueError(f'{action}: {name!r} is already assigned to another action')
        result[action] = key
    return result

def flight_inputs(pressed, bindings, special=False, reverse_alternate=None):
    actions=ACTIVE+('smart_bomb','hyperspace') if special else ACTIVE
    result={action: bool(pressed[bindings[action]]) for action in actions}
    if reverse_alternate is not None:
        result['reverse'] |= bool(pressed[reverse_alternate])
    return result
