"""Level maps: tile layout data and rendering of the map to a surface."""

import math
import os
import random

import pygame

from animation import SPRITE_SCALE

TILE_SIZE = 16

MAP_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "assets", "Map")
MAP_TILES_DIR = os.path.join(MAP_DIR, "Tiles")
DECOR_DIR = os.path.join(MAP_DIR, "Outdoor decor")

DECOR_SHEET = "Outdoor_Decor_Free.png"
# The banner at the end of the path: a lion banner on a pole (cloth generated with PixelLab, pole
# drawn by hand, after Inspiration/Waving banner.gif), a strip of BANNER_FRAMES frames of the
# cloth waving (a wave running down it, the top held by the crossbar).
BANNER_FILE = os.path.join(MAP_DIR, "Custom", "Banner.png")
BANNER_FRAME = (26, 51)
BANNER_FRAMES = 8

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
    "banner": (BANNER_FILE, (0, 0) + BANNER_FRAME),  # its first frame (an absolute path)
}

# Decor that loops through animation frames: name -> (number of frames in a horizontal strip
# starting at its DECOR_SPRITES area, frames per second).
ANIMATED_DECOR = {
    "banner": (BANNER_FRAMES, 10),
}

# Areas of decor sprites that block movement: name -> (x, y, width, height) within the sprite.
# Only tree trunks and the bottom of rocks block, so actors can walk behind canopies.
DECOR_COLLIDERS = {
    "oak_tree": (27, 54, 14, 10),
    "small_tree": (15, 26, 6, 6),
    "stump": (2, 7, 12, 5),
    "log": (5, 6, 24, 5),
    "rock": (0, 6, 15, 8),
    "rocks_large": (1, 6, 15, 10),
    "rocks_tall": (3, 6, 12, 10),
    "small_rock": (2, 7, 10, 5),
    "banner": (11, 48, 4, 3),  # the foot of the pole
}

# Decor that sways in a light breeze: name -> (amplitude in image pixels, pivot row or LEAVES).
# Trees: rows above the pivot row are shifted sideways, more the higher they are (up to
# `amplitude` at the top); the pivot row and everything below it (trunk foot, ground shadow)
# stay put. The lean is built at screen resolution, so it moves one screen pixel at a time.
# LEAVES (the grass tufts): every leaf (connected group of pixels) sways on its own and only its
# top half moves, on the art's pixel grid; the lean grows in SWAY_STEPS steps per image pixel,
# so the rows start moving one after another instead of all at once.
LEAVES = "leaves"
SWAY_DECOR = {
    "oak_tree": (2, 54),
    "small_tree": (1, 26),
    "grass_tuft_1": (1, LEAVES),
    "grass_tuft_2": (1, LEAVES),
    "grass_tuft_3": (1, LEAVES),
}
SWAY_PERIOD = 3.0  # seconds for one sway of a leaf tuft to the right, the left and back
TREE_SWAY_PERIOD = 4.0  # the same for trees
SWAY_STEPS = 4  # lean steps per image pixel


def round_half_away(value):
    """Round to the nearest whole number, halves away from zero (so left and right match)."""
    return int(math.copysign(math.floor(abs(value) + 0.5), value))


def sheared(image, lean, pivot_row, pad, top_row=0):
    """`image` with rows above `pivot_row` shifted sideways by whole pixels, up to `lean` at
    `top_row`, on a surface `pad` pixels wider on each side."""
    width, height = image.get_size()
    frame = pygame.Surface((width + 2 * pad, height), pygame.SRCALPHA)
    for row in range(height):
        offset = round_half_away(lean * (pivot_row - row) / (pivot_row - top_row)) if row < pivot_row else 0
        frame.blit(image, (pad + offset, row), (0, row, width, 1))
    return frame


def tree_sway_frames(sprite, scale, amplitude, pivot_row):
    """The sprite scaled by `scale`, one frame per screen-pixel lean from -max to +max
    (max = amplitude image pixels on screen), padded by max pixels on each side."""
    scaled = pygame.transform.scale(sprite, (round(sprite.get_width() * scale), round(sprite.get_height() * scale)))
    max_lean = max(1, round(amplitude * scale))
    return [sheared(scaled, lean, round(pivot_row * scale), max_lean) for lean in range(-max_lean, max_lean + 1)]


