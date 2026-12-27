# `number.bounded` — free number with linked bounds

Registry 1.17 · group `number` · beta · see [kernel.md](../kernel.md).

| | |
|---|---|
| inputs | `min: number`, `max: number`, at least one supplied |
| params | optional positive `step` |
| free input | `number` |
| output | `number: number`, unit `scalar` |
| undefined | `invalid_parameter`, `upstream` |

Each bound is a numeric literal or a reference to a number. A linked
geometric angle supplies a [measure.angle](measure.angle.md) in radians.
A bound may itself depend on other inputs. It participates in dependency
ordering and cycle checks. A temporarily undefined limit leaves that end
open. The opposite limit still applies. When both limits are undefined,
use the input unchanged. A bound whose state is `error` or `unsupported`
still propagates that state to the slider.
If the lower bound exceeds the upper bound, or the step is nonpositive, the
result is `invalid_parameter`.

Clamp the stored input value to the inclusive interval. Missing limits
leave that end open. The step is an editing hint and never rounds values
during evaluation. Ordinary [number.free](number.free.md) sliders with
literal bounds keep their earlier contract.

## Committing a change

Evaluation and timeline sampling are pure functions of their inputs.
When a user confirms an edit, merge any extra updates into the same
transaction, before recording it for undo.

```python
updates = dict(proposed)
updates.update(native.bounded_inputs(document, inputs=proposed))
```

The function returns only bounded inputs changed by clamping. An undefined
result leaves the input untouched. If the maximum shrinks from 5 to 3 while
the input is 4, the evaluation gives 3. Saving the extra update keeps the
slider at 3 when the maximum returns to 5. A preview without a committed
update gives 4 again.
