"""Level maps: tile layout data and rendering of the map to a surface."""

import os
import random

import pygame

TILE_SIZE = 16

MAP_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "assets", "Map")
MAP_TILES_DIR = os.path.join(MAP_DIR, "Tiles")
DECOR_DIR = os.path.join(MAP_DIR, "Outdoor decor")

DECOR_SHEET = "Outdoor_Decor_Free.png"

# Decor sprites: name -> (file, (x, y, width, height) area of the file in pixels).
DECOR_SPRITES = {
    "oak_tree": ("Oak_Tree.png", (0, 0, 64, 80)),
    "small_tree": ("Oak_Tree_Small.png", (32, 0, 32, 48)),
    "grass_tuft_1": (DECOR_SHEET, (0, 0, 16, 16)),
    "grass_tuft_2": (DECOR_SHEET, (16, 0, 16, 16)),
    "grass_tuft_3": (DECOR_SHEET, (32, 0, 16, 16)),
    "flower_bush_1": (DECOR_SHEET, (0, 16, 16, 16)),
    "flower_bush_2": (DECOR_SHEET, (16, 16, 16, 16)),
    "flower_bush_3": (DECOR_SHEET, (32, 16, 16, 16)),
    "stump": (DECOR_SHEET, (0, 32, 16, 16)),
    "small_rock": (DECOR_SHEET, (16, 32, 16, 16)),
    "rock": (DECOR_SHEET, (32, 32, 16, 16)),
    "rocks_large": (DECOR_SHEET, (0, 48, 16, 16)),
    "rocks_tall": (DECOR_SHEET, (16, 48, 16, 16)),
    "log": (DECOR_SHEET, (0, 112, 32, 16)),
    "mushroom": (DECOR_SHEET, (32, 112, 16, 16)),
    "red_tulip": (DECOR_SHEET, (0, 128, 16, 16)),
    "yellow_tulip": (DECOR_SHEET, (16, 128, 16, 16)),
    "red_flower": (DECOR_SHEET, (0, 144, 16, 16)),
    "yellow_flower": (DECOR_SHEET, (16, 144, 16, 16)),
    "red_flowers": (DECOR_SHEET, (0, 176, 16, 16)),
    "yellow_flowers": (DECOR_SHEET, (16, 176, 16, 16)),
}

PATH = "#"
GRASS = "."

# Level 1: an open plain. Two lanes enter on the left, merge, and exit on the right.
# '#' = path, '.' = grass. 32 x 18 tiles (16:9).
LEVEL_1_MAP = (
    "................................",
    "................................",
    "########........................",
    "########........##########......",
    "########........##########......",
    ".....###........##########......",
    ".....###........###....###......",
    ".....##############....###......",
    ".....##############....###......",
    ".....##############....###......",
    "..........###..........###......",
    "..........###..........#########",
    "..........###..........#########",
    "#############..........#########",
    "#############...................",
    "#############...................",
    "................................",
    "................................",
)

# Level 1 decor: (sprite name, tile column, tile row) of each sprite's top-left corner.
# Placed by hand on grass only, spread out so the field stays open.
LEVEL_1_DECOR = (
    # Top-right meadow
    ("oak_tree", 27, 0),
    ("small_tree", 29, 7),
    ("flower_bush_2", 26, 5),
    ("grass_tuft_1", 27, 9),
    # Top strip
    ("flower_bush_1", 2, 0),
    ("grass_tuft_2", 10, 0),
    ("log", 19, 1),
    ("grass_tuft_3", 23, 0),
    # Pocket between the top lane and the merged lane
    ("oak_tree", 10, 1),
    ("stump", 8, 5),
    # Inside the bend of the merged lane
    ("rock", 20, 7),
    ("grass_tuft_1", 21, 9),
    # Left pocket between the two entering lanes
    ("oak_tree", 0, 5),
    ("mushroom", 4, 10),
    ("small_rock", 1, 11),
    ("yellow_tulip", 7, 11),
    # Bottom middle field
    ("oak_tree", 14, 11),
    ("red_flowers", 13, 16),
    ("small_tree", 20, 15),
    ("rocks_large", 19, 11),
    ("grass_tuft_2", 17, 16),
    # Bottom right corner
    ("rocks_tall", 29, 15),
    ("grass_tuft_3", 31, 14),
    # Bottom strip under the bottom lane
    ("grass_tuft_1", 2, 16),
)

# Every playable level, in the order shown on the level select screen.
LEVELS = (
    {"name": "Level 1", "map": LEVEL_1_MAP, "decor": LEVEL_1_DECOR},
)

