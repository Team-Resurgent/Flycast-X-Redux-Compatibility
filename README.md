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
- **Hide a report:** close its issue as "not planned", label it `invalid`, or delete it.
- **Add or correct a game:** edit `site/games.json`. Never change an `id`: reports refer to it.
- **The form's choices:** `site/form.json`. The labels are also what is read back, so changing one hides older reports with it.

To look at it on your own computer:

    python build.py
    python -m http.server 8123 --directory site

The game list is based on Wikipedia's [List of Dreamcast games](https://en.wikipedia.org/wiki/List_of_Dreamcast_games)
([CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/)), with additions.
