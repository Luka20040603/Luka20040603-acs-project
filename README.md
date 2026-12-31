# Bastion

A tower defense game written in Python with Pygame.

> Individual project for Agentic Computer Science (UL FRI, 2026/27).

## Goals

<!-- Numbered, checkable goals. To be filled in as features are decided. -->

1. **Menus and the first level**
   - [x] Add a main menu with an animated background and music.
   - [x] Add an options screen with saved settings.
   - [x] Add level selection and the first level map.
   - [x] Add a pause screen.
2. **Core gameplay**
   - [x] Add a player character with movement and attacks.
   - [x] Add the initial enemies.
   - [x] Add the initial tower and tower placement.
   - [x] Add coins for buying towers.

## Agentic stack used

| Tool | Model (pinned tag) | Used for |
|------|--------------------|----------|
| Claude Code (CLI) | `claude-opus-5-5` (Claude Opus 5.5) | Code generation and project setup |
| PixelLab MCP server (via Claude Code) | PixelLab `create_map_object` (style-matched to the level map), `create_image_pixflux`, `create_image_pixen`, `create_image_pro_flash`, `pixelart_workbench` | Pixel art generation: the tower bases, the cannonball, the wizard tower, the buildings, the banner cloth and the town health bar |

Some debugging may be done by hand.

## Installation

Requirements: Python 3.10+.

```bash
pip install -r requirements.txt
```

## Running

```bash
python src/main.py
```

## Demo

_TBD_

## Repository layout

```
Bastion/
├── src/              # game source code
├── assets/           # game assets (images, sounds, fonts)
├── docs/             # project instructions, screenshots, notes
├── Inspiration/      # reference images for how new art should look (not used by the game)
├── requirements.txt  # pinned Python dependencies
└── README.md
```
