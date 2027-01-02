"""Non-combat buildings: built from the tower bar like towers, but they don't shoot.

The food table makes a food item, floating above it, every `food_interval` seconds; the
player eats it with E while standing next to the table. The windmill drops a coin every
`coin_interval` seconds onto a free spot around it that the player can walk to.
"""

import math
import os
from collections import deque

import pygame

from animation import SPRITE_SCALE, remember_scales
from food import Food
from level import TILE_SIZE
from tower import (
    CONSTRUCTION_FILE,
    INVALID_TINT,
    PLACEMENT_ALPHA,
    VALID_TINT,
    BUILD_TIME,
    LEVEL_PRODUCTION_INTERVAL,
    Tower,
    load_image,
    scale_image,
    tinted,
)

BUILDINGS_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "assets", "Buildings")

# Food tables and windmills have health only for the wild orcs (src/orc.py), whose axe takes 20
# a hit; at 0 the building disappears (Game.update_level). Bow demons never shoot them.
BUILDING_MAX_HEALTH = 200

BUILDING_TYPES = {
    "food_table": {
        # Generated with PixelLab after Inspiration/food table.png, in the game's top-down view
        # (outline recoloured to the towers' (20, 16, 18), ground shadow added between the legs).
        "file": os.path.join(BUILDINGS_DIR, "Food_Table.png"),
        "cost": 10,
        "food_interval": 25.0,  # seconds between food drops: 50 health, 2.5 enemy hits, every 25 s
        "level_every": 2,  # levels up after every 2 food items it makes
    },
    "windmill": {
        # Generated with PixelLab (create_image_pro_flash, the cannon/ballista base as the style
        # reference) after Inspiration/windmill.png: a stone base with a door under a small red
        # roof, a wooden body with a lattice window, a red domed cap and four cloth sails in an X
        # (outer edge recoloured to (20, 16, 18), ground shadow added). 32 px wide like its cell;
        # it rises above the cell like the towers. Windmill.png is the building without its
        # sails (PixelLab inpainting where the sails were, cleaned up by hand); the sails turn:
        # Windmill_Sails.png is a strip of `sail_frames` 32x32 frames over a quarter turn (the
        # four arms repeat every 90 degrees, so it loops), drawn over its top-left.
        "file": os.path.join(BUILDINGS_DIR, "Windmill.png"),
        "sails_file": os.path.join(BUILDINGS_DIR, "Windmill_Sails.png"),
        "sail_frames": 6,
        "sail_fps": 8,  # 24 frames per full turn: one turn every 3 s
        "cost": 15,
        "coin_interval": 12.0,  # seconds between coins: 5 a minute, pays for itself in 3 minutes
        "level_every": 5,  # levels up after every 5 coins it drops
    },
}

# Windmill coins land this far (map pixels) beyond the windmill, in one of 8 directions: beyond
# its cell at the sides and bottom, beyond the top of its sprite to the north (so the sails and
# cap never hide a coin).
WINDMILL_COIN_DISTANCE = (6, TILE_SIZE * 2 / 3)  # at most 2/3 of a tile
WINDMILL_COIN_SEARCH_STEP = 4  # map pixels between the rings searched when all 8 directions are blocked
WINDMILL_COIN_SEARCH_MAX = 2 * 48  # farthest (map pixels, from the cell's edge) that search goes
WINDMILL_COIN_SEARCH_ANGLES = 24  # spots tried on each ring

FOOD_FLOAT_HEIGHT = 3  # map pixels between the table's top and the floating food
FOOD_BOB_HEIGHT = 2  # map pixels the floating food moves up and down
FOOD_BOB_PERIOD = 1.6  # seconds per bob
TABLE_REACH = 12  # map pixels around the table's footprint where the player can eat
TABLE_OUTLINE_COLOR = (255, 255, 255)
EAT_PROMPT_GAP = 3  # map pixels between the food and the E key
EAT_PROMPT_BLINK = 0.4  # seconds the E key is shown, then hidden
# The E key: a key cap with a border, a light background, the letter and a shaded front edge.
EAT_KEY_PIXELS = (
    ".#########.",
    "#wwwwwwwww#",
    "#ww#####ww#",
    "#ww#wwwwww#",
    "#ww####www#",
    "#ww#wwwwww#",
    "#ww#####ww#",
    "#wwwwwwwww#",
    "#sssssssss#",
    ".#########.",
)
EAT_KEY_COLORS = {"#": (20, 16, 18), "w": (234, 212, 170), "s": (184, 145, 110)}


