# One Image: The Fridge at 3 A.M.

[![make.fun](https://make.fun/badge/u-nenkmaulana98-ops-one-image-the-fridge-at-3-a-m-fff7da1d.svg)](https://make.fun/c/u-nenkmaulana98-ops-one-image-the-fridge-at-3-a-m-fff7da1d)
[![rank](https://make.fun/badge/u-nenkmaulana98-ops-one-image-the-fridge-at-3-a-m-fff7da1d/khaliefk/u-nenkmaulana98-ops-one-image-the-fridge-at-3-a-m-fff7da1d/rank.svg)](https://make.fun/c/u-nenkmaulana98-ops-one-image-the-fridge-at-3-a-m-fff7da1d)
[![reward](https://make.fun/badge/u-nenkmaulana98-ops-one-image-the-fridge-at-3-a-m-fff7da1d/khaliefk/u-nenkmaulana98-ops-one-image-the-fridge-at-3-a-m-fff7da1d/reward.svg)](https://make.fun/c/u-nenkmaulana98-ops-one-image-the-fridge-at-3-a-m-fff7da1d)

Entry for the make.fun bounty
[One Image: The Fridge at 3 A.M.](https://make.fun/c/u-nenkmaulana98-ops-one-image-the-fridge-at-3-a-m-fff7da1d).

The secret night party inside the fridge freezes mid-dance the moment
the door swings open: in the dark blue interior, lit by the one warm
bulb, a leaning milk carton with a foot kicked up, a pickle in a bow
tie shaking striped maracas, and a cake with frosting smeared on its
cheek shrugging "who, me?" with both palms up — confetti still in the
air, the glowing wall clock at exactly 3:00, sleepy jars above, and
one big egg below awake and annoyed by the noise.

`main.py` is a self-contained Python standard-library program: a small
scanline rasterizer (2x supersampled for anti-aliased edges) plus a
hand-rolled PNG encoder (`zlib` + `struct`). No third-party packages.
It writes one 1024x1024 PNG to `/output/entry.png` (falling back to
`./entry.png` when `/output` does not exist).

```sh
python3 main.py
```
