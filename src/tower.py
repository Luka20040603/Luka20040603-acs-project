"""Towers: the sprites of a tower type, placed towers that shoot, their bolts, and placement checks."""

import functools
import math
import os

import pygame

from animation import SPRITE_SCALE, angle_toward, remember_scales, rotate_offset, rotated
from level import PATH, TILE_SIZE
from text import render_outlined_text
from upgrade import ready_outline, ready_outline_alpha

TOWER_PACK_DIR = os.path.join(
    os.path.dirname(os.path.abspath(__file__)), "..", "assets", "Towers", "Foozle_2DS0017_Spire_TowerPack_1"
)
_WEAPONS_DIR = os.path.join("Towers Weapons", "Tower 01", "Spritesheets")
CUSTOM_TOWERS_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "assets", "Towers", "Custom")

# Tower types. Sheets are horizontal strips of equal frames; sprites point up. Bases, weapons
# and projectiles are drawn at SPRITE_SCALE (1 image pixel = 1.5 map pixels; projectiles are drawn at
# projectile_scale); the impact is the tower pack's, drawn at impact_scale.
# Ballista: the cannon's base, crossbow and bolt drawn pixel by pixel.
# Cannon: the base started from tower 1's base so the two match; the cannon is drawn pixel by
# pixel from above like the crossbow, in its palette, after Inspiration/cannon.png (iron barrel
# with rings on a wooden carriage with four wheels). The firing frames are the cannon recoiling
# along its barrel.
# Wizard tower: generated with PixelLab after Inspiration/Wizard tower.png (styled after the
# cannon/ballista base, seen from the front like it; no wizard on the roof), stone darkened by
# hand; it has no weapon: its fireball (drawn pixel by pixel in the colours of the tower's
# window glow) starts from the middle of its roof.
TOWER_TYPES = {
    "ballista": {
        "base_file": os.path.join(CUSTOM_TOWERS_DIR, "Tower_02_Base.png"),  # same base as the cannon
        "rubble_file": os.path.join(CUSTOM_TOWERS_DIR, "Rubble.png"),  # left when it is destroyed
        # Frame 0 is the loaded crossbow at rest, then (like the pack's crossbow) the shot,
        # the arms settling and, in the last reload_frames, the string being slowly pulled
        # back. The frames have no bolt: the projectile sprite is drawn on the crossbow while
        # it is loaded and flies from there.
        "weapon_file": os.path.join(CUSTOM_TOWERS_DIR, "Tower_01_Weapon.png"),
        "weapon_frame": (32, 32),
        "weapon_fps": 12,  # loaded, shot and arms settling
        "reload_frames": 9,
        "reload_time": 0.55,  # seconds to pull the string back (the reload frames), within the fire interval at level 3
        "weapon_release_frame": 1,  # the frame where the bolt leaves the crossbow
        "shot_sound": "ballista_shot",  # sound.COMBAT_SOUNDS name, played when it fires (on screen)
        "projectile_file": os.path.join(CUSTOM_TOWERS_DIR, "Tower_01_Bolt.png"),
        "projectile_frame": (6, 20),
        # Where the projectile starts, from the pivot (weapon pixels, pointing up); with
        # projectile_shown_loaded it is also drawn there on the weapon until it is fired.
        "projectile_rest": (0, -5),
        "projectile_shown_loaded": True,
        "projectile_scale": 1,
        "projectile_fps": 12,
        "impact_file": os.path.join(_WEAPONS_DIR, "Tower 01 - Weapon - Impact.png"),
        "impact_frame": (64, 64),
        "impact_frames": 5,  # the sheet's 6th frame is empty
        "impact_fps": 12,
        "impact_scale": 0.5,  # the pack is drawn at half size to fit the 16 px tile grid
        "platform": (16, 10),  # centre of the hollow top of the base (base pixels)
        "weapon_pivot": (16, 17),  # middle of the crossbow, placed on the platform (weapon pixels)
        "turn_speed": 180,  # turns smoothly like the cannon (see the cannon's entry)
        "aim_tolerance": 5,
        # Balance: the three towers deal about the same damage per coin (2-2.5 per second per coin);
        # the dearer ones deal more per grid cell, which is the scarce thing. The ballista is the
        # cheap, fast single-target tower: 25 every 1.25 s = 20 damage per second for 8 coins.
        "cost": 5,
        "max_health": 100,  # cheap but fragile: half the other towers' health
        # Shoots enemies standing in its own grid cell or the cells around it (1 = the 8
        # neighbouring cells, a 3 x 3-cell square).
        "range_cells": 1,
        "fire_interval": 1.25,  # seconds between shots (the whole animation takes about 1 s)
        "damage": 17,  # 3 hits on a new enemy (50 health); the soldier's arrows deal 25
        "projectile_speed": 160,  # map pixels per second, same as the soldier's arrows
    },
    "cannon": {
        "base_file": os.path.join(CUSTOM_TOWERS_DIR, "Tower_02_Base.png"),
        "rubble_file": os.path.join(CUSTOM_TOWERS_DIR, "Rubble.png"),
        # Frame 0 is the cannon at rest; it is pushed back 3 map pixels when it fires and
        # slides back into place. Each frame holds the whole cannon; 36 px tall for the recoil.
        "weapon_file": os.path.join(CUSTOM_TOWERS_DIR, "Tower_02_Weapon.png"),
        "weapon_frame": (32, 36),
        "weapon_fps": 12,
        "reload_frames": 0,
        "reload_time": 0,
        "weapon_release_frame": 1,  # the frame where the cannonball leaves the barrel
        "shot_sound": "cannon_shot",
        "projectile_file": os.path.join(CUSTOM_TOWERS_DIR, "Tower_02_Ball.png"),
        "projectile_frame": (10, 10),
        "projectile_rest": (0, -16),  # the muzzle
        "projectile_shown_loaded": False,
        "projectile_scale": 0.6,  # 10 px ball -> 6 map pixels, the width of the barrel
        "projectile_fps": 12,
        "impact_file": os.path.join(_WEAPONS_DIR, "Tower 01 - Weapon - Impact.png"),
        "impact_frame": (64, 64),
        "impact_frames": 5,
        "impact_fps": 12,
        "impact_scale": 0.5,
        "platform": (16, 10),  # centre of the hollow top of the base (base pixels)
        "weapon_pivot": (16, 19),  # middle of the cannon's carriage (weapon pixels, at rest)
        # The cannon turns toward its target at turn_speed (degrees per second) instead of
        # snapping, and fires once it points within aim_tolerance degrees of it.
        "turn_speed": 180,
        "aim_tolerance": 5,
        # The heavy tower: 75 every 3 s = 25 damage per second for 12 coins (kills a calm enemy in 2 shots).
        "cost": 10,
        "range_cells": 1,
        "fire_interval": 3.0,
        "damage": 30,  # 2 hits on a new enemy
        "projectile_speed": 120,
    },
    "wizard": {
        "base_file": os.path.join(CUSTOM_TOWERS_DIR, "Tower_03_Base.png"),
        # Its own rubble: the dark stone base with the glowing doorway and broken roof crystals.
        "rubble_file": os.path.join(CUSTOM_TOWERS_DIR, "Rubble_Wizard.png"),
        "weapon_file": None,  # no weapon: the fireball appears on the roof and flies from there
        "reload_frames": 0,
        "weapon_release_frame": 0,
        "shot_sound": "fireball_shot",
        "projectile_file": os.path.join(CUSTOM_TOWERS_DIR, "Tower_03_Fireball.png"),
        # 5 frames after Inspiration/trailing fireaball.gif: an uneven flickering core and a
        # ragged back burning off into flames and embers.
        "projectile_frame": (13, 24),
        "projectile_rest": (0, 0),  # starts at the platform
        "projectile_shown_loaded": False,
        "projectile_scale": 0.6,
        "projectile_fps": 10,  # 0.1 s a frame, like the inspiration
        "impact_file": os.path.join(_WEAPONS_DIR, "Tower 01 - Weapon - Impact.png"),
        "impact_frame": (64, 64),
        "impact_frames": 5,
        "impact_fps": 12,
        "impact_scale": 0.5,
        "platform": (16, 9),  # middle of the roof (base pixels)
        # The strongest per cell: 50 every 1.6 s = 31 damage per second for 16 coins.
        "cost": 15,
        "range_cells": 1,
        "fire_interval": 1.6,
        "damage": 25,  # 2 hits on a new enemy
        "projectile_speed": 120,
    },
}

