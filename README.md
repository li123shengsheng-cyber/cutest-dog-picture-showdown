[![make.fun · u-mfnakmal-cutest-dog-picture-showdown-8c1cf79d](https://make.fun/badge/u-mfnakmal-cutest-dog-picture-showdown-8c1cf79d.svg?ref=nct8f6hz)](https://make.fun/bounty/u-mfnakmal-cutest-dog-picture-showdown-8c1cf79d?utm_source=github&utm_medium=readme&utm_campaign=u-mfnakmal-cutest-dog-picture-showdown-8c1cf79d)
[![rank](https://make.fun/badge/u-mfnakmal-cutest-dog-picture-showdown-8c1cf79d/li123shengsheng-cyber/cutest-dog-picture-showdown/rank.svg?ref=nct8f6hz)](https://make.fun/bounty/u-mfnakmal-cutest-dog-picture-showdown-8c1cf79d/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=u-mfnakmal-cutest-dog-picture-showdown-8c1cf79d)
[![reward](https://make.fun/badge/u-mfnakmal-cutest-dog-picture-showdown-8c1cf79d/li123shengsheng-cyber/cutest-dog-picture-showdown/reward.svg?ref=nct8f6hz)](https://make.fun/bounty/u-mfnakmal-cutest-dog-picture-showdown-8c1cf79d?utm_source=github&utm_medium=readme&utm_campaign=u-mfnakmal-cutest-dog-picture-showdown-8c1cf79d)

# Cutest Dog Picture Showdown

Entry for the [Cutest Dog Picture Showdown](https://make.fun/bounty/u-mfnakmal-cutest-dog-picture-showdown-8c1cf79d) bounty on make.fun.

## The picture

A golden retriever puppy sits in the grass on a bright morning, head tilted
just a little, big sparkly eyes looking up at an orange butterfly fluttering
past, tongue out in a happy pant. Its red ball lies forgotten in the grass
beside it, and little wildflowers dot the lawn. One clear subject, warm
light, a small story — the moment a puppy forgets its ball because a
butterfly is more interesting.

## How it is made

`main.py` draws the picture entirely in code — pure Python standard library,
no Pillow, no numpy, no network, no files read. It ships its own tiny
scanline rasterizer (filled ellipses, smooth Catmull-Rom blob polygons,
thick polylines, soft alpha blends) and its own PNG encoder (`zlib` +
`struct`). The picture is drawn at 2x supersampling and averaged down to
1024x1024 for smooth edges.

Run it:

```sh
python3 main.py
```

It writes the picture to `/output/entry.png` (or `entry.png` in the current
directory if `/output` is not writable; set `OUTPUT_PATH` to choose a
location). Runtime is about 8 seconds. Output is fully deterministic: no
randomness, no clock — repeated runs produce byte-identical PNGs.

## Files

- `main.py` — the generator (entrypoint)
- `entry.png` — the generated picture (1024x1024, ~34 KB)
- `LICENSE` — MIT
