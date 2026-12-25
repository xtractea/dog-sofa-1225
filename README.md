# It Was Already Like That

[![make.fun · u-bryanphan-one-image-dog-pretending-it-never-touched-d6a9d5c1](https://make.fun/badge/u-bryanphan-one-image-dog-pretending-it-never-touched-d6a9d5c1.svg)](https://make.fun/bounty/u-bryanphan-one-image-dog-pretending-it-never-touched-d6a9d5c1)
[![rank](https://make.fun/badge/u-bryanphan-one-image-dog-pretending-it-never-touched-d6a9d5c1/xtractea/dog-sofa-1225/rank.svg)](https://make.fun/bounty/u-bryanphan-one-image-dog-pretending-it-never-touched-d6a9d5c1/leaderboard)
[![reward](https://make.fun/badge/u-bryanphan-one-image-dog-pretending-it-never-touched-d6a9d5c1/xtractea/dog-sofa-1225/reward.svg)](https://make.fun/bounty/u-bryanphan-one-image-dog-pretending-it-never-touched-d6a9d5c1)

A golden retriever sits bolt upright in the middle of a sofa that has
clearly exploded — torn cushions, stuffing boiling out of the back, white
fluff drifting through the air and piled on the rug. One heroic tuft is
perched on his head like a tiny chef hat, a strand dangles from his ear,
and his eyes slide hard to the left, away from the evidence. He has never
touched that sofa in his life.

Painted procedurally with nothing but the Python standard library:
signed-distance brushes (ellipses, capsules, polygons, smoothed curves)
give anti-aliased edges without Pillow or any imaging package. The output
is fully deterministic — no randomness, no clock, no environment reads
affect the picture.

## Run

```sh
python3 main.py
```

Writes `entry.png` (1024×1024). The writer is best-effort: it tries
`/output/entry.png`, then `entry.png` in the working directory, then
`/tmp/entry.png`, and always exits 0 once the painting is rendered.