# Tiles a tower occupies (columns, rows): its 32 px wide base drawn at SPRITE_SCALE is 48 map px.
FOOTPRINT_TILES = (3, 3)
# Towers are placed on a grid of cells the size of one footprint, aligned to the map's top-left
# (level 1's 63 x 36 tiles make 21 x 12 cells). While placing, lines around buildable cells show.
GRID_CELL_TILES = FOOTPRINT_TILES
# Levels: a tower starts at level 1 and can level up (with E, see Game.upgradable_in_reach) once
# it has killed LEVEL_KILLS[level - 1] enemies in total. Each level multiplies the tower type's
# damage and fire interval: a level 3 tower deals 1.8 / 0.8 = 2.25 times the damage per second,
# keeping up (together with more towers) with enemies that have 2.2 times the health at enrage 10.
MAX_LEVEL = 3
LEVEL_KILLS = (8, 25)  # total kills to reach level 2 and level 3
LEVEL_DAMAGE = (1.0, 1.4, 1.8)
LEVEL_FIRE_INTERVAL = (1.0, 0.9, 0.8)
# Buildings level up too, after every `level_every` items they make (see building.py); each
# level multiplies their production interval.
LEVEL_PRODUCTION_INTERVAL = (1.0, 0.85, 0.7)
LEVEL_REACH = 12  # map pixels around the footprint where the soldier can level a tower up (as TABLE_REACH)
# A placed tower is a construction site for this many seconds before it is ready.
BUILD_TIME = 10.0
# The construction site (drawn after Inspiration/tower buillding.png), 32 x 32 like a tower base.
CONSTRUCTION_FILE = os.path.join(CUSTOM_TOWERS_DIR, "Construction.png")
BUILD_TIMER_HEIGHT = 8  # countdown font size, in map pixels
BUILD_TIMER_VISIBLE_HEIGHT = 7  # map pixels from the countdown's bottom to its digits' top (the font leaves space above them)
# Attack towers can be shot by bow demons; at 0 health a tower becomes rubble (25 calm arrows, 15 at enrage 10).
# A type's "max_health" overrides it (the ballista has 100).
TOWER_MAX_HEALTH = 200
# The small health bar above a damaged tower, in sprite pixels (drawn at SPRITE_SCALE).
TOWER_HEALTH_BAR_SIZE = (18, 4)  # with its 1 px outline
TOWER_HEALTH_BAR_GAP = 2  # map pixels between the tower and the bar
TOWER_HEALTH_COLORS = {"outline": (20, 16, 18), "empty": (54, 44, 48), "fill": (214, 52, 40), "shine": (246, 110, 80)}
BUILD_TIMER_OUTLINE = 1  # countdown outline width, in map pixels
BUILD_TIMER_COLOR = (255, 255, 255)
GRID_LINE_COLOR = (255, 255, 255)
GRID_LINE_ALPHA = 90

