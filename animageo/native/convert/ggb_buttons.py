"""Read a single, declarative SetValue action. Never run or retain a script."""
from __future__ import annotations

from ..controls import control_problem
from .ggb_expr import MAX_CHARS, _Reader, _tokens


class _Action(_Reader):
    def number(self, signed=True):
        sign = self.take()[1] if signed and self.is_op('+', '-') else None
        kind, value = self.take()
        if kind != 'num':
            raise ValueError('expected a numeric constant')
        return -value if sign == '-' else value

    def read(self):
        if self.take() != ('name', 'SetValue'):
            raise ValueError('expected SetValue')
        self.expect('(')
        kind, target = self.take()
        if kind != 'name':
            raise ValueError('expected a named target')
        self.expect(',')
        cap = None
        if self.peek() in (('name', 'Min'), ('name', 'Max')) and self.is_op('(', k=1):
            cap = 'max' if self.take()[1] == 'Min' else 'min'
            self.expect('(')
        if self.peek() == ('name', target) and self.is_op('+', '-', k=1):
            self.take()
            sign = self.take()[1]
            delta = self.number(signed=False)
            action = {'kind': 'add', 'value': -delta if sign == '-' else delta}
        else:
            action = {'kind': 'set', 'value': self.number()}
        if cap:
            self.expect(',')
            action[cap] = self.number()
            self.expect(')')
        self.expect(')')
        if self.peek()[0] is not None:
            raise ValueError('additional command or trailing input')
        return target, action


def read_action(scripts):
    if len(scripts) != 1:
        return None
    script, = scripts
    if (script.tag != 'ggbscript' or set(script.attrib) != {'val'} or len(script)
            or (script.text or '').strip()):
        return None
    source = script.attrib['val']
    if len(source) > MAX_CHARS or len(source.splitlines()) != 1:
        return None
    try:
        return _Action(_tokens(source), {}).read()
    except ValueError:
        return None


def _attach(entry, by_name, doc, duplicates):
    info = entry['info']
    parsed = info.get('button_action')
    if (not parsed or entry['category'] != 'interactive' or info.get('show_object') is not True
            or 'condition' in info or 'dynamic_caption' in info or entry['name'] in duplicates):
        return False
    target, action = parsed
    row = by_name.get(target)
    if (row is None or target in duplicates or row['category'] != 'editable' or not row['free']
            or row['info']['type'] != 'numeric' or row['info'].get('script')
            or row['info'].get('command') or len(row['native_ids']) != 1):
        return False
    eid, = row['native_ids']
    previous = doc['appearance'].get(eid, {}).get('control', {})
    button = {'name': entry['name'], 'label': info.get('caption') or entry['name'], 'action': action}
    group = {'kind': 'buttons', 'buttons': [*previous.get('buttons', ()), button]}
    if control_problem(doc, eid, group):
        return False
    doc['appearance'].setdefault(eid, {})['control'] = group
    entry['control'] = {'kind': 'button', 'target': eid}
    return True


def bind_buttons(doc, entries, scan):
    """Keep unmapped scripts in the report and preserve source button order."""
    by_name = {e['name']: e for e in entries}
    duplicates = set(scan.get('duplicates', ()))
    transferred = set()
    warnings = []
    for entry in entries:
        if entry['info']['type'] != 'button' or not entry['info'].get('script'):
            continue
        if _attach(entry, by_name, doc, duplicates):
            transferred.add(entry['name'])
        else:
            warnings.append({'code': 'button_action_dropped', 'ggb_name': entry['name'],
                             'detail': 'The button or its action cannot be represented as a numeric control.'})
    dropped = scan['dropped']
    if transferred:
        pending = [n for n in dropped['script'] if n not in transferred]
        if pending:
            dropped['script'] = pending
        else:
            del dropped['script']
    return warnings


def button_problems(elements, document):
    """Match every button to exactly one retained group, in both directions."""
    controls = {}
    numbers = {eid for e in elements if e.get('ggb_type') == 'numeric' and e['category'] == 'editable'
               for eid in e['native_ids']}
    for eid, app in (document or {}).get('appearance', {}).items():
        if not isinstance(app, dict) or 'control' not in app:
            continue
        control = app['control']
        if problem := control_problem(document, eid, control):
            yield f'{eid}: {problem}'
            continue
        if control['kind'] == 'buttons':
            if eid not in numbers:
                yield f'{eid}: missing numeric button target'
            for button in control['buttons']:
                name = button['name']
                if name in controls:
                    yield f'{name}: ambiguous button target'
                controls[name] = eid
    for e in elements:
        if 'control' not in e:
            continue
        target = controls.pop(e['ggb_name'], None)
        if (not target or e['category'] != 'interactive' or e.get('ggb_type') != 'button'
                or e['control'] != {'kind': 'button', 'target': target}):
            yield f'{e["ggb_name"]}: button control does not match its native target'
    if controls:
        yield 'missing button controls in the report'
