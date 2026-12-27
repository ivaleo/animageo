# `number.bounded_angle` — free angle with linked bounds

Registry 1.17 · group `number` · beta · see [kernel.md](../kernel.md).

| | |
|---|---|
| inputs | `min: number`, `max: number`, at least one supplied |
| params | optional positive `step` |
| free input | `angle` |
| output | `number: number`, unit `angle` |
| undefined | `invalid_parameter`, `upstream` |

Use radians for the input, the step and both bounds. The same dependency,
clamping and commit rules as [number.bounded](number.bounded.md) apply.
There is no angular wraparound. Like [number.angle](number.angle.md),
this operation takes an input of the form `{"kind": "angle", "value": 1.2}`.