# Positions (column, row) of tiles in Path_Tile.png, a 3 x 6 autotile sheet.
# Keyed by which orthogonal neighbours are NOT path: (north, south, west, east).
PATH_EDGE_TILES = {
    (True, False, True, False): (0, 0),   # top-left corner
    (True, False, False, False): (1, 0),  # top edge
    (True, False, False, True): (2, 0),   # top-right corner
    (False, False, True, False): (0, 1),  # left edge
    (False, False, False, True): (2, 1),  # right edge
    (False, True, True, False): (0, 2),   # bottom-left corner
    (False, True, False, False): (1, 2),  # bottom edge
    (False, True, False, True): (2, 2),   # bottom-right corner
}
# Inner corners, keyed by the diagonal neighbour that is grass: (dx, dy).
PATH_INNER_CORNER_TILES = {
    (1, 1): (0, 3),    # grass bottom-right
    (-1, 1): (1, 3),   # grass bottom-left
    (1, -1): (0, 4),   # grass top-right
    (-1, -1): (1, 4),  # grass top-left
}
PATH_CENTER_TILES = ((1, 1), (0, 5), (1, 5), (2, 5))


def load_map_tiles():
    """Return (grass tile, dict of path tiles keyed by sheet position)."""
    grass = pygame.image.load(os.path.join(MAP_TILES_DIR, "Grass_Middle.png")).convert_alpha()
    sheet = pygame.image.load(os.path.join(MAP_TILES_DIR, "Path_Tile.png")).convert_alpha()

    path_tiles = {}
    for column in range(sheet.get_width() // TILE_SIZE):
        for row in range(sheet.get_height() // TILE_SIZE):
            rect = (column * TILE_SIZE, row * TILE_SIZE, TILE_SIZE, TILE_SIZE)
            path_tiles[(column, row)] = sheet.subsurface(rect)
    return grass, path_tiles


def is_path(level_map, x, y):
    """Return True if the cell is path. Cells outside the map count as path,
    so lanes continue off the screen edge without a border."""
    if 0 <= y < len(level_map) and 0 <= x < len(level_map[0]):
        return level_map[y][x] == PATH
    return True


def choose_path_tile(level_map, x, y, rng):
    """Return the Path_Tile.png sheet position to draw for a path cell."""
    missing = (
        not is_path(level_map, x, y - 1),
        not is_path(level_map, x, y + 1),
        not is_path(level_map, x - 1, y),
        not is_path(level_map, x + 1, y),
    )
    if any(missing):
        return PATH_EDGE_TILES[missing]

    for (dx, dy), tile in PATH_INNER_CORNER_TILES.items():
        if not is_path(level_map, x + dx, y + dy):
            return tile

    return rng.choice(PATH_CENTER_TILES)


def load_decor_sprites():
    """Return a dict of decor sprite name -> surface."""
    files = {}
    sprites = {}
    for name, (file_name, area) in DECOR_SPRITES.items():
        if file_name not in files:
            files[file_name] = pygame.image.load(os.path.join(DECOR_DIR, file_name)).convert_alpha()
        sprites[name] = files[file_name].subsurface(area)
    return sprites


def draw_decor(map_surface, decor):
    """Draw decor sprites onto the map, lowest first so nearer objects overlap farther ones."""
    sprites = load_decor_sprites()
    placed = []
    for name, column, row in decor:
        sprite = sprites[name]
        position = (column * TILE_SIZE, row * TILE_SIZE)
        placed.append((position[1] + sprite.get_height(), sprite, position))
    for _, sprite, position in sorted(placed, key=lambda item: item[0]):
        map_surface.blit(sprite, position)


def build_level_surface(level_map, screen_size, decor=()):
    """Draw the map and its decor once and scale it to fit the screen.

    Returns (surface, topleft); the map keeps its aspect ratio and is centered.
    """
    columns, rows = len(level_map[0]), len(level_map)
    grass, path_tiles = load_map_tiles()
    rng = random.Random(1)  # fixed seed: the same path variants every time

    map_surface = pygame.Surface((columns * TILE_SIZE, rows * TILE_SIZE))
    for y in range(rows):
        for x in range(columns):
            position = (x * TILE_SIZE, y * TILE_SIZE)
            map_surface.blit(grass, position)
            if level_map[y][x] == PATH:
                map_surface.blit(path_tiles[choose_path_tile(level_map, x, y, rng)], position)
    draw_decor(map_surface, decor)

    screen_width, screen_height = screen_size
    scale = min(screen_width / map_surface.get_width(), screen_height / map_surface.get_height())
    size = (round(map_surface.get_width() * scale), round(map_surface.get_height() * scale))
    scaled = pygame.transform.scale(map_surface, size)
    topleft = ((screen_width - size[0]) // 2, (screen_height - size[1]) // 2)
    return scaled, topleft
