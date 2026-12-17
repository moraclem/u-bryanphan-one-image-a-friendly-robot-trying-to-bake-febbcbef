# Tiny Robot, Giant Sagging Loaf: Leaning Hard to Counterbalance a Lopsided Sourdough Twice Its Size

[![make.fun](https://make.fun/badge/u-bryanphan-one-image-a-friendly-robot-trying-to-bake-febbcbef.svg)](https://make.fun/bounty/u-bryanphan-one-image-a-friendly-robot-trying-to-bake-febbcbef)
[![rank](https://make.fun/badge/u-bryanphan-one-image-a-friendly-robot-trying-to-bake-febbcbef/moraclem/u-bryanphan-one-image-a-friendly-robot-trying-to-bake-febbcbef/rank.svg)](https://make.fun/bounty/u-bryanphan-one-image-a-friendly-robot-trying-to-bake-febbcbef/leaderboard)
[![reward](https://make.fun/badge/u-bryanphan-one-image-a-friendly-robot-trying-to-bake-febbcbef/moraclem/u-bryanphan-one-image-a-friendly-robot-trying-to-bake-febbcbef/reward.svg)](https://make.fun/bounty/u-bryanphan-one-image-a-friendly-robot-trying-to-bake-febbcbef)

A tiny kitchen robot, white with flour from antenna to boots, braces its
little legs and leans against the weight of a giant sourdough loaf that
sags far down on one side. The loaf is roughly twice the robot's size;
the robot could not be prouder. Steam curls off the scored, speckled
crust while flour drifts across the wooden counter.

## How it is made

`main.py` uses only the Python standard library. A small scanline
rasterizer paints soft-shaded ellipses, capsules and polygons into an
RGB buffer — the loaf is a union of overlapping domes under one shared
light so its droop reads as a single baked mass — then a hand-written
PNG encoder (per-row filter choice plus zlib) writes the picture.
No image assets, no third-party packages, fully deterministic.

## Run

```sh
python3 main.py
```

Writes `/output/entry.png`, exactly 1024x1024, in a few seconds.
The output directory is created if it does not exist yet.