PLACEMENT_ALPHA = 150  # transparency of the tower while it is being placed
VALID_TINT = (90, 255, 90)
INVALID_TINT = (255, 80, 80)


def load_image(file):
    return pygame.image.load(os.path.join(TOWER_PACK_DIR, file)).convert_alpha()


def split_strip(image, frame_size, count=None):
    """Cut a horizontal strip into frames of frame_size."""
    width, height = frame_size
    count = count or image.get_width() // width
    return [image.subsurface((index * width, 0, width, height)).copy() for index in range(count)]


def scale_image(image, scale):
    width, height = image.get_size()
    return pygame.transform.scale(image, (max(1, round(width * scale)), max(1, round(height * scale))))


def centred_on_pivot(frame, pivot):
    """Pad a frame so `pivot` is its centre; rotating it then turns it about the pivot."""
    pivot_x, pivot_y = pivot
    half_width = max(pivot_x, frame.get_width() - pivot_x)
    half_height = max(pivot_y, frame.get_height() - pivot_y)
    padded = pygame.Surface((2 * half_width, 2 * half_height), pygame.SRCALPHA)
    padded.blit(frame, (half_width - pivot_x, half_height - pivot_y))
    return padded


def tinted(image, color, alpha):
    """A transparent, colour-tinted copy of an image (for the placement preview)."""
    copy = image.copy()
    copy.fill((*color, 255), special_flags=pygame.BLEND_RGBA_MULT)
    copy.set_alpha(alpha)
    return copy


# Demolish mode: every tower gets a translucent overlay, red for the one under the mouse.
DEMOLISH_OVERLAY = (255, 255, 255, 110)
DEMOLISH_HOVER_OVERLAY = (255, 60, 60, 140)


@functools.lru_cache(maxsize=512)
def silhouette(image, color):
    """The opaque pixels of `image` filled with `color` (r, g, b, alpha), cached per surface."""
    return pygame.mask.from_surface(image).to_surface(setcolor=color, unsetcolor=(0, 0, 0, 0))


def greyed_out(image):
    """A grey, darkened copy of an image (for towers the player cannot afford)."""
    grey = pygame.transform.grayscale(image)
    grey.fill((140, 140, 140, 255), special_flags=pygame.BLEND_RGBA_MULT)
    return grey


