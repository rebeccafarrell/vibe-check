# Vibe Check

A music recommender in a single HTML file. Answer six questions about genre, mood, energy, era, vocals and setting, and it matches you with a song from a hand-curated library of 99 tracks.

**Try it:** https://rebeccafarrell.github.io/vibe-check/

No build step, no dependencies, no accounts, no network calls. Everything runs in the browser.

## How the matching works

Each song carries a genre, a set of moods, an energy rating from 1 to 5, a year, a vocal/instrumental flag, and a list of settings it suits. Your answers are scored against every song in the library and the results are ranked:

| Signal | Weight | Notes |
| --- | --- | --- |
| Genre | +42 | Off-genre songs take −14 rather than being excluded, so a wildcard can still surface |
| Mood | +32 | The main thing separating a good match from a generic one |
| Energy | up to +22 | Scales down by 8 for each point of distance |
| Era | +18 | −20 when outside the requested window |
| Vocals | +11 / +15 | Asking for instrumental penalises vocal tracks by −30 |
| Setting | +20 | Night drive, workout, studying, party, and so on |

A jitter of up to 7 points is added last, so identical answers don't always return the same track.

The winning song shows *why* it was picked as a row of chips, along with four runners-up you can swap to and search links for Spotify, YouTube, and Apple Music.

## Library

99 songs across 11 genres — pop, rock, hip-hop, R&B/soul, electronic, jazz, classical, country/folk, metal, indie/alt, and Latin — with at least five songs per genre so no combination of answers comes back empty.

## Development

The scoring engine has a test suite covering data integrity and matching behaviour. It exercises the real code by injecting a hook into the IIFE and stubbing the DOM, then runs under JavaScriptCore:

```bash
python3 vibe_test.py
```

Checks include: every genre/mood/activity tag resolves to a real option, no duplicate songs, every genre has enough entries, requesting instrumental never returns a vocal track, era filters are respected, each genre asked alone returns that genre, and results are fully sorted.
