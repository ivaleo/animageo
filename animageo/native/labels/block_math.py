"""Parse the restricted MathLive source used by formatted text blocks."""
from __future__ import annotations

import json
import re
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

MAX_FORMULA_LENGTH = 1000
MAX_FORMULA_DEPTH = 24


class FormulaError(ValueError):
    """Invalid formula source, with a zero-based Unicode code-point offset."""

    def __init__(self, message: str, index: int):
        super().__init__(message)
        self.index = index


@lru_cache(maxsize=1)
def _commands() -> dict:
    path = Path(__file__).with_name('block_commands.json')
    return json.loads(path.read_text(encoding='utf-8'))


_TOKEN = re.compile(r'\\(?:[A-Za-z]+|[^\r\n])|.', re.DOTALL)
_HTML = re.compile(r'<[!?]|</?[A-Za-z][\w:-]*(?:\s[^<>]*)?/?>')
_WHITESPACE = frozenset('\t\n\v\f\r \u00a0\u1680\u2000\u2001\u2002\u2003\u2004\u2005'
                        '\u2006\u2007\u2008\u2009\u200a\u2028\u2029\u202f\u205f\u3000\ufeff')
_ARGUMENT = frozenset('ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+-.,')
_LITERAL = _ARGUMENT | frozenset("*/=<>:;!?|'")
_GROUPS = {'{': ('}',), '(': (')', ']'), '[': (']', ')'), r'\{': (r'\}',)}
_CLOSERS = frozenset({'}', ')', ']', r'\}', r'\right'})
_SIZED_DELIMITERS = frozenset('()[]|.<>')


@dataclass(slots=True)
class _Atom:
    kind: str
    token: str
    args: tuple[tuple[_Atom, ...], ...] = ()
    pair: str = ''
    sup: tuple[_Atom, ...] = ()
    sub: tuple[_Atom, ...] = ()


class _Parser:
    def __init__(self, source):
        self.tokens = tuple((m.group(), m.start()) for m in _TOKEN.finditer(source)
                            if m.group() not in _WHITESPACE)
        self.end = len(source)
        self.pos = 0
        profile = _commands()
        self.symbols = frozenset(profile['symbols'])
        self.delimiters = frozenset(profile['delimiters'])
        self.spacing = frozenset(profile['spacing'])
        self.pairs = profile['pairs']
        self.arity = {name: arity for key, arity in [('unary', 1), ('binary', 2), ('radical', 1)]
                      for name in profile[key]}

    def peek(self):
        return self.tokens[self.pos] if self.pos < len(self.tokens) else ('', self.end)

    def take(self):
        item = self.peek()
        self.pos += 1
        return item

    def expression(self, depth=0, end=()):
        if depth > MAX_FORMULA_DEPTH:
            raise FormulaError(f'Formula has more than {MAX_FORMULA_DEPTH} nested parts.', self.peek()[1])
        items = []
        last = None
        while True:
            token, index = self.take()
            if not token or token in end:
                if not token and end:
                    raise FormulaError('Unclosed group or delimiter in formula.', index)
                if last is None:
                    raise FormulaError('Empty expression or argument.', index)
                return tuple(items), token
            if token in _CLOSERS:
                raise FormulaError('Unexpected closing delimiter in formula.', index)
            if (token.startswith('\\') and token[1:] in self.spacing) or token == '~':
                items.append(_Atom('space', token[1:] if token.startswith('\\') else ' '))
                continue
            if token == r'\placeholder':
                raise FormulaError('Fill all placeholders in the formula.', index)
            if token in ('^', '_'):
                name = 'sup' if token == '^' else 'sub'
                if last is None or getattr(last, name):
                    raise FormulaError('A base can have only one superscript and one subscript.', index)
                setattr(last, name, self.argument(depth))
            elif token == "'" and last is not None and not last.sup:
                # TeX's prime shorthand, possibly followed by an explicit power.
                prime = _Atom('command', 'prime')
                primes = [prime]
                while self.peek()[0] == "'":
                    self.take()
                    primes.append(prime)
                if self.peek()[0] == '^':
                    self.take()
                    primes.extend(self.argument(depth))
                last.sup = tuple(primes)
            elif token in _GROUPS:
                parts, closer = self.expression(depth + 1, _GROUPS[token])
                if token == '{':
                    last = _Atom('group', token, (parts,))
                else:
                    # Plain delimiters are single atoms and keep their normal
                    # size. Scripts following the group attach to its closer.
                    items.extend((_Atom('fence', token), *parts))
                    last = _Atom('fence', closer)
                items.append(last)
            else:
                last = self.atom(token, index, depth)
                items.append(last)

    def argument(self, depth):
        token, index = self.take()
        if token == '{':
            return self.expression(depth + 1, ('}',))[0]
        if token in _ARGUMENT:
            return (_Atom('literal', token),)
        if token.startswith('\\') and token[1:] in self.symbols:
            return (_Atom('command', token[1:]),)
        if token == r'\placeholder':
            raise FormulaError('Fill all placeholders in the formula.', index)
        if token.startswith('\\') and token[1:] not in self.arity and token[1:] not in self.spacing:
            raise FormulaError(f'Unsupported formula command {token!r}.', index)
        raise FormulaError('Expected a braced group or a single formula atom.', index)

    def delimiter(self):
        token, index = self.take()
        if token in _SIZED_DELIMITERS or (token.startswith('\\') and token[1:] in self.delimiters):
            return token
        raise FormulaError(r'Expected a delimiter after \left or \right.', index)

    def atom(self, token, index, depth):
        if token in _LITERAL:
            return _Atom('literal', token)
        if not token.startswith('\\'):
            raise FormulaError(f'Unsupported character {token!r} in formula.', index)
        name = token[1:]
        if name in self.symbols:
            return _Atom('command', name)
        if name in self.delimiters:
            return _Atom('fence', token)
        if name in self.arity:
            index_parts = ()
            if name == 'sqrt' and self.peek()[0] == '[':
                self.take()
                index_parts = self.expression(depth + 1, (']',))[0]
            args = tuple(self.argument(depth) for _ in range(self.arity[name]))
            return _Atom('function', name, args + ((index_parts,) if index_parts else ()))
        if name in self.pairs:
            left = self.delimiter()
            body, _ = self.expression(depth + 1, ('\\' + self.pairs[name],))
            return _Atom('sized', left, (body,), self.delimiter())
        raise FormulaError(f'Unsupported formula command {token!r}.', index)


def _parse(latex):
    if not isinstance(latex, str):
        raise FormulaError('Formula source must be a string.', 0)
    if len(latex) > MAX_FORMULA_LENGTH:
        raise FormulaError(f'Formula is limited to {MAX_FORMULA_LENGTH} characters.', MAX_FORMULA_LENGTH)
    markup = _HTML.search(latex)
    if markup:
        raise FormulaError('HTML markup is outside the formula profile.', markup.start())
    doubled = latex.find('^^')
    if doubled != -1:
        raise FormulaError('Invalid superscript marker.', doubled)
    return _Parser(latex).expression()[0]


def validate_text_formula(latex: str) -> str:
    """Return the unchanged source, or raise :class:`FormulaError`."""
    _parse(latex)
    return latex


def typeset_math(latex: str, display: bool = False):
    """Set the formula as advance, ascent, descent and glyphs in block em."""
    atoms = _parse(latex)
    from .block_math_layout import typeset
    return typeset(atoms, display)