def eat_key_image():
    image = pygame.Surface((len(EAT_KEY_PIXELS[0]), len(EAT_KEY_PIXELS)), pygame.SRCALPHA)
    for y, row in enumerate(EAT_KEY_PIXELS):
        for x, char in enumerate(row):
            if char in EAT_KEY_COLORS:
                image.set_at((x, y), EAT_KEY_COLORS[char])
    return image


def outline_image(image, color):
    """A 1 px outline around the opaque pixels of `image`, on a canvas 1 px bigger on every side."""
    mask = pygame.mask.from_surface(image)
    grown = pygame.mask.Mask((image.get_width() + 2, image.get_height() + 2))
    for dx, dy in ((0, 1), (1, 0), (2, 1), (1, 2)):
        grown.draw(mask, (dx, dy))
    grown.erase(mask, (1, 1))
    return grown.to_surface(setcolor=color, unsetcolor=(0, 0, 0, 0))


class BuildingSprite:
    """The image of one building type, with what the tower bar and placement need (the same
    attributes as `TowerSprite`)."""

    def __init__(self, name, building_type, food_sprites):
        self.name = name
        self.tower_type = building_type
        self.food_sprites = food_sprites
        image = load_image(building_type["file"])
        if "sails_file" in building_type:
            # One full image per sail frame: the building with that frame of the sails on top.
            sails = load_image(building_type["sails_file"])
            size = sails.get_height()
            frames = []
            for index in range(building_type["sail_frames"]):
                frame = image.copy()
                frame.blit(sails, (0, 0), (index * size, 0, size, size))
                frames.append(frame)
        else:
            frames = [image]
        area = frames[0].get_bounding_rect()
        for frame in frames[1:]:
            area.union_ip(frame.get_bounding_rect())
        self.native_frames = [frame.subsurface(area).copy() for frame in frames]
        self.native_image = self.native_frames[0]
        self.native_outline = outline_image(self.native_image, TABLE_OUTLINE_COLOR)
        self.native_construction = load_image(CONSTRUCTION_FILE)
        self.native_eat_key = eat_key_image()
        self.scale = None

    @remember_scales
    def set_scale(self, scale):
        if scale == self.scale:
            return
        self.scale = scale
        scale *= SPRITE_SCALE
        self.frames = [scale_image(frame, scale) for frame in self.native_frames]
        self.image = self.frames[0]
        self.valid_preview = tinted(self.image, VALID_TINT, PLACEMENT_ALPHA)
        self.invalid_preview = tinted(self.image, INVALID_TINT, PLACEMENT_ALPHA)
        self.construction = scale_image(self.native_construction, scale)
        self.outline = scale_image(self.native_outline, scale)
        self.outline_offset = round(scale)  # the outline canvas is 1 image pixel bigger
        self.eat_key = scale_image(self.native_eat_key, scale)

    def topleft(self, view, footprint):
        """Screen position of the image's top-left, with its bottom centre on the footprint's
        bottom centre."""
        screen_x, screen_y = view.to_screen(footprint.centerx, footprint.bottom)
        return round(screen_x - self.image.get_width() / 2), round(screen_y - self.image.get_height())

    def draw(self, screen, view, footprint, image=None):
        screen.blit(image or self.image, self.topleft(view, footprint))

    def create(self, footprint):
        return self.tower_type["class"](self, footprint)


