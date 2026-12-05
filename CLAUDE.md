# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project

Bastion is a tower defense game in Python 3.10 + Pygame 2.5.2, built as a graded university project (Agentic Computer Science, UL FRI 2026/27; rules in `docs/project_instructions (1).pdf`). The game is built step by step under the user's direction.

## Working rules (from the user)

- Implement only what the user explicitly asks for; no independent design decisions or extra features. If a detail is unspecified, pick a sensible default and say so.
- Never commit or push without first showing the files and the commit message and getting confirmation. Do not add a `Co-Authored-By` trailer to commit messages.
- The commit history is graded: real, descriptive commit messages.
- `README.md` must keep: what the project is, numbered checkable goals, the agentic stack (every tool and pinned model tag), and install/run/demo steps. Keep its "Repository layout" section in sync with the folders.
- Code goes in `src/`, game assets in `assets/`, notes and screenshots in `docs/`.

## Commands

```bash
pip install -r requirements.txt
python src/main.py          # run the game (fullscreen by default)
```

There is no test suite or linter. To check code without opening a window, run Pygame headless with `SDL_VIDEODRIVER=dummy`, import `main` with `src` on `sys.path`, and drive `Game.handle_event` with synthetic `pygame.event.Event`s. The dummy driver ignores the requested window size (always 1024x768) and `pygame.mouse.set_pos`, so patch `pygame.mouse.get_pos` when testing mouse-wheel logic. Patch `main.load_settings`/`main.save_settings` so tests do not overwrite the real `settings.json`.

## Architecture

- `src/main.py`: the `Game` class owns the window, the settings dict, and the current scene (`MAIN_MENU`, `OPTIONS`, `LEVEL_SELECT`, `LEVEL` or `PAUSED`, plain string constants). The loop is `handle_event` → update parallax layers (menus only) → `draw` → `clock.tick(60)`. Each scene has its own `handle_*_event` and drawing code. Start opens `LEVEL_SELECT` (one button per entry in `level.LEVELS`, plus Back; Esc = Back); picking a level calls `start_level(index)`, which builds that level's surface and stops the menu music. Esc toggles between `LEVEL` and `PAUSED` (Resume / Options / Exit; Exit returns to the menu and restarts its music); in `OPTIONS`, Esc acts as Back. The one `OPTIONS` screen serves both menus: `options_return_scene` decides where Back goes, and `in_gameplay()` decides whether the dimmed level or the parallax is drawn behind it. `draw_menu` and `create_menu_buttons(labels=...)` are shared by the main, level select and pause menus.
- Everything on screen is sized from the screen height (fonts, row spacing, parallax scale). `Game.apply_display_mode()` re-opens the window and rebuilds every size-dependent object (layers, fonts, button and option layouts). It runs on startup and whenever the fullscreen setting changes, so any new screen-sized state must be created there.
- All UI text goes through `render_outlined_text` (BoldPixels font + black outline of `TEXT_OUTLINE_WIDTH` px). It is `lru_cache`d because building the outline is far too slow per frame (~47 ms at 6 px). Keep the set of rendered strings bounded, and keep the `cache_clear()` in `apply_display_mode` (fonts change with window size).
- Clickable areas are the rendered text's own rect (`font.size(text)`), not larger boxes; option rows have separate `<` / `>` arrow rects, and `row_rect` covers the whole row for mouse-wheel input. BoldPixels has no Unicode arrow glyphs, so use `<` and `>`.
- The menu background is a six-layer parallax ported from a Godot scene: the layer order and per-layer speeds in `MAIN_MENU_LAYERS` reproduce the original shader values. Layers are scaled to the screen height and tiled horizontally; the static sky is stretched to fill the screen.
- `src/settings.py` loads and saves `settings.json` in the project root (git-ignored). Loading validates each key and falls back to `DEFAULT_SETTINGS` for missing or invalid values; the game saves immediately after every change. The menu music (`MAIN_MENU_MUSIC`) loops from startup via `pygame.mixer.music`; `music_volume` (0–100) is applied to it live through `Game.apply_music_volume`.
- `src/level.py`: `LEVELS` lists every playable level (`name`, `map`, `decor`); a new level only needs an entry there to appear on the level select screen. Levels are ASCII grids (`#` path, `.` grass; level 1 is 32×18 tiles of 16 px = 16:9). `Path_Tile.png` is a 3×6 autotile sheet (rows 0–2: 3×3 corners/edges/center; rows 3–4: inner corners; row 5: center variants). `choose_path_tile` picks a tile from which orthogonal/diagonal neighbours are path; cells outside the map count as path so lanes run off-screen without a border. Lanes must be at least 2 tiles wide for this to work (the sheet has no tiles for a cell with path missing on two opposite sides). Decor (`LEVEL_1_DECOR`: sprite name + tile position of the sprite's top-left; sprite areas in `DECOR_SPRITES`) is hand-placed on grass, must not overlap path cells (check the sprite's `get_bounding_rect()` against path tiles), and is drawn sorted by bottom edge. `build_level_surface` draws the map and decor once at native size and scales it to fit the screen (letterboxed); it is rebuilt for `Game.current_level` in `apply_display_mode`.
- Asset paths are built relative to `src/` (`ASSETS_DIR`), so the game runs from any working directory.
