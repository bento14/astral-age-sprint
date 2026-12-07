# Astral Age Sprint: One Minute of Star Magic

[![Astral Age Sprint](https://make.fun/badge/u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c.svg)](https://make.fun/competitions/u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c)
[![Rank](https://make.fun/badge/u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c/bento14/astral-age-sprint/rank.svg)](https://make.fun/competitions/u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c)
[![Reward](https://make.fun/badge/u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c/bento14/astral-age-sprint/reward.svg)](https://make.fun/competitions/u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c)

A 60-second vertical pilot for an 80s New Age space magic fantasy series,
made entirely by this repository's own program: original visuals, original
characters, original sound. Nothing borrowed, no real people, no downloaded
media.

## The video

`video.mp4` — 1080x1920, 60 seconds, H.264 + AAC. Eight shots, one per
still on the sheet:

1. A hooded traveller on a ridge under a ringed planet — "ASTRAL AGE"
2. A chrome monolith crowned by a floating sigil ring
3. A giant glowing sigil gate, rays fanning out
4. A field of glowing crystals under a teal nebula
5. A giant chrome sphere with orbiting rings and floating shards
6. A bridge of light across a starry chasm
7. A nebula vortex spiralling into a bright core
8. The traveller returns, facing a rising portal sun

The hooded traveller opens the pilot and closes it. Nebula skies, chrome
geometry, glowing sigils and synth pads throughout — airbrushed colour and
light, a sense of wonder.

## How it was made

`generate.py` renders all eight shots with PIL + numpy (procedural nebula
clouds, starfields, chrome gradients, glowing sigil rings, a hand-drawn
hooded-traveller silhouette), then assembles them with ffmpeg: a slow zoom
on each shot, 0.5 s crossfades, fade in/out. The soundtrack is synthesised
with ffmpeg `aevalsrc` — detuned sine-partial pads moving through four
chords (Am9, Fmaj7, Cmaj7, Gadd9) over a low drone, with echo for space.

Regenerate everything (needs Python 3 with PIL + numpy, and ffmpeg):

```sh
python3 generate.py
```

That rewrites `shot-*.png` and `video.mp4` in this directory.

`keyframes.jpg` is the 8-still sheet made from `video.mp4` with the exact
commands from the competition rules (one still per eighth of the video,
tiled 4x2, 1004x886). `main.py` (stdlib only) copies it to
`/output/entry.png` for the make.fun gate.

## Files

- `video.mp4` — the entry video (plain file, not Git LFS)
- `keyframes.jpg` — the 8-still sheet the judge sees
- `generate.py` — the program that made the video
- `main.py` — the make.fun entrypoint (copies the sheet to /output/entry.png)
- `LICENSE` — MIT