class TowerSprite:
    """The images of one tower type, scaled to the level's on-screen size.

    `native_image` (base + weapon at rest) is used for the HUD icon and the placement
    preview; placed towers draw the base and an animated, rotating weapon separately.
    """

    def __init__(self, tower_type):
        self.tower_type = tower_type
        base = load_image(tower_type["base_file"])
        # A tower without a weapon (the wizard tower) has no weapon frames.
        weapon_frames = []
        if tower_type["weapon_file"]:
            weapon_frames = split_strip(load_image(tower_type["weapon_file"]), tower_type["weapon_frame"])
        platform_x, platform_y = tower_type["platform"]

        # Base and resting weapon together, on a canvas big enough for both (the weapon may
        # reach above the base), then cropped. Everything is in map pixels.
        canvas = base.get_rect()
        if weapon_frames:
            pivot_x, pivot_y = tower_type["weapon_pivot"]
            weapon_rect = weapon_frames[0].get_rect(topleft=(platform_x - pivot_x, platform_y - pivot_y))
            canvas = canvas.union(weapon_rect)  # the bolt lies inside the weapon frame
        combined = pygame.Surface(canvas.size, pygame.SRCALPHA)
        combined.blit(base, (-canvas.x, -canvas.y))
        if weapon_frames:
            combined.blit(weapon_frames[0], (weapon_rect.x - canvas.x, weapon_rect.y - canvas.y))
        if tower_type["projectile_shown_loaded"]:
            projectile = load_image(tower_type["projectile_file"])
            rest_x, rest_y = tower_type["projectile_rest"]
            bolt_rect = projectile.get_rect(center=(platform_x + rest_x - canvas.x, platform_y + rest_y - canvas.y))
            combined.blit(projectile, bolt_rect)
        crop = combined.get_bounding_rect()
        self.native_image = combined.subsurface(crop).copy()
        self.native_base = pygame.Surface(crop.size, pygame.SRCALPHA)
        self.native_base.blit(base, (-canvas.x - crop.x, -canvas.y - crop.y))
        # Base bottom centre (sits on the footprint's bottom centre) and the weapon pivot.
        base_bottom = base.get_bounding_rect().bottom - canvas.y - crop.y
        self.native_anchor = (crop.width / 2, base_bottom)
        self.native_platform = (platform_x - canvas.x - crop.x, platform_y - canvas.y - crop.y)

        self.native_weapon_frames = [centred_on_pivot(frame, tower_type["weapon_pivot"]) for frame in weapon_frames]
        # Seconds each weapon frame is shown while firing (none without a weapon: it fires at once).
        reload_frames = tower_type["reload_frames"]
        self.weapon_frame_times = []
        if weapon_frames:
            self.weapon_frame_times = [1 / tower_type["weapon_fps"]] * (len(weapon_frames) - reload_frames)
        if reload_frames:
            self.weapon_frame_times += [tower_type["reload_time"] / reload_frames] * reload_frames
        self.native_projectile_frames = split_strip(
            load_image(tower_type["projectile_file"]), tower_type["projectile_frame"]
        )
        self.native_impact_frames = split_strip(
            load_image(tower_type["impact_file"]), tower_type["impact_frame"], tower_type["impact_frames"]
        )
        self.native_construction = load_image(CONSTRUCTION_FILE)
        self.rubble = RubbleSprite(tower_type["rubble_file"])  # what is left when it is destroyed
        self.scale = None

    @remember_scales
    def set_scale(self, scale):
        if scale == self.scale:
            return
        self.scale = scale
        scale *= SPRITE_SCALE
        self.image = scale_image(self.native_image, scale)
        self.base = scale_image(self.native_base, scale)
        self.anchor = (self.native_anchor[0] * scale, self.native_anchor[1] * scale)
        self.valid_preview = tinted(self.image, VALID_TINT, PLACEMENT_ALPHA)
        self.invalid_preview = tinted(self.image, INVALID_TINT, PLACEMENT_ALPHA)
        self.weapon_frames = [scale_image(frame, scale) for frame in self.native_weapon_frames]
        projectile_scale = scale * self.tower_type["projectile_scale"]
        self.projectile_frames = [scale_image(frame, projectile_scale) for frame in self.native_projectile_frames]
        impact_scale = scale * self.tower_type["impact_scale"]
        self.impact_frames = [scale_image(frame, impact_scale) for frame in self.native_impact_frames]
        self.construction = scale_image(self.native_construction, scale)

    def weapon_position(self, footprint):
        """Map-pixel position of the weapon pivot of a tower standing on `footprint`."""
        return (
            footprint.centerx + (self.native_platform[0] - self.native_anchor[0]) * SPRITE_SCALE,
            footprint.bottom + (self.native_platform[1] - self.native_anchor[1]) * SPRITE_SCALE,
        )

    def topleft(self, view, footprint):
        """Screen position of the image's top-left, with the base's bottom centre on the
        footprint's bottom centre."""
        screen_x, screen_y = view.to_screen(footprint.centerx, footprint.bottom)
        return round(screen_x - self.anchor[0]), round(screen_y - self.anchor[1])

    def draw(self, screen, view, footprint, image=None):
        screen.blit(image or self.image, self.topleft(view, footprint))

    def create(self, footprint):
        return Tower(self, footprint)


def footprint_at(column, row):
    """Map-pixel rect of a tower whose top-left footprint tile is (column, row)."""
    columns, rows = FOOTPRINT_TILES
    return pygame.Rect(column * TILE_SIZE, row * TILE_SIZE, columns * TILE_SIZE, rows * TILE_SIZE)


def footprint_under_mouse(view, mouse_pos):
    """The footprint of the grid cell under the mouse cursor."""
    map_x, map_y = view.to_map(mouse_pos)
    columns, rows = GRID_CELL_TILES
    return footprint_at(
        math.floor(map_x / (TILE_SIZE * columns)) * columns, math.floor(map_y / (TILE_SIZE * rows)) * rows
    )


