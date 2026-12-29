# Flycast-X Redux compatibility

How every Dreamcast game runs on the original Xbox with Flycast-X Redux, with each CPU and amount of memory:

**https://team-resurgent.github.io/Flycast-X-Redux-Compatibility/**

To report a game, use the form on the page. It opens a ready-made GitHub issue; press Create to send it. The page
shows it a few minutes later, and the issue is labelled and closed.

## Looking after the page

- **Our own results:** edit `known.json`, one line a game. The page is published again on every push to `main`, also
  after an edit on GitHub itself.
  - `game`: the game's `id` in `site/games.json`
  - `result`: `great`, `playable`, `slow`, `crash` or `noboot`
  - `date`, and if wanted `notes`, `build` and `problems` (`slowdown`, `graphics`, `sound`, `controls`, `saving`)
  - `cpu` (`stock`, `overclocked`, `upgraded`), `memory` (`64`, `128`, `256`) and `mhz`; without them, a stock CPU with 64 MB
  - After testing a game on a newer build, add a line for it and leave the old one: the page counts the newest build, and
    shows the older ones as the game's history.
- **A new test build:** add it at the top of `site/builds.json`. That shows the banner again to everyone and puts the
  build first in the form.
  - `name`: the date in the zip's name, such as `2026-12-29` or `2026-12-27b`
  - `zip`: the zip's file name, for the Download buttons. First make a release here whose tag is the build's `name`, with
    the zip in it. Never replace a zip: a changed one is a new build with a new letter.
  - `summary`: one line for the banner
  - `highlights`: the few things to read first; all changes follow below them, open for the newest build
  - `test`: the `id`s of the games to test; without them, the page asks for any game. And `known`: problems testers should know about
  - `changes`: everything, under headings such as `New`, `Fixed` and `Faster`. `**This**` is bold.
- **Hide a report:** close its issue as "not planned", label it `invalid`, or delete it.
- **Add or correct a game:** edit `site/games.json`. Never change an `id`: reports refer to it.
- **The form's choices:** `site/form.json`. The labels are also what is read back, so changing one hides older reports with it.

To look at it on your own computer:

    python build.py
    python -m http.server 8123 --directory site

The game list is based on Wikipedia's [List of Dreamcast games](https://en.wikipedia.org/wiki/List_of_Dreamcast_games)
([CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/)), with additions.