def sway_frames(sprite, amplitude, pivot):
    """Native-size frames for leans from -amplitude to +amplitude image pixels in steps of
    1 / SWAY_STEPS, padded by `amplitude` pixels on each side."""
    leans = [step / SWAY_STEPS for step in range(-amplitude * SWAY_STEPS, amplitude * SWAY_STEPS + 1)]
    if pivot != LEAVES:
        return [sheared(sprite, lean, pivot, amplitude) for lean in leans]
    # Each leaf on its own: cut it out and lean its top half, keeping its lower half in place.
    leaves = []
    for mask in pygame.mask.from_surface(sprite, 0).connected_components():  # 0: include the faint shadow pixels
        leaf = mask.to_surface(setsurface=sprite, unsetcolor=(0, 0, 0, 0))
        box = mask.get_bounding_rects()[0]
        leaves.append((leaf, box.top + box.height // 2, box.top))
    frames = []
    for lean in leans:
        frame = pygame.Surface((sprite.get_width() + 2 * amplitude, sprite.get_height()), pygame.SRCALPHA)
        for leaf, pivot_row, top_row in leaves:
            frame.blit(sheared(leaf, lean, pivot_row, amplitude, top_row), (0, 0))
        frames.append(frame)
    return frames


PATH = "#"
GRASS = "."

# Level 1: an open plain. Two lanes enter on the left, merge, and exit on the right.
# '#' = path, '.' = grass. 64 x 36 tiles (16:9). Lanes are 4 tiles wide and start on even
# columns and rows, so their edges lie on the 2 x 2-tile tower grid, and every lane has at
# least one free grid cell on each side for towers.
LEVEL_1_MAP = (
    "...............................................................",
    "...............................................................",
    "...............................................................",
    "...............................................................",
    "...............................................................",
    "...............................................................",
    "###############................................................",
    "###############................................................",
    "###############................................................",
    "............###..................##################............",
    "............###..................##################............",
    "............###..................##################............",
    "............###..................###............###............",
    "............###..................###............###............",
    "............###..................###............###............",
    "............########################............###............",
    "............########################............###............",
    "............########################............###............",
    ".....................###........................###............",
    ".....................###........................###............",
    ".....................###........................###............",
    ".....................###........................###............",
    ".....................###........................###............",
    ".....................###........................###............",
    ".....................###........................###############",
    ".....................###........................###############",
    ".....................###........................###############",
    "########################.......................................",
    "########################.......................................",
    "########################.......................................",
    "...............................................................",
    "...............................................................",
    "...............................................................",
    "...............................................................",
    "...............................................................",
    "...............................................................",
)

# Level 1 decor: (sprite name, tile column, tile row) of each sprite's top-left corner.
# Placed by hand on grass only. Blocking decor (trees, stumps, logs, rocks) keeps out of the
# grid cells next to the path, so towers can always be built along it; flowers, grass tufts
# and mushrooms don't block and may be anywhere on grass.
LEVEL_1_DECOR = (
    # Banners at the end of the path, above and below the road
    ("banner", 60, 19),
    ("banner", 60, 27),
    # Top-right meadow
    ("oak_tree", 53, 0),
    ("oak_tree", 57, 4),
    ("small_tree", 58, 13),
    ("flower_bush_2", 54, 10),
    ("grass_tuft_1", 56, 18),
    ("flower_bush_3", 58, 20),
    # Top strip
    ("small_tree", 17, 0),
    ("flower_bush_1", 6, 1),
    ("grass_tuft_2", 18, 3),
    ("oak_tree", 25, 0),
    ("log", 38, 2),
    ("small_tree", 44, 1),
    ("grass_tuft_3", 47, 1),
    # Pocket between the top lane and the merged lane
    ("oak_tree", 19, 0),
    ("rocks_tall", 26, 7),
    ("stump", 18, 10),
    ("mushroom", 36, 6),
    ("yellow_flowers", 30, 13),
    # Inside the bend of the merged lane
    ("oak_tree", 40, 12),
    ("rock", 43, 20),
    ("grass_tuft_1", 42, 19),
    # Left pocket between the two entering lanes
    ("oak_tree", -1, 17),
    ("rocks_large", 2, 14),
    ("small_tree", 6, 12),
    ("mushroom", 8, 20),
    ("small_rock", 4, 22),
    ("stump", 16, 22),
    ("yellow_tulip", 14, 23),
    ("red_tulip", 8, 25),
    # Bottom middle field
    ("oak_tree", 29, 26),
    ("oak_tree", 33, 20),
    ("rocks_large", 38, 24),
    ("small_tree", 40, 29),
    ("red_flowers", 26, 33),
    ("grass_tuft_2", 34, 33),
    ("yellow_flower", 44, 30),
    # Bottom right corner
    ("rocks_tall", 58, 30),
    ("rock", 50, 32),
    ("log", 54, 33),
    ("grass_tuft_3", 61, 32),
    # Bottom strip under the bottom lane
    ("small_rock", 10, 34),
    ("grass_tuft_1", 4, 34),
    # Leaf tufts spread over the grass (they sway in the breeze and don't block towers)
    ("grass_tuft_2", 36, 0),
    ("grass_tuft_1", 30, 2),
    ("grass_tuft_3", 6, 4),
    ("grass_tuft_2", 52, 4),
    ("grass_tuft_3", 58, 3),
    ("grass_tuft_1", 4, 5),
    ("grass_tuft_3", 31, 5),
    ("grass_tuft_2", 61, 3),
    ("grass_tuft_3", 52, 10),
    ("grass_tuft_1", 10, 11),
    ("grass_tuft_2", 31, 11),
    ("grass_tuft_1", 61, 11),
    ("grass_tuft_1", 29, 14),
    ("grass_tuft_3", 54, 20),
    ("grass_tuft_3", 40, 21),
    ("grass_tuft_3", 12, 23),
    ("grass_tuft_2", 58, 23),
    ("grass_tuft_1", 7, 25),
    ("grass_tuft_2", 19, 25),
    ("grass_tuft_1", 31, 25),
    ("grass_tuft_3", 39, 28),
    ("grass_tuft_2", 43, 28),
    ("grass_tuft_1", 34, 30),
    ("grass_tuft_3", 26, 31),
    ("grass_tuft_3", 44, 31),
    ("grass_tuft_3", 7, 32),
    ("grass_tuft_3", 38, 33),
    ("grass_tuft_2", 18, 34),
    ("grass_tuft_1", 11, 35),
    ("grass_tuft_1", 39, 35),
)

# Level 1 enemy routes: waypoints (tile column, row) along the middle of each lane (lane
# centres lie between two tiles, hence the halves). They start and end just off the map, so
# enemies walk in from the left and out on the right.
# Waypoints are the middle tiles of the 3-tile lanes (path_to_map_pixels adds half a tile).
_LEVEL_1_SHARED_ROUTE = ((34, 16), (34, 10), (49, 10), (49, 25), (65, 25))
LEVEL_1_PATHS = (
    # Top lane, then down into the merged lane
    ((-2, 7), (13, 7), (13, 16)) + _LEVEL_1_SHARED_ROUTE,
    # Bottom lane, then up into the merged lane
    ((-2, 28), (22, 28), (22, 16)) + _LEVEL_1_SHARED_ROUTE,
)

# Levels 2 and 3 follow the same rules as level 1 (lanes on the tower grid, a free grid cell on
# every side of the road, routes along the lane centres, banners on both sides of the exit).
# Level 2: three roads (from the left, the top and the bottom) meet in a square in the middle;
# one road leaves at the top right.
LEVEL_2_MAP = (
    "............###....................................###.........",
    "............###....................................###.........",
    "............###....................................###.........",
    "............###....................................###.........",
    "............###....................................###.........",
    "............###....................................###.........",
    "............##################.....................###.........",
    "............##################.....................###.........",
    "............##################.....................###.........",
    "...........................###.....................###.........",
    "...........................###.....................###.........",
    "...........................###.....................###.........",
    "...........................###.....................###.........",
    "...........................###.....................###.........",
    "...........................###.....................###.........",
    "...............##################..................###.........",
    "...............##################..................###.........",
    "...............##################..................###.........",
    "...............###.........###########################.........",
    "...............###.........###########################.........",
    "...............###.........###########################.........",
    "...............###............###..............................",
    "...............###............###..............................",
    "...............###............###..............................",
    "##################............###..............................",
    "##################............###..............................",
    "##################............###..............................",
    "..............................############.....................",
    "..............................############.....................",
    "..............................############.....................",
    ".......................................###.....................",
    ".......................................###.....................",
    ".......................................###.....................",
    ".......................................###.....................",
    ".......................................###.....................",
    ".......................................###.....................",
)
LEVEL_2_DECOR = (
    # Banners at the end of the path, on both sides of the road
    ("banner", 48, 0),
    ("banner", 54, 0),
    # Trees, rocks, flowers and leaf tufts on grass (same rules as level 1's decor)
    ("grass_tuft_1", 21, 0),
    ("stump", 24, 0),
    ("rock", 60, 0),
    ("rocks_large", 28, 1),
    ("oak_tree", -1, 2),
    ("grass_tuft_2", 60, 2),
    ("grass_tuft_3", 36, 3),
    ("log", 38, 3),
    ("grass_tuft_3", 10, 4),
    ("grass_tuft_2", 18, 4),
    ("grass_tuft_2", 29, 4),
    ("small_tree", 57, 4),
    ("grass_tuft_2", 19, 5),
    ("flower_bush_3", 60, 5),
    ("small_tree", 35, 6),
    ("oak_tree", 42, 6),
    ("grass_tuft_3", 47, 6),
    ("yellow_flower", 5, 7),
    ("grass_tuft_3", 41, 7),
    ("oak_tree", 3, 8),
    ("grass_tuft_3", 10, 8),
    ("grass_tuft_3", 18, 9),
    ("red_flower", 57, 10),
    ("small_tree", 60, 10),
    ("mushroom", 11, 11),
    ("grass_tuft_3", 55, 11),
    ("grass_tuft_1", 30, 12),
    ("rocks_tall", 36, 12),
    ("grass_tuft_2", 56, 12),
    ("log", 1, 14),
    ("oak_tree", 6, 14),
    ("grass_tuft_2", 21, 14),
    ("grass_tuft_1", 57, 14),
    ("small_tree", 4, 16),
    ("grass_tuft_3", 34, 16),
    ("grass_tuft_1", 45, 16),
    ("stump", 60, 16),
    ("grass_tuft_2", 0, 17),
    ("grass_tuft_3", 21, 18),
    ("grass_tuft_1", 55, 18),
    ("flower_bush_1", 57, 18),
    ("oak_tree", 19, 19),
    ("oak_tree", 58, 19),
    ("grass_tuft_2", 41, 21),
    ("grass_tuft_2", 28, 22),
    ("grass_tuft_1", 27, 23),
    ("flower_bush_2", 27, 24),
    ("grass_tuft_2", 19, 26),
    ("oak_tree", 46, 26),
    ("small_tree", 52, 26),
    ("grass_tuft_2", 15, 27),
    ("grass_tuft_1", 18, 27),
    ("red_tulip", 22, 27),
    ("oak_tree", -1, 29),
    ("grass_tuft_1", 9, 29),
    ("small_tree", 13, 29),
    ("yellow_tulip", 20, 29),
    ("rock", 4, 30),
    ("small_rock", 23, 30),
    ("grass_tuft_3", 42, 30),
    ("mushroom", 53, 30),
    ("grass_tuft_3", 58, 30),
    ("grass_tuft_1", 10, 31),
    ("grass_tuft_2", 26, 31),
    ("grass_tuft_1", 54, 31),
    ("yellow_flowers", 57, 31),
    ("grass_tuft_1", 5, 32),
    ("small_rock", 19, 32),
    ("red_flowers", 59, 32),
    ("grass_tuft_1", 10, 33),
    ("grass_tuft_3", 25, 33),
    ("grass_tuft_1", 61, 33),
    ("grass_tuft_3", 6, 34),
    ("grass_tuft_1", 14, 34),
    ("grass_tuft_2", 33, 34),
    ("rocks_tall", 49, 34),
)
LEVEL_2_PATHS = (
    ((-2, 25), (16, 25), (16, 16), (31, 16), (31, 19), (52, 19), (52, -2)),
    ((13, -2), (13, 7), (28, 7), (28, 19), (52, 19), (52, -2)),
    ((40, 38), (40, 28), (31, 28), (31, 19), (52, 19), (52, -2)),
)

# Level 3: two roads, from the top and the bottom, meet in the middle; a long straight road
# leads out on the right, past a pond.
LEVEL_3_MAP = (
    "......###......................................................",
    "......###......................................................",
    "......###......................................................",
    "......###......................................................",
    "......###......................................................",
    "......###......................................................",
    "......########################.................................",
    "......########################.................................",
    "......########################.................................",
    "...........................###.................................",
    "...........................###.................................",
    "...........................###.................................",
    "...........................###.................................",
    "...........................###.................................",
    "...........................###.................................",
    "...........................###.................................",
    "...........................###.................................",
    "...........................###.................................",
    "...........................####################################",
    "...........................####################################",
    "...........................####################################",
    "...........................###.................................",
    "...........................###.................................",
    "...........................###.................................",
    "...........................###.................................",
    "...........................###.................................",
    "...........................###.................................",
    "..................############.................................",
    "..................############.................................",
    "..................############.................................",
    "..................###..........................................",
    "..................###..........................................",
    "..................###..........................................",
    "..................###..........................................",
    "..................###..........................................",
    "..................###..........................................",
)
LEVEL_3_DECOR = (
    # Banners at the end of the path, on both sides of the road
    ("banner", 60, 13),
    ("banner", 60, 21),
    # Trees, rocks, flowers and leaf tufts on grass (same rules as level 1's decor)
    ("flower_bush_2", 15, 0),
    ("grass_tuft_3", 17, 0),
    ("grass_tuft_1", 29, 0),
    ("log", 34, 0),
    ("grass_tuft_2", 41, 0),
    ("yellow_flowers", 45, 0),
    ("red_tulip", 24, 1),
    ("oak_tree", 33, 1),
    ("mushroom", 42, 1),
    ("yellow_flower", 3, 2),
    ("grass_tuft_1", 39, 2),
    ("stump", 45, 2),
    ("grass_tuft_2", 31, 3),
    ("small_rock", 0, 4),
    ("oak_tree", 52, 4),
    ("red_flowers", 3, 5),
    ("mushroom", 32, 5),
    ("grass_tuft_1", 58, 5),
    ("red_flower", 46, 6),
    ("rock", 59, 6),
    ("grass_tuft_3", 32, 7),
    ("grass_tuft_1", 48, 7),
    ("grass_tuft_3", 51, 7),
    ("grass_tuft_2", 4, 8),
    ("oak_tree", 10, 9),
    ("grass_tuft_2", 34, 9),
    ("small_tree", 36, 10),
    ("flower_bush_1", 57, 10),
    ("oak_tree", 4, 11),
    ("small_tree", 44, 11),
    ("grass_tuft_3", 32, 12),
    ("small_tree", 16, 13),
    ("grass_tuft_2", 32, 13),
    ("grass_tuft_1", 53, 13),
    ("small_tree", 2, 14),
    ("grass_tuft_2", 31, 14),
    ("grass_tuft_3", 1, 15),
    ("grass_tuft_1", 36, 15),
    ("grass_tuft_1", 18, 16),
    ("grass_tuft_2", 24, 16),
    ("oak_tree", 8, 18),
    ("grass_tuft_2", 18, 18),
    ("grass_tuft_3", 23, 18),
    ("grass_tuft_1", 7, 19),
    ("grass_tuft_3", 17, 19),
    ("small_tree", 18, 19),
    ("grass_tuft_2", 2, 20),
    ("grass_tuft_1", 5, 21),
    ("grass_tuft_3", 17, 21),
    ("grass_tuft_3", 45, 21),
    ("grass_tuft_3", 47, 21),
    ("small_rock", 0, 22),
    ("grass_tuft_2", 2, 22),
    ("oak_tree", 2, 23),
    ("oak_tree", 33, 23),
    ("grass_tuft_3", 39, 23),
    ("grass_tuft_2", 21, 24),
    ("grass_tuft_3", 13, 25),
    ("yellow_tulip", 20, 25),
    ("grass_tuft_3", 16, 29),
    ("flower_bush_3", 8, 30),
    ("grass_tuft_1", 23, 32),
    ("small_tree", 29, 32),
    ("log", 33, 32),
    ("grass_tuft_1", 36, 32),
    ("rocks_tall", 10, 33),
    ("stump", 2, 34),
    ("grass_tuft_2", 14, 34),
)
LEVEL_3_PATHS = (
    ((7, -2), (7, 7), (28, 7), (28, 19), (65, 19)),
    ((19, 38), (19, 28), (28, 28), (28, 19), (65, 19)),
)
LEVEL_3_PONDS = (
    # A pond below the road out
    (38, 25, (
        "....######......",
        "..##########....",
        ".#############..",
        ".##############.",
        "..#############.",
        "...##########...",
        ".....######.....",
    )),
)


# The level layouts: Singleplayer starts on a random one.
LEVELS = (
    # Optional "ponds": (column, row, shape) each (see pond_tiles), on grass with no decor on them.
    {"name": "Level 1", "map": LEVEL_1_MAP, "decor": LEVEL_1_DECOR, "paths": LEVEL_1_PATHS},
    {"name": "Level 2", "map": LEVEL_2_MAP, "decor": LEVEL_2_DECOR, "paths": LEVEL_2_PATHS},
    {"name": "Level 3", "map": LEVEL_3_MAP, "decor": LEVEL_3_DECOR, "paths": LEVEL_3_PATHS, "ponds": LEVEL_3_PONDS},
)


def path_to_map_pixels(path):
    """Convert tile waypoints to map pixel positions at the centre of each tile."""
    return [((column + 0.5) * TILE_SIZE, (row + 0.5) * TILE_SIZE) for column, row in path]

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


def decor_rect(column, row, rect):
    """Map-pixel rect of `rect` (in sprite pixels) of a decor sprite whose top-left is at tile
    (column, row); decor is drawn at SPRITE_SCALE, so 1 sprite pixel = SPRITE_SCALE map pixels."""
    x, y, width, height = rect
    left, top = column * TILE_SIZE + round(x * SPRITE_SCALE), row * TILE_SIZE + round(y * SPRITE_SCALE)
    return pygame.Rect(left, top, round((x + width) * SPRITE_SCALE) - round(x * SPRITE_SCALE),
                       round((y + height) * SPRITE_SCALE) - round(y * SPRITE_SCALE))


def decor_base_y(name, row, sprite):
    """Map y of the decor's base line, used to sort it against other objects."""
    if name in DECOR_COLLIDERS:
        return decor_rect(0, row, DECOR_COLLIDERS[name]).bottom
    return decor_rect(0, row, sprite.get_bounding_rect()).bottom


def decor_colliders(decor):
    """Return map-space rects that block movement (tree trunks and rock bases)."""
    return [decor_rect(column, row, DECOR_COLLIDERS[name]) for name, column, row in decor if name in DECOR_COLLIDERS]


# Trees only block tower placement around their trunk (plus this margin, in map pixels
# on every side); a tower may overlap the canopy.
TREE_DECOR = ("oak_tree", "small_tree")
# Likewise a banner only blocks tower placement around the foot of its pole.
POLE_DECOR = ("banner",)
TREE_PLACEMENT_MARGIN = 4


def decor_placement_blockers(decor):
    """Map-space rects where towers can't be placed: tree trunks with a margin, and the
    whole visible sprite of the other blocking decor (rocks, stumps, logs)."""
    sprites = load_decor_sprites()
    rects = []
    for name, column, row in decor:
        if name not in DECOR_COLLIDERS:
            continue
        if name in TREE_DECOR or name in POLE_DECOR:
            rect = decor_rect(column, row, DECOR_COLLIDERS[name]).inflate(2 * TREE_PLACEMENT_MARGIN, 2 * TREE_PLACEMENT_MARGIN)
        else:
            rect = decor_rect(column, row, sprites[name].get_bounding_rect())
        rects.append(rect)
    return rects


# Ponds: (column, row, shape): the tile position of the shape's top-left and the shape as rows
# of '#' (water) and '.' (not part of the pond), so a pond can have any outline. The shore is
# autotiled from Water_Tile.png like the path from Path_Tile.png (the two sheets share their
# layout: edges and corners in rows 0-2, inner corners in rows 3-4), so like a lane every part
# of a pond must be at least 2 tiles wide in both directions. The water is recoloured to the
# dark water of the corruption pack, whose moving ripples are drawn on top.
WATER_TILE_FILE = "Water_Tile.png"
SHORE_WATER_COLOR = (0, 149, 233)  # water colours in Water_Tile.png ...
SHORE_RIM_COLOR = (0, 109, 168)
POND_WATER_COLOR = (52, 54, 74)  # ... and what they become (the corruption pack's water)
POND_RIM_COLOR = (38, 40, 58)
RIPPLE_FILE = os.path.join(MAP_DIR, "Corruption Tiles", "water_detilazation.png")
RIPPLE_FRAME_HEIGHT = 208  # the sheet holds 6 animation frames stacked vertically
RIPPLE_FRAMES = 6
RIPPLE_FRAME_TIME = 0.15  # seconds per frame (as in the pack's Tiled map)
RIPPLE_OFFSET = (16, 10)  # which part of a frame shows in the pond (an evenly rippled area; tuned for level 3's pond)
POND_COLLIDER_INSET = 4  # map pixels of shore you can walk on
PATH_EDGE_MARGIN = 10  # the path edge tiles are grass for their outer 8-10 map pixels


WATER = "#"


def pond_tiles(pond):
    """Set of the map tiles (column, row) that are water in a pond."""
    column, row, shape = pond
    return {(column + x, row + y) for y, line in enumerate(shape) for x, cell in enumerate(line) if cell == WATER}


def pond_rect(pond):
    """Map-pixel bounding rect of a pond."""
    column, row, shape = pond
    width = max(len(line) for line in shape)
    return pygame.Rect(column * TILE_SIZE, row * TILE_SIZE, width * TILE_SIZE, len(shape) * TILE_SIZE)


def pond_rows(pond, inset=0):
    """Map-pixel rects covering a pond's water: one per run of tiles in a row (merged while the
    tiles above and below are the same kind). With `inset`, each side that faces the shore is
    moved `inset` pixels inwards (the colliders, so the edge of the shore can be walked on)."""
    tiles = pond_tiles(pond)
    rects = []
    for column, row in sorted(tiles, key=lambda tile: (tile[1], tile[0])):
        top = inset if (column, row - 1) not in tiles else 0
        bottom = inset if (column, row + 1) not in tiles else 0
        left = inset if (column - 1, row) not in tiles else 0
        right = inset if (column + 1, row) not in tiles else 0
        rect = pygame.Rect(column * TILE_SIZE + left, row * TILE_SIZE + top,
                           TILE_SIZE - left - right, TILE_SIZE - top - bottom)
        last = rects[-1] if rects else None
        if last and last.right + left == rect.left and last.top == rect.top and last.height == rect.height and not left:
            last.width += rect.width
        else:
            rects.append(rect)
    return rects


def water_tile(tiles, x, y):
    """Water_Tile.png sheet position for the pond tile (x, y), from which neighbours are water."""
    missing = tuple((x + dx, y + dy) not in tiles for dx, dy in ((0, -1), (0, 1), (-1, 0), (1, 0)))
    if any(missing):
        return PATH_EDGE_TILES[missing]
    for (dx, dy), tile in PATH_INNER_CORNER_TILES.items():
        if (x + dx, y + dy) not in tiles:
            return tile
    return (1, 1)


def draw_pond(ground, pond):
    """Draw a pond's shore and dark water onto the ground; return the mask of its water pixels."""
    sheet = pygame.image.load(os.path.join(MAP_TILES_DIR, WATER_TILE_FILE)).convert_alpha()
    tiles = pond_tiles(pond)
    for x, y in tiles:
        sheet_column, sheet_row = water_tile(tiles, x, y)
        tile = sheet.subsurface((sheet_column * TILE_SIZE, sheet_row * TILE_SIZE, TILE_SIZE, TILE_SIZE))
        ground.blit(tile, (x * TILE_SIZE, y * TILE_SIZE))
    area = ground.subsurface(pond_rect(pond))
    water = pygame.mask.from_threshold(area, SHORE_WATER_COLOR, (1, 1, 1, 255))
    pixels = pygame.PixelArray(area)
    pixels.replace(SHORE_WATER_COLOR, POND_WATER_COLOR)
    pixels.replace(SHORE_RIM_COLOR, POND_RIM_COLOR)
    del pixels
    return water


def pond_ripple_frames(pond, water):
    """The pond's ripple animation: one image per frame, the size of the pond, clipped to its water."""
    sheet = pygame.image.load(RIPPLE_FILE).convert_alpha()
    size = pond_rect(pond).size
    clip = water.to_surface(setcolor=(255, 255, 255, 255), unsetcolor=(0, 0, 0, 0))
    frames = []
    for index in range(RIPPLE_FRAMES):
        frame = pygame.Surface(size, pygame.SRCALPHA)
        offset_x, offset_y = RIPPLE_OFFSET
        frame.blit(sheet, (-offset_x, -offset_y - index * RIPPLE_FRAME_HEIGHT))
        frame.blit(clip, (0, 0), special_flags=pygame.BLEND_RGBA_MIN)
        frames.append(frame)
    return frames


def draw_ground(level_map):
    """Draw the grass and path tiles of a map at native size."""
    columns, rows = len(level_map[0]), len(level_map)
    grass, path_tiles = load_map_tiles()
    rng = random.Random(1)  # fixed seed: the same path variants every time

    ground = pygame.Surface((columns * TILE_SIZE, rows * TILE_SIZE))
    for y in range(rows):
        for x in range(columns):
            position = (x * TILE_SIZE, y * TILE_SIZE)
            ground.blit(grass, position)
            if level_map[y][x] == PATH:
                ground.blit(path_tiles[choose_path_tile(level_map, x, y, rng)], position)
    return ground


VIEW_ROWS = 21  # tiles shown from top to bottom of the screen (the view is zoomed to this)


class LevelView:
    """A level drawn for one screen size, seen through a camera that shows VIEW_ROWS tiles
    vertically (and as many as fit horizontally); `follow` moves it.

    The ground (tiles) is one pre-scaled image. Decor sprites are kept separate
    so they can be depth-sorted with moving objects each frame.
    """

    def __init__(self, level_map, decor, screen_size, ponds=(), view_rows=VIEW_ROWS):
        """`view_rows`: tiles shown from top to bottom (the whole map's height = zoomed out)."""
        ground = draw_ground(level_map)
        native_ripples = [(pond_rect(pond), pond_ripple_frames(pond, draw_pond(ground, pond))) for pond in ponds]
        self.map_rect = ground.get_rect()  # map bounds in native pixels
        self.level_map = level_map
        # Ponds block walking (except a strip of shore) and tower placement.
        pond_colliders = [rect for pond in ponds for rect in pond_rows(pond, POND_COLLIDER_INSET)]
        self.colliders = decor_colliders(decor) + pond_colliders
        self.placement_blockers = decor_placement_blockers(decor) + [rect for pond in ponds for rect in pond_rows(pond)]
        sprites = load_decor_sprites()
        self.decor_rects = [decor_rect(column, row, sprites[name].get_bounding_rect()) for name, column, row in decor]

        screen_width, screen_height = screen_size
        self.scale = screen_height / (view_rows * TILE_SIZE)
        size = (round(ground.get_width() * self.scale), round(ground.get_height() * self.scale))
        self.ground = pygame.transform.scale(ground, size)
        # If the map is smaller than the screen in a direction, it is centred there (letterbox).
        self.topleft = (max(0, (screen_width - size[0]) // 2), max(0, (screen_height - size[1]) // 2))
        self.screen_rect = pygame.Rect(self.topleft, (min(size[0], screen_width), min(size[1], screen_height)))
        self.camera = (0.0, 0.0)  # map position of the top-left of the view
        self.origin = self.topleft  # screen position of map pixel (0, 0)

        sprites = load_decor_sprites()
        scaled_frames = {}
        sprite_scale = self.scale * SPRITE_SCALE  # screen pixels per decor sprite pixel
        # (base y in map pixels, scaled frames, map position of the frames' top-left, sway phase)
        self.decor = []
        for name, column, row in decor:
            sprite = sprites[name]
            amplitude, pivot = SWAY_DECOR.get(name, (0, None))
            frame_count, fps = ANIMATED_DECOR.get(name, (1, None))
            if name not in scaled_frames:
                if fps:
                    sheet = sprite.get_parent() if sprite.get_parent() else sprite
                    left, top = sprite.get_offset()
                    width, height = sprite.get_size()
                    strip = [sheet.subsurface((left + index * width, top, width, height)) for index in range(frame_count)]
                    scaled_frames[name] = [
                        pygame.transform.scale(f, (round(width * sprite_scale), round(height * sprite_scale)))
                        for f in strip
                    ]
                elif amplitude and pivot != LEAVES:
                    scaled_frames[name] = tree_sway_frames(sprite, sprite_scale, amplitude, pivot)
                else:
                    frames = sway_frames(sprite, amplitude, pivot) if amplitude else [sprite]
                    scaled_frames[name] = [
                        pygame.transform.scale(f, (round(f.get_width() * sprite_scale), round(f.get_height() * sprite_scale)))
                        for f in frames
                    ]
            # The frames' side padding, in map pixels.
            pad = (scaled_frames[name][0].get_width() / self.scale - sprite.get_width() * SPRITE_SCALE) / 2
            map_pos = (column * TILE_SIZE - pad, row * TILE_SIZE)
            period = SWAY_PERIOD if pivot == LEAVES else TREE_SWAY_PERIOD
            # A phase from the position: pieces sway out of step, the same way on every run.
            phase = ((column * 37 + row * 61) % 100) / 100
            self.decor.append((decor_base_y(name, row, sprite), scaled_frames[name], map_pos, phase, period, fps))

        self.ripples = []  # (map position, scaled frames) per pond
        for rect, frames in native_ripples:
            scaled_size = (round(rect.width * self.scale), round(rect.height * self.scale))
            self.ripples.append((rect.topleft, [pygame.transform.scale(f, scaled_size) for f in frames]))

    def follow(self, x, y):
        """Centre the camera on a map position, without showing anything outside the map."""
        view_width = self.screen_rect.width / self.scale
        view_height = self.screen_rect.height / self.scale
        camera_x = min(max(x - view_width / 2, 0), self.map_rect.width - view_width)
        camera_y = min(max(y - view_height / 2, 0), self.map_rect.height - view_height)
        self.camera = (camera_x, camera_y)
        # Whole screen pixels, so the ground and every sprite move together without jitter.
        self.origin = (self.topleft[0] - round(camera_x * self.scale), self.topleft[1] - round(camera_y * self.scale))

    def is_clear_path(self, rect, margin=PATH_EDGE_MARGIN):
        """True if a map-pixel rect lies inside the map, entirely on path tiles (keeping `margin`
        pixels away from non-path tiles, whose grass border is drawn on the path's edge tiles),
        and touches no decor."""
        if not self.map_rect.contains(rect):
            return False
        rect = rect.inflate(2 * margin, 2 * margin)
        for row in range(rect.top // TILE_SIZE, (rect.bottom - 1) // TILE_SIZE + 1):
            for column in range(rect.left // TILE_SIZE, (rect.right - 1) // TILE_SIZE + 1):
                if not is_path(self.level_map, column, row):
                    return False
        return rect.collidelist(self.decor_rects) == -1

    def decor_images(self):
        """(base y, current image, map position) of every decor piece, swaying pieces leaning
        by however much the breeze bends them right now."""
        time = pygame.time.get_ticks() / 1000
        images = []
        for base_y, frames, position, phase, period, fps in self.decor:
            if len(frames) == 1:
                images.append((base_y, frames[0], position))
                continue
            if fps:
                # Looping animation (the banners), out of step with each other by their phase.
                index = int((time + phase * len(frames) / fps) * fps) % len(frames)
                images.append((base_y, frames[index], position))
                continue
            middle = len(frames) // 2
            step = round(middle * math.sin(2 * math.pi * (time / period + phase)))
            images.append((base_y, frames[middle + step], position))
        return images

    def to_screen(self, x, y):
        """Convert a map position (native pixels) to a screen position."""
        return (self.origin[0] + round(x * self.scale), self.origin[1] + round(y * self.scale))

    def to_map(self, screen_pos):
        """Convert a screen position to a map position (native pixels)."""
        return ((screen_pos[0] - self.origin[0]) / self.scale, (screen_pos[1] - self.origin[1]) / self.scale)

    def is_on_screen(self, x, y):
        return self.screen_rect.collidepoint(self.to_screen(x, y))

    def draw(self, screen, actors=(), overlays=(), ground_overlays=()):
        """Draw the ground (and ground overlays such as the placement grid), then decor and
        actors sorted by base y (lower is nearer), then overlays (such as arrows in flight) on top.

        Actors need a `base_y` attribute; actors and overlays need `draw(screen, view)`.
        """
        # Only the part of the ground in view, and everything clipped to it.
        previous_clip = screen.get_clip()
        screen.set_clip(self.screen_rect)
        visible = self.screen_rect.move(-self.origin[0], -self.origin[1])
        screen.blit(self.ground, self.screen_rect.topleft, visible)
        ripple_frame = int(pygame.time.get_ticks() / 1000 / RIPPLE_FRAME_TIME) % RIPPLE_FRAMES
        for position, frames in self.ripples:
            screen.blit(frames[ripple_frame], self.to_screen(*position))
        for overlay in ground_overlays:
            overlay.draw(screen, self)
        # On equal base y, decor is drawn after actors: towers and buildings stand on grid lines,
        # which tree bases often share, and a canopy must stay in front of them.
        drawables = [(base_y, 1, image, self.to_screen(*pos)) for base_y, image, pos in self.decor_images()]
        drawables += [(actor.base_y, 0, actor, None) for actor in actors]
        for _, kind, item, pos in sorted(drawables, key=lambda entry: (entry[0], entry[1])):
            if kind == 1:
                screen.blit(item, pos)
            else:
                item.draw(screen, self)
        for overlay in overlays:
            overlay.draw(screen, self)
        screen.set_clip(previous_clip)