def grid_cells(map_rect):
    """Footprint rects of every grid cell inside the map."""
    columns, rows = GRID_CELL_TILES
    for row in range(0, map_rect.height // TILE_SIZE - rows + 1, rows):
        for column in range(0, map_rect.width // TILE_SIZE - columns + 1, columns):
            yield footprint_at(column, row)


# The soldier is blocked by the bottom COLLIDER_ROWS rows (sprite pixels) of a tower's or building's
# image, up from its lowest fully opaque row (soft shadows don't block): its base on the ground.
COLLIDER_ROWS = 16
# Beside a tower the soldier's feet are above its bottom edge, so he is drawn behind it: the
# box is widened by this many map pixels on both sides so his body (up to 13.5 map px from his
# feet's centre on his shield side, against the feet box's 7.5) never disappears into its sides.
COLLIDER_SIDE_MARGIN = 6
COLLIDER_FRONT_GAP = 3  # map pixels: the collider reaches down to this far above the cell's bottom edge (half the feet box is 4)
_collider_boxes = {}


def collider_box(image, anchor):
    """The blocking part of an image as (left, top, right, bottom) in sprite pixels relative to
    `anchor` (the image point on the footprint's bottom centre): the bounding box of its opaque
    pixels in the bottom COLLIDER_ROWS rows (a box, so rounded corners and gaps, like between a
    table's legs, block too). Cached per image."""
    key = (id(image), anchor)
    if key not in _collider_boxes:
        width, height = image.get_size()
        opaque = [(x, y) for y in range(height) for x in range(width) if image.get_at((x, y)).a == 255]
        lowest = max(y for _, y in opaque)
        band = [(x, y) for x, y in opaque if y > lowest - COLLIDER_ROWS]
        box = (
            min(x for x, _ in band) - anchor[0], lowest - COLLIDER_ROWS + 1 - anchor[1],
            max(x for x, _ in band) + 1 - anchor[0], lowest + 1 - anchor[1],
        )
        _collider_boxes[key] = (image, box)  # the image is kept so its id stays unique
    return _collider_boxes[key][1]


def buildable_cells(view, towers):
    """Grid cells a tower could be placed in: on grass and clear of decor, ponds and other towers.
    (The player is left out: he moves, and only makes the cell he stands in invalid.)"""
    blockers = view.placement_blockers + [tower.footprint for tower in towers]
    return [cell for cell in grid_cells(view.map_rect) if can_place(cell, view.level_map, blockers, view.map_rect)]


class GridOverlay:
    """Translucent lines around the buildable grid cells, drawn on the ground while placing.
    Only the cells in view are drawn, each frame, onto one screen-sized surface."""

    def __init__(self, cells):
        self.cells = cells
        self.image = None

    def draw(self, screen, view):
        if self.image is None or self.image.get_size() != screen.get_size():
            self.image = pygame.Surface(screen.get_size(), pygame.SRCALPHA)
            self.image.set_alpha(GRID_LINE_ALPHA)
        image = self.image
        image.fill((0, 0, 0, 0))
        line = max(1, round(view.scale / 2))
        for cell in self.cells:
            left, top = view.to_screen(cell.left, cell.top)
            right, bottom = view.to_screen(cell.right, cell.bottom)
            if right < 0 or bottom < 0 or left > image.get_width() or top > image.get_height():
                continue
            # Lines are centred on the cell edges, so an edge shared by two cells is drawn once.
            for x in (left, right):
                pygame.draw.rect(image, GRID_LINE_COLOR, (x - line // 2, top - line // 2, line, bottom - top + line))
            for y in (top, bottom):
                pygame.draw.rect(image, GRID_LINE_COLOR, (left - line // 2, y - line // 2, right - left + line, line))
        screen.blit(image, (0, 0))


def can_place(footprint, level_map, blockers, map_rect):
    """True if the footprint is inside the map, entirely on grass, and clear of every blocker
    (tree trunks, rocks, other towers, the player)."""
    if not map_rect.contains(footprint):
        return False
    for row in range(footprint.top // TILE_SIZE, footprint.bottom // TILE_SIZE):
        for column in range(footprint.left // TILE_SIZE, footprint.right // TILE_SIZE):
            if level_map[row][column] == PATH:
                return False
    return footprint.collidelist(blockers) == -1


class Tower:
    """A placed tower. It blocks movement with its footprint and shoots the nearest enemy
    in range: the weapon turns toward it, plays its firing animation and releases a bolt."""

    def __init__(self, sprite, footprint):
        self.sprite = sprite
        self.tower_type = sprite.tower_type
        self.footprint = footprint
        self.weapon_x, self.weapon_y = sprite.weapon_position(footprint)
        self.angle = 0.0  # weapon rotation; 0 = pointing up
        self.target = None
        self.firing = False
        self.animation_time = 0.0
        self.bolt_released = False
        self.cooldown = 0.0
        self.overlay = None  # colour drawn over the tower in demolish mode
        self.build_time_left = BUILD_TIME  # a construction site until this reaches 0
        self.level = 1
        self.kills = 0  # enemies its projectiles have killed
        self.ready_glow = False  # draw the blinking border (set by Game.draw_level)
        self.health = self.max_health  # bow demons' arrows take it; at 0 it turns to rubble
        self.removed = False  # demolished: arrows still flying at it vanish

    @property
    def shootable(self):
        """True for an attack tower (finished or a construction site) that bow demons can shoot."""
        return self.tower_type in TOWER_TYPES.values() and self.targetable

    # What the bow demons' arrows need from a target: a position, a point to aim at, whether
    # it can still be hit, and take_hit.
    @property
    def x(self):
        return self.footprint.centerx

    @property
    def y(self):
        return self.footprint.bottom

    @property
    def body_y(self):
        return self.footprint.centery

    @property
    def targetable(self):
        return getattr(self, "health", 0) > 0 and not getattr(self, "removed", False)

    def take_hit(self, damage):
        self.health = max(0, self.health - damage)

    def colliders(self):
        """Map rects that block the soldier (one): the bottom of what it shows (see collider_box),
        so he can walk up to its base and behind its upper part instead of stopping at the cell border."""
        if self.building:
            image = self.sprite.native_construction
            anchor = (image.get_width() / 2, image.get_height())
        elif hasattr(self.sprite, "native_base"):  # an attack tower: its base, placed by its anchor
            image, anchor = self.sprite.native_base, self.sprite.native_anchor
        else:  # a building or rubble: bottom centre on the footprint's bottom centre
            image = self.sprite.native_image
            anchor = (image.get_width() / 2, image.get_height())
        left, top, right, bottom = collider_box(image, anchor)
        foot_x, foot_y = self.footprint.centerx, self.footprint.bottom
        x0, y0 = math.floor(foot_x + left * SPRITE_SCALE), math.floor(foot_y + top * SPRITE_SCALE)
        x1 = math.ceil(foot_x + right * SPRITE_SCALE)
        # Down to just above the cell's bottom edge (over any shadow), so feet stopped below it are
        # below the tower's base line too and he is drawn in front of it, never half behind it.
        y1 = max(math.ceil(foot_y + bottom * SPRITE_SCALE), self.footprint.bottom - COLLIDER_FRONT_GAP)
        rect = pygame.Rect(x0, y0, x1 - x0, y1 - y0).clip(self.footprint)
        return [rect.inflate(2 * COLLIDER_SIDE_MARGIN, 0)]

    @property
    def max_health(self):
        return self.tower_type.get("max_health", TOWER_MAX_HEALTH)

    @property
    def damaged(self):
        """True while an attack tower has lost health (its health bar is shown)."""
        return 0 < getattr(self, "health", self.max_health) < self.max_health

    @property
    def building(self):
        return self.build_time_left > 0

    def countdown(self):
        """Seconds shown above the tower (see BuildTimer), or None for no countdown."""
        return self.build_time_left if self.building else None

    @property
    def has_levels(self):
        """Attack towers and the buildings with a `level_every` level up."""
        return self.tower_type in TOWER_TYPES.values() or "level_every" in self.tower_type

    @property
    def level_progress(self):
        """What counts toward the next level: kills, or for a building the items it has made."""
        return self.produced if "level_every" in self.tower_type else self.kills

    def level_requirement(self):
        """The total progress needed for the next level."""
        every = self.tower_type.get("level_every")
        return every * self.level if every else LEVEL_KILLS[self.level - 1]

    @property
    def ready_to_level(self):
        """True once it has made enough progress for its next level."""
        return (
            self.has_levels
            and not self.building
            and self.level < MAX_LEVEL
            and self.level_progress >= self.level_requirement()
        )

    def level_up(self):
        self.level += 1
        if self.tower_type in TOWER_TYPES.values():
            self.health = self.max_health  # levelling up repairs it

    @property
    def damage(self):
        return self.tower_type["damage"] * LEVEL_DAMAGE[self.level - 1]

    @property
    def fire_interval(self):
        return self.tower_type["fire_interval"] * LEVEL_FIRE_INTERVAL[self.level - 1]

    def in_reach(self, feet):
        """True if the player's feet rect is next to the tower."""
        return feet.colliderect(self.footprint.inflate(2 * LEVEL_REACH, 2 * LEVEL_REACH))

    def construction_rect(self, view):
        """Screen rect of the construction site: its bottom centre on the footprint's bottom centre."""
        return self.sprite.construction.get_rect(midbottom=view.to_screen(self.footprint.centerx, self.footprint.bottom))

    @property
    def base_y(self):
        return self.footprint.bottom

    def range_area(self):
        """Map-pixel square the tower shoots into: its cell and `range_cells` cells around it."""
        cells = self.tower_type["range_cells"]
        cell_width, cell_height = GRID_CELL_TILES[0] * TILE_SIZE, GRID_CELL_TILES[1] * TILE_SIZE
        return self.footprint.inflate(2 * cells * cell_width, 2 * cells * cell_height)

    def nearest_target(self, enemies):
        """The nearest targetable enemy whose feet are inside the range area."""
        area = self.range_area()
        best, best_distance = None, math.inf
        for enemy in enemies:
            # Edges count as inside: enemies walk on the line between a lane's two cells, so
            # towers on both sides of the lane reach them.
            inside = area.left <= enemy.x <= area.right and area.top <= enemy.y <= area.bottom
            if not enemy.targetable or not inside:
                continue
            distance = math.hypot(enemy.x - self.weapon_x, enemy.body_y - self.weapon_y)
            if distance < best_distance:
                best, best_distance = enemy, distance
        return best

    def loaded_bolt_position(self):
        """Map-pixel point where the projectile starts (the bolt lying on the crossbow, the
        cannon's muzzle), turned with the weapon."""
        rest_x, rest_y = self.tower_type["projectile_rest"]
        dx, dy = rotate_offset(rest_x * SPRITE_SCALE, rest_y * SPRITE_SCALE, self.angle)
        return self.weapon_x + dx, self.weapon_y + dy

    def loaded(self):
        """True while the bolt lies on the weapon: at rest, or firing before the release frame."""
        return not self.firing or not self.bolt_released

    def aim_at(self, enemy, dt):
        """Turn the weapon toward an enemy: at once, or by at most turn_speed * dt degrees if
        the tower type has a turn_speed. Returns True once it points at the enemy (within
        aim_tolerance)."""
        desired = angle_toward(enemy.x - self.weapon_x, enemy.body_y - self.weapon_y)
        turn_speed = self.tower_type.get("turn_speed")
        if turn_speed is None:
            self.angle = desired
            return True
        difference = (desired - self.angle + 180) % 360 - 180  # shortest way round, -180..180
        step = turn_speed * dt
        if abs(difference) <= step:
            self.angle = desired
        else:
            self.angle = (self.angle + math.copysign(step, difference)) % 360
        return abs((desired - self.angle + 180) % 360 - 180) <= self.tower_type["aim_tolerance"]

    def start_firing(self):
        self.firing = True
        self.animation_time = 0.0
        self.bolt_released = False
        self.cooldown = self.fire_interval

    def weapon_frame(self):
        """Index of the weapon frame shown at the current point of the firing animation,
        or None once the animation is over."""
        elapsed = self.animation_time
        for index, duration in enumerate(self.sprite.weapon_frame_times):
            if elapsed < duration:
                return index
            elapsed -= duration
        return None

    shot_fired = False  # True on the frame a projectile leaves (buildings and rubble never shoot)

    def update(self, dt, enemies, projectiles):
        self.shot_fired = False
        if self.building:
            self.build_time_left = max(0.0, self.build_time_left - dt)
            return  # a construction site doesn't shoot
        self.cooldown = max(0.0, self.cooldown - dt)
        if not self.firing:
            if self.tower_type.get("turn_speed") is None:
                # Snaps to its target when it is ready to fire.
                if self.cooldown == 0:
                    self.target = self.nearest_target(enemies)
                    if self.target:
                        self.start_firing()
            else:
                # Keeps turning toward the nearest enemy and fires once it points at it.
                self.target = self.nearest_target(enemies)
                if self.target and self.aim_at(self.target, dt) and self.cooldown == 0:
                    self.start_firing()

        if not self.firing:
            return
        self.animation_time += dt
        if self.target.targetable:
            self.aim_at(self.target, dt)
        frame = self.weapon_frame()
        if not self.bolt_released and (frame is None or frame >= self.tower_type["weapon_release_frame"]):
            self.bolt_released = True
            if self.target.targetable:
                # The bolt that lay on the crossbow flies off from the same spot and angle.
                projectiles.append(Bolt(self.sprite, self.loaded_bolt_position(), self.target, self.angle, self))
                self.shot_fired = True  # Game.update_level plays its shot sound
        if frame is None:
            self.firing = False

    def images(self, view):
        """The base, the weapon and (while loaded) the bolt, as (surface, screen top-left) pairs;
        while building, only the construction site."""
        if self.building:
            return [(self.sprite.construction, self.construction_rect(view).topleft)]
        images = [(self.sprite.base, self.sprite.topleft(view, self.footprint))]
        if not self.sprite.weapon_frames:
            return images  # the wizard tower: no weapon
        frame = (self.weapon_frame() or 0) if self.firing else 0
        weapon = rotated(self.sprite.weapon_frames[frame], self.angle)
        images.append((weapon, weapon.get_rect(center=view.to_screen(self.weapon_x, self.weapon_y)).topleft))
        if self.loaded() and self.tower_type["projectile_shown_loaded"]:
            bolt = rotated(self.sprite.projectile_frames[0], self.angle)
            images.append((bolt, bolt.get_rect(center=view.to_screen(*self.loaded_bolt_position())).topleft))
        return images

    def draw(self, screen, view):
        images = self.images(view)
        if getattr(self, "ready_glow", False):  # buildings have no levels
            # Ready to level up: a white border, blinking gently, behind the tower.
            border, topleft = ready_outline(images, max(1, round(view.scale * SPRITE_SCALE)))
            border.set_alpha(ready_outline_alpha())
            screen.blit(border, topleft)
        for image, topleft in images:
            screen.blit(image, topleft)
            if self.overlay:
                screen.blit(silhouette(image, self.overlay), topleft)

    def is_under(self, view, screen_pos):
        """True if `screen_pos` is on one of the tower's opaque pixels or inside its footprint."""
        if self.footprint.collidepoint(view.to_map(screen_pos)):
            return True
        for image, (left, top) in self.images(view):
            x, y = screen_pos[0] - left, screen_pos[1] - top
            if 0 <= x < image.get_width() and 0 <= y < image.get_height() and image.get_at((x, y)).a:
                return True
        return False


class BuildTimer:
    """A tower's countdown (`Tower.countdown()`, rounded up) above it, drawn as an overlay:
    the build time of a construction site, or a food table's time to its next food."""

    def __init__(self, tower, font):
        self.tower = tower
        self.font = font  # sized for the current view (see Game.build_current_level)

    def draw(self, screen, view):
        outline = max(1, round(BUILD_TIMER_OUTLINE * view.scale))
        text = render_outlined_text(self.font, str(math.ceil(self.tower.countdown())), BUILD_TIMER_COLOR, width=outline)
        bottom = countdown_bottom(self.tower, view)
        screen.blit(text, text.get_rect(midbottom=(view.to_screen(self.tower.footprint.centerx, 0)[0], bottom)))


def countdown_bottom(tower, view):
    """Screen y of the bottom of a tower's countdown: above the construction site, or above a finished
    building that is taller (a windmill), and above a damaged tower's health bar."""
    tops = [topleft[1] for _, topleft in tower.images(view)]
    top = min([tower.construction_rect(view).top, *tops]) - round(view.scale)
    if tower.damaged:
        top -= health_bar_space(view)
    return top


class Bolt:
    """A tower's bolt: animated, homes on its target like the soldier's arrows, deals the
    tower's damage on arrival and then plays the impact animation where it hit.
    It disappears if the target dies before it arrives."""

    def __init__(self, sprite, position, target, angle, tower):
        self.sprite = sprite
        self.tower_type = sprite.tower_type
        self.tower = tower  # credited with the kill
        self.damage = tower.damage  # for the tower's level when it fired
        self.x, self.y = position
        self.target = target
        self.angle = angle  # starts as the weapon's angle, then turns toward the target
        self.time = 0.0
        self.impact = False  # True once it has hit and is playing the impact animation
        self.removed = False

    def update(self, dt):
        self.time += dt
        if self.impact:
            if self.time >= len(self.sprite.impact_frames) / self.tower_type["impact_fps"]:
                self.removed = True
            return
        if not self.target.targetable:
            self.removed = True
            return
        dx, dy = self.target.x - self.x, self.target.body_y - self.y
        distance = math.hypot(dx, dy)
        step = self.tower_type["projectile_speed"] * dt
        if distance <= step:
            self.x, self.y = self.target.x, self.target.body_y
            was_alive = self.target.targetable
            self.target.take_hit(self.damage)
            if was_alive and self.target.health <= 0:
                self.tower.kills += 1
            self.impact = True
            self.time = 0.0
            return
        self.angle = angle_toward(dx, dy)
        self.x += dx / distance * step
        self.y += dy / distance * step

    def draw(self, screen, view):
        position = view.to_screen(self.x, self.y)
        if self.impact:
            frames = self.sprite.impact_frames
            image = frames[min(int(self.time * self.tower_type["impact_fps"]), len(frames) - 1)]
        else:
            frames = self.sprite.projectile_frames
            image = rotated(frames[int(self.time * self.tower_type["projectile_fps"]) % len(frames)], self.angle)
        screen.blit(image, image.get_rect(center=position))


class PlacementPreview:
    """The transparent tower following the mouse while the player picks a spot."""

    def __init__(self, sprite, footprint, valid):
        self.sprite = sprite
        self.footprint = footprint
        self.valid = valid

    @property
    def base_y(self):
        return self.footprint.bottom

    def draw(self, screen, view):
        image = self.sprite.valid_preview if self.valid else self.sprite.invalid_preview
        self.sprite.draw(screen, view, self.footprint, image)


def health_bar_space(view):
    """Screen pixels a damaged tower's health bar takes up above it (with its gap)."""
    return round((TOWER_HEALTH_BAR_SIZE[1] * SPRITE_SCALE + TOWER_HEALTH_BAR_GAP) * view.scale)


@functools.lru_cache(maxsize=None)
def tower_health_bar_image(fraction_pixels, scale):
    """The small health bar with `fraction_pixels` of its inner width filled, at a view scale."""
    width, height = TOWER_HEALTH_BAR_SIZE
    colors = TOWER_HEALTH_COLORS
    image = pygame.Surface((width, height), pygame.SRCALPHA)
    image.fill(colors["outline"], (1, 0, width - 2, height))
    image.fill(colors["outline"], (0, 1, width, height - 2))
    image.fill(colors["empty"], (1, 1, width - 2, height - 2))
    if fraction_pixels:
        image.fill(colors["fill"], (1, 1, fraction_pixels, height - 2))
        image.fill(colors["shine"], (1, 1, fraction_pixels, 1))
    return scale_image(image, scale * SPRITE_SCALE)


class TowerHealthBar:
    """A damaged attack tower's health above it, drawn as an overlay (so nothing covers it)."""

    def __init__(self, tower):
        self.tower = tower

    def draw(self, screen, view):
        inner = TOWER_HEALTH_BAR_SIZE[0] - 2
        filled = max(1, round(inner * self.tower.health / self.tower.max_health))
        image = tower_health_bar_image(filled, view.scale)
        top = min(topleft[1] for _, topleft in self.tower.images(view))
        bottom = top - round(TOWER_HEALTH_BAR_GAP * view.scale)
        screen.blit(image, image.get_rect(midbottom=(view.to_screen(self.tower.footprint.centerx, 0)[0], bottom)))


RUBBLE_TYPE = {"name": "rubble", "cost": 0}  # demolishing rubble refunds nothing


class RubbleSprite:
    """The rubble image, scaled like a tower's base (bottom centre on the footprint's bottom centre)."""

    def __init__(self, file):
        self.tower_type = RUBBLE_TYPE
        self.native_image = pygame.image.load(file).convert_alpha()
        self.scale = None

    @remember_scales
    def set_scale(self, scale):
        if scale == self.scale:
            return
        self.scale = scale
        self.image = scale_image(self.native_image, scale * SPRITE_SCALE)

    def topleft(self, view, footprint):
        screen_x, screen_y = view.to_screen(footprint.centerx, footprint.bottom)
        return round(screen_x - self.image.get_width() / 2), round(screen_y - self.image.get_height())


class Rubble(Tower):
    """What is left of a destroyed tower: it blocks its grid cell (and walking) until the player
    demolishes it, for free. It doesn't shoot, level up or get shot."""

    def __init__(self, sprite, footprint):
        self.sprite = sprite
        self.tower_type = sprite.tower_type
        self.footprint = footprint
        self.overlay = None
        self.build_time_left = 0
        self.level = 1
        self.kills = 0
        self.ready_glow = False
        self.health = 0  # not targetable
        self.removed = False

    def update(self, dt, enemies, projectiles):
        pass

    def images(self, view):
        return [(self.sprite.image, self.sprite.topleft(view, self.footprint))]