class FoodTable(Tower):
    """A food table. After its construction it counts down `food_interval` seconds and makes a
    food item that floats above it until it is eaten (`eat`) or has decayed (blinked away);
    then the countdown starts again. No countdown is shown while there is food."""

    def __init__(self, sprite, footprint):
        # Only what a placed building needs from Tower (no weapon).
        self.sprite = sprite
        self.tower_type = sprite.tower_type
        self.footprint = footprint
        self.overlay = None
        self.highlighted = False  # white outline while the player can eat (set by Game.draw_level)
        self.build_time_left = BUILD_TIME
        self.level = 1
        self.produced = 0  # food items made, toward its next level
        self.ready_glow = False
        self.food_time_left = self.food_interval
        self.food = None  # the floating Food, if there is one
        self.health = BUILDING_MAX_HEALTH  # orcs hack at it; at 0 it is gone
        self.removed = False

    @property
    def food_interval(self):
        return self.tower_type["food_interval"] * LEVEL_PRODUCTION_INTERVAL[self.level - 1]

    def countdown(self):
        if self.building:
            return self.build_time_left
        return None if self.food else self.food_time_left

    def update(self, dt, enemies, projectiles):
        if self.building:
            self.build_time_left = max(0.0, self.build_time_left - dt)
            return
        if self.food:
            self.food.update(dt)
            if self.food.removed:
                self.eat()  # decayed: gone, and the countdown starts again
            return
        self.food_time_left -= dt
        if self.food_time_left <= 0:
            top = self.footprint.bottom - self.sprite.native_image.get_height() * SPRITE_SCALE
            self.food = Food(self.sprite.food_sprites, (self.footprint.centerx, top - FOOD_FLOAT_HEIGHT))
            self.produced += 1

    def eat(self):
        """Remove the food and start the countdown to the next one."""
        self.food = None
        self.food_time_left = self.food_interval

    def food_screen_rect(self, view):
        """Screen rect of the floating food, bobbing by whole map pixels."""
        phase = pygame.time.get_ticks() / 1000 / FOOD_BOB_PERIOD * 2 * math.pi
        bob = round(FOOD_BOB_HEIGHT * (math.sin(phase) - 1) / 2)
        image = self.food.image()
        x, y = view.to_screen(self.food.rect.x, self.food.rect.y + bob)
        return image.get_rect(topleft=(round(x), round(y)))

    def images(self, view):
        if self.building:
            return [(self.sprite.construction, self.construction_rect(view).topleft)]
        left, top = self.sprite.topleft(view, self.footprint)
        images = []
        if self.highlighted:
            offset = self.sprite.outline_offset
            images.append((self.sprite.outline, (left - offset, top - offset)))
        images.append((self.sprite.image, (left, top)))
        return images  # the floating food is drawn on top of everything (FloatingFood)

    def in_reach(self, feet):
        """True if the player's feet rect is next to the table."""
        return feet.colliderect(self.footprint.inflate(2 * TABLE_REACH, 2 * TABLE_REACH))


class FloatingFood:
    """A table's floating food, drawn as an overlay so it is in front of every sprite."""

    def __init__(self, table):
        self.table = table

    def draw(self, screen, view):
        screen.blit(self.table.food.image(), self.table.food_screen_rect(view))


class EatPrompt:
    """The flashing E key next to a table's floating food, drawn as an overlay."""

    def __init__(self, table):
        self.table = table

    def draw(self, screen, view):
        if (pygame.time.get_ticks() / 1000 / EAT_PROMPT_BLINK) % 2 >= 1:
            return
        food = self.table.food_screen_rect(view)
        key = self.table.sprite.eat_key
        screen.blit(key, key.get_rect(midleft=(food.right + round(EAT_PROMPT_GAP * view.scale), food.centery)))


