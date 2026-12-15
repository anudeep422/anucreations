# Susthira Music Studio

Rule-based music generator: **no AI**. Music-theory rules compose the notes,
real recorded instrument samples (FluidR3 GM SoundFont, MIT licence) play them,
and a mixing/mastering chain finishes the track. Same seed = same music.

## Use
- **Colab:** open `Susthira_Music_Studio.ipynb`, run cell 1, then cell 2 (meditation), 3 (song), 4 (relaxing piano), 5 (kids) or 6 (epic adventure orchestra).
- **Command line:**
  ```
  apt-get install -y fluidsynth fluid-soundfont-gm ffmpeg
  pip install -r requirements.txt
  python -m susthira meditation --seed 7 --raga yaman --tonic C# --minutes 3
  python -m susthira song --seed 3 --mood romantic --tonic D --minutes 2
  ```
  Output goes to `output/` as WAV, MP3, MIDI and a JSON project file.

## Layers
| Layer | Modules |
|---|---|
| Core (any music) | `model` `theory` `rng` `instruments` `performer` `render` `mixer` `export` `textures` |
| Styles (plug-ins) | `styles/meditation.py`, `styles/song.py`, `styles/relaxing.py`, `styles/kids.py`, `styles/adventure.py`, `styles/fusion.py`, `styles/shiva.py`, `styles/fantasy.py`, `styles/village.py`, registered in `styles/__init__.py` |

A style is a module with `compose(rng, **options) -> Piece`. Adding a genre
means adding a style; the core does not change.

## Playlist mode (long videos)
```
python -m susthira.playlist relaxing --minutes 60 --seed 1 --image cover.jpg
```
Writes `*.wav`, `*.mp3`, `*_tracklist.txt` (timestamps to paste into the YouTube
description as chapters) and, with `--image`, a 1080p still-image `*.mp4`.
Every piece gets its own seed and variations (key, scale, tempo, instruments);
add options such as `--key B` to keep them all the same.

## Real instruments (recommended)
```
python -m susthira.samplelib install
```
Downloads the ready-made pack (~260 MB, GitHub release `samples-v1`, published
automatically by the Create music workflow); if it is not there yet, or with `--build`, it
downloads only the needed folders of **VSCO 2 Community Edition** and **VCSL**
by Versilian Studios (both CC0 / public domain, free for commercial use) and
builds a local library (~250 MB, in `~/.cache/susthira/samples`): Steinway grand
piano, violin/viola/cello sections, solo violin, double bass, tremolo,
pizzicato, harp, flute, trumpet, French horn, trombone, tuba, xylophone,
marimba, glockenspiel and tubular bells. When installed, these replace the
FluidR3 versions automatically; drums, choir, sitar and pads stay on FluidR3.
Please credit: "Instrument samples: VSCO 2 CE and VCSL by Versilian Studios".

## Music videos with rolling images
```
python -m susthira.video music.mp3 video.mp4 --style relaxing --title "Quiet Garden" [--images my_pictures/]
```
Each picture slowly zooms and drifts and fades into the next (1080p, 24 fps).
Without `--images`, scenery is painted by code for the style (`scenes.py`: sunset
mountains, moonlit night, sea, desert, misty forest, Milky Way, lotus lake).
The Create music workflow makes this MP4 for every track (option "video"), and
uses a folder of your pictures from `images/` when you name it.

## Nature sounds (rain, thunder, waves)
`generate(..., nature="rain")` (also `light_rain`, `heavy_rain`, `rain_thunder`,
`waves`) puts a nature sound under the music, 12 dB quieter by default
(`nature_level`). It is made by code (`nature.py`), starts before the music and
fades out after it, and runs continuously under whole playlists. In Create music
choose it in the "Nature sound" box.
