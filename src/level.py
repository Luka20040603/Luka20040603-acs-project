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

# Level 1 enemy routes: waypoints (tile column, row) along the middle of each lane.
# They start and end just off the map, so enemies walk in from the left and out on the right.
LEVEL_1_PATHS = (
    # Top lane, then down into the merged lane
    ((-2, 3), (6, 3), (6, 8), (17, 8), (17, 4), (24, 4), (24, 12), (33, 12)),
    # Bottom lane, then up into the merged lane
    ((-2, 14), (11, 14), (11, 8), (17, 8), (17, 4), (24, 4), (24, 12), (33, 12)),
)

# Every playable level, in the order shown on the level select screen.
LEVELS = (
    # Optional "ponds": (column, row, width, height) in tiles, on grass with no decor on them.
    {"name": "Level 1", "map": LEVEL_1_MAP, "decor": LEVEL_1_DECOR, "paths": LEVEL_1_PATHS},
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


def decor_base_y(name, row, sprite):
    """Map y of the decor's base line, used to sort it against other objects."""
    top = row * TILE_SIZE
    if name in DECOR_COLLIDERS:
        x, y, width, height = DECOR_COLLIDERS[name]
        return top + y + height
    return top + sprite.get_bounding_rect().bottom


def decor_colliders(decor):
    """Return map-space rects that block movement (tree trunks and rock bases)."""
    rects = []
    for name, column, row in decor:
        if name in DECOR_COLLIDERS:
            x, y, width, height = DECOR_COLLIDERS[name]
            rects.append(pygame.Rect(column * TILE_SIZE + x, row * TILE_SIZE + y, width, height))
    return rects


# Trees only block tower placement around their trunk (plus this margin, in map pixels
# on every side); a tower may overlap the canopy.
TREE_DECOR = ("oak_tree", "small_tree")
TREE_PLACEMENT_MARGIN = 4


def decor_placement_blockers(decor):
    """Map-space rects where towers can't be placed: tree trunks with a margin, and the
    whole visible sprite of the other blocking decor (rocks, stumps, logs)."""
    sprites = load_decor_sprites()
    rects = []
    for name, column, row in decor:
        if name not in DECOR_COLLIDERS:
            continue
        if name in TREE_DECOR:
            rect = pygame.Rect(DECOR_COLLIDERS[name]).inflate(2 * TREE_PLACEMENT_MARGIN, 2 * TREE_PLACEMENT_MARGIN)
        else:
            rect = sprites[name].get_bounding_rect()
        rects.append(rect.move(column * TILE_SIZE, row * TILE_SIZE))
    return rects


# Ponds: the shore comes from Water_Tile.png (its 3 x 3 pond in rows 0-2), with the water
# recoloured to the dark water of the corruption pack, whose moving ripples are drawn on top.
WATER_TILE_FILE = "Water_Tile.png"
SHORE_WATER_COLOR = (0, 149, 233)  # water colours in Water_Tile.png ...
SHORE_RIM_COLOR = (0, 109, 168)
POND_WATER_COLOR = (52, 54, 74)  # ... and what they become (the corruption pack's water)
POND_RIM_COLOR = (38, 40, 58)
RIPPLE_FILE = os.path.join(MAP_DIR, "Corruption Tiles", "water_detilazation.png")
RIPPLE_FRAME_HEIGHT = 208  # the sheet holds 6 animation frames stacked vertically
RIPPLE_FRAMES = 6
RIPPLE_FRAME_TIME = 0.15  # seconds per frame (as in the pack's Tiled map)
RIPPLE_OFFSET = (16, 142)  # which part of a frame shows in the pond (an evenly rippled area)
POND_COLLIDER_INSET = 4  # map pixels of shore you can walk on
PATH_EDGE_MARGIN = 10  # the path edge tiles are grass for their outer 8-10 map pixels


def pond_rect(pond):
    column, row, width, height = pond
    return pygame.Rect(column * TILE_SIZE, row * TILE_SIZE, width * TILE_SIZE, height * TILE_SIZE)


def draw_pond(ground, pond):
    """Draw a pond's shore and dark water onto the ground; return the mask of its water pixels."""
    sheet = pygame.image.load(os.path.join(MAP_TILES_DIR, WATER_TILE_FILE)).convert_alpha()
    column, row, width, height = pond
    for y in range(height):
        for x in range(width):
            sheet_column = 0 if x == 0 else 2 if x == width - 1 else 1
            sheet_row = 0 if y == 0 else 2 if y == height - 1 else 1
            tile = sheet.subsurface((sheet_column * TILE_SIZE, sheet_row * TILE_SIZE, TILE_SIZE, TILE_SIZE))
            ground.blit(tile, ((column + x) * TILE_SIZE, (row + y) * TILE_SIZE))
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


class LevelView:
    """A level drawn for one screen size.

    The ground (tiles) is one pre-scaled image. Decor sprites are kept separate
    so they can be depth-sorted with moving objects each frame.
    """

    def __init__(self, level_map, decor, screen_size, ponds=()):
        ground = draw_ground(level_map)
        native_ripples = [(pond_rect(pond), pond_ripple_frames(pond, draw_pond(ground, pond))) for pond in ponds]
        self.map_rect = ground.get_rect()  # map bounds in native pixels
        self.level_map = level_map
        # Ponds block walking (except a strip of shore) and tower placement.
        pond_rects = [pond_rect(pond) for pond in ponds]
        self.colliders = decor_colliders(decor) + [rect.inflate(-2 * POND_COLLIDER_INSET, -2 * POND_COLLIDER_INSET) for rect in pond_rects]
        self.placement_blockers = decor_placement_blockers(decor) + pond_rects
        sprites = load_decor_sprites()
        self.decor_rects = [sprites[name].get_bounding_rect().move(column * TILE_SIZE, row * TILE_SIZE) for name, column, row in decor]

        screen_width, screen_height = screen_size
        self.scale = min(screen_width / ground.get_width(), screen_height / ground.get_height())
        size = (round(ground.get_width() * self.scale), round(ground.get_height() * self.scale))
        self.ground = pygame.transform.scale(ground, size)
        self.topleft = ((screen_width - size[0]) // 2, (screen_height - size[1]) // 2)

        sprites = load_decor_sprites()
        scaled_sprites = {}
        self.decor = []  # (base y in map pixels, scaled sprite, screen position)
        for name, column, row in decor:
            sprite = sprites[name]
            if name not in scaled_sprites:
                scaled_size = (round(sprite.get_width() * self.scale), round(sprite.get_height() * self.scale))
                scaled_sprites[name] = pygame.transform.scale(sprite, scaled_size)
            screen_pos = self.to_screen(column * TILE_SIZE, row * TILE_SIZE)
            self.decor.append((decor_base_y(name, row, sprite), scaled_sprites[name], screen_pos))

        self.ripples = []  # (screen position, scaled frames) per pond
        for rect, frames in native_ripples:
            scaled_size = (round(rect.width * self.scale), round(rect.height * self.scale))
            self.ripples.append((self.to_screen(*rect.topleft), [pygame.transform.scale(f, scaled_size) for f in frames]))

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

    def to_screen(self, x, y):
        """Convert a map position (native pixels) to a screen position."""
        return (self.topleft[0] + round(x * self.scale), self.topleft[1] + round(y * self.scale))

    def draw(self, screen, actors=(), overlays=()):
        """Draw the ground, then decor and actors sorted by base y (lower is nearer),
        then overlays (such as arrows in flight) on top.

        Actors need a `base_y` attribute; actors and overlays need `draw(screen, view)`.
        """
        screen.blit(self.ground, self.topleft)
        ripple_frame = int(pygame.time.get_ticks() / 1000 / RIPPLE_FRAME_TIME) % RIPPLE_FRAMES
        for position, frames in self.ripples:
            screen.blit(frames[ripple_frame], position)
        # Clip to the map so enemies walking in from off-screen never draw over the letterbox.
        previous_clip = screen.get_clip()
        screen.set_clip(pygame.Rect(self.topleft, self.ground.get_size()))
        drawables = [(base_y, 0, sprite, pos) for base_y, sprite, pos in self.decor]
        drawables += [(actor.base_y, 1, actor, None) for actor in actors]
        for _, kind, item, pos in sorted(drawables, key=lambda entry: (entry[0], entry[1])):
            if kind == 0:
                screen.blit(item, pos)
            else:
                item.draw(screen, self)
        for overlay in overlays:
            overlay.draw(screen, self)
        screen.set_clip(previous_clip)