def reachable_tiles(map_rect, blockers, start):
    """The (column, row) tiles the player can walk to from map position `start`: a flood fill
    through the tiles that overlap none of `blockers` (the start tile always counts)."""
    columns, rows = map_rect.width // TILE_SIZE, map_rect.height // TILE_SIZE

    def free(column, row):
        tile = pygame.Rect(column * TILE_SIZE, row * TILE_SIZE, TILE_SIZE, TILE_SIZE)
        return tile.collidelist(blockers) == -1

    first = (int(start[0] // TILE_SIZE), int(start[1] // TILE_SIZE))
    reached = {first}
    queue = deque([first])
    while queue:
        column, row = queue.popleft()
        for next_tile in ((column + 1, row), (column - 1, row), (column, row + 1), (column, row - 1)):
            if next_tile not in reached and 0 <= next_tile[0] < columns and 0 <= next_tile[1] < rows and free(*next_tile):
                reached.add(next_tile)
                queue.append(next_tile)
    return reached


class Windmill(Tower):
    """A windmill. After its construction it drops a coin every `coin_interval` seconds (see
    `coin_landing`); its countdown always shows the time to the next coin."""

    def __init__(self, sprite, footprint):
        # Only what a placed building needs from Tower (no weapon).
        self.sprite = sprite
        self.tower_type = sprite.tower_type
        self.footprint = footprint
        self.overlay = None
        self.highlighted = False
        self.build_time_left = BUILD_TIME
        self.level = 1
        self.produced = 0  # coins dropped, toward its next level
        self.ready_glow = False
        self.coin_time_left = self.coin_interval
        self.coins_ready = 0  # coins due to drop (handled by Game.update_level)
        self.sail_time = 0.0  # seconds the sails have turned (only while the level runs)
        self.health = BUILDING_MAX_HEALTH  # orcs hack at it; at 0 it is gone
        self.removed = False

    @property
    def coin_interval(self):
        return self.tower_type["coin_interval"] * LEVEL_PRODUCTION_INTERVAL[self.level - 1]

    def countdown(self):
        return self.build_time_left if self.building else self.coin_time_left

    def update(self, dt, enemies, projectiles):
        if self.building:
            self.build_time_left = max(0.0, self.build_time_left - dt)
            return
        self.sail_time += dt
        self.coin_time_left -= dt
        if self.coin_time_left <= 0:
            self.coins_ready += 1
            self.produced += 1
            self.coin_time_left += self.coin_interval

    def images(self, view):
        if self.building:
            return [(self.sprite.construction, self.construction_rect(view).topleft)]
        frame = int(self.sail_time * self.tower_type["sail_fps"]) % len(self.sprite.frames)
        return [(self.sprite.frames[frame], self.sprite.topleft(view, self.footprint))]

    @property
    def sprite_area(self):
        """The map area its finished sprite covers (it rises above its cell)."""
        width, height = self.sprite.native_image.get_size()
        rect = pygame.Rect(0, 0, round(width * SPRITE_SCALE), round(height * SPRITE_SCALE))
        rect.midbottom = self.footprint.midbottom
        return rect

    @property
    def entrance(self):
        """Where its coins start (map pixels): its door, at the bottom centre of its cell (so a
        coin is drawn in front of the windmill from the start; see Coin.base_y)."""
        return (self.footprint.centerx, self.footprint.bottom)

    def coin_landing(self, coin_size, map_rect, blockers, reachable, rng):
        """Where the next coin lands (its bottom centre, map pixels): a spot just outside the
        windmill in a random one of the 8 directions whose spot is free (inside the map, clear of
        `blockers`, on a `reachable` tile). If all 8 are blocked, the nearest free spot on rings
        further out; if there is none, the entrance."""
        width, height = coin_size

        def rect_at(x, y):
            return pygame.Rect(round(x - width / 2), round(y - height), width, height)

        def free(x, y):
            rect = rect_at(x, y)
            tile = (int(x // TILE_SIZE), int((y - 1) // TILE_SIZE))
            return (
                map_rect.contains(rect)
                and rect.collidelist(blockers) == -1
                and not rect.colliderect(self.sprite_area)
                and tile in reachable
            )

        cell = self.footprint
        spots = []
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                if dx == dy == 0:
                    continue
                gap = rng.uniform(*WINDMILL_COIN_DISTANCE)
                x = {-1: cell.left - gap - width / 2, 0: cell.centerx, 1: cell.right + gap + width / 2}[dx]
                y = {-1: self.sprite_area.top - gap, 0: cell.centery + height / 2, 1: cell.bottom + gap + height}[dy]
                if free(x, y):
                    spots.append((x, y))
        if spots:
            return rng.choice(spots)
        for distance in range(WINDMILL_COIN_SEARCH_STEP, WINDMILL_COIN_SEARCH_MAX + 1, WINDMILL_COIN_SEARCH_STEP):
            for index in range(WINDMILL_COIN_SEARCH_ANGLES):
                angle = 2 * math.pi * index / WINDMILL_COIN_SEARCH_ANGLES
                x = cell.centerx + math.cos(angle) * (cell.width / 2 + distance)
                y = cell.centery + math.sin(angle) * (cell.height / 2 + distance) + height / 2
                if free(x, y):
                    return (x, y)
        return self.entrance


BUILDING_TYPES["food_table"]["class"] = FoodTable
BUILDING_TYPES["windmill"]["class"] = Windmill
