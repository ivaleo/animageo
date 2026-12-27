"""Schedule classic commands and source definitions on one dependency graph."""

from __future__ import annotations

from dataclasses import dataclass

from ..document import cyclic_operations
from ..kernel.evaluate import _order
from .keys import KeyMaker


@dataclass
class _Producer:
    outputs: tuple
    command: object = None
    free: bool = False


def _references(ctx, node):
    """Include fallback definitions as well as the classic command's helpers."""
    if node.command is not None:
        yield from (v for v in node.command.inputs if isinstance(v, str))
    for name in node.outputs:
        if node.free and name in ctx.slider_refs:
            yield from ctx.slider_refs[name].values()
        if name in ctx.functions:
            from .ggb_function import source_ref_names
            function = ctx.functions[name]
            if function.call:
                yield function.call.base
            yield from source_ref_names(function.call or function, ctx)
        elif name in ctx.formulas:
            yield from ctx.formulas[name][1]
        if name in ctx.typed_formulas:
            yield from ctx.typed_formulas[name][1]
        if name in ctx.function_points:
            yield ctx.function_points[name][0]
        if name in ctx.locus_points:
            yield from (x for x in ctx.locus_points[name] if isinstance(x, str))
        if name in ctx.angle_formulas and ctx.angle_formulas[name][0] != 'error':
            yield from ctx.angle_formulas[name][1]


def _producers(builder):
    """Keep a recovered command in place of the entire classic output group."""
    from .construction import AXES
    ctx, constr = builder.ctx, builder.constr
    recovered = {name for cmd in ctx.source_commands for name in cmd.outputs}
    commands = []
    produced = set()
    for i, cmd in enumerate([*constr.commands, *ctx.source_commands]):
        outputs = tuple(str(getattr(o, 'name', o)) for o in cmd.outputs if str(getattr(o, 'name', o)))
        if not outputs or (i < len(constr.commands) and recovered.intersection(outputs)):
            continue
        commands.append(_Producer(outputs, cmd))
        produced.update(outputs)
    formulas = (set(ctx.formulas) | set(ctx.functions) | set(ctx.function_points)
                | set(ctx.typed_formulas) | set(ctx.typed_errors) | set(ctx.locus_points))
    free = dict.fromkeys(obj.name for obj in [*constr.elements, *constr.vars]
                         if obj.name not in AXES and obj.name not in produced and obj.name not in formulas)
    nodes = [_Producer((name,), free=True) for name in free]
    nodes.extend(commands)
    nodes.extend(_Producer((name,)) for name in sorted(formulas - produced))
    # Sorting before assigning graph indices gives Kahn's queue a stable tie
    # breaker. Helpers without an XML position retain their construction order.
    def priority(node):
        return min(ctx.order.get(n, -1 if ctx.prefix == 'ggb' and KeyMaker.is_phantom(n) else 10**6)
                   for n in node.outputs)

    return sorted(nodes, key=priority)


def populate(builder):
    """Build each producer once. A cycle blocks only its own downstream graph."""
    nodes = _producers(builder)
    producer = {}
    for index, node in enumerate(nodes):
        for name in node.outputs:
            producer.setdefault(name, index)
    ctx = builder.ctx
    refs = [list(dict.fromkeys(_references(ctx, node))) for node in nodes]
    deps = {i: {producer[n] for n in names if n in producer} for i, names in enumerate(refs)}
    cyclic = cyclic_operations(deps)
    for i in _order(list(deps), deps, cyclic):
        node = nodes[i]
        missing = next((ctx.missing_refs[n] for n in node.outputs if n in ctx.missing_refs), None)
        if i in cyclic or missing:
            code = 'dependency_cycle' if i in cyclic else 'missing_reference'
            detail = 'Cyclic construction dependency' if i in cyclic else f'Missing input {missing[:200]}'
            for name in node.outputs:
                builder.record(name, key=builder.key_for(name), command=getattr(node.command, 'name', 'Expression'),
                               inputs=refs[i], status='untranslated', reason='parse_error', detail=detail)
                if name in ctx.display:
                    builder.warnings.append({'name': name, 'code': code, 'detail': detail})
        elif node.free:
            builder.free_object(node.outputs[0])
        elif node.command is not None:
            builder.command(node.command)
        else:
            builder.source_definition(node.outputs[0])
