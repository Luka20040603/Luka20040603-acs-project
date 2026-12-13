"""Towers: the sprites of a tower type, placed towers that shoot, their bolts, and placement checks."""

import math
import os

import pygame

from animation import angle_toward, rotate_offset, rotated
from level import PATH, TILE_SIZE
from projectile import ARROW_DAMAGE

TOWER_PACK_DIR = os.path.join(
    os.path.dirname(os.path.abspath(__file__)), "..", "assets", "Towers", "Foozle_2DS0017_Spire_TowerPack_1"
)
_WEAPONS_DIR = os.path.join("Towers Weapons", "Tower 01", "Spritesheets")
CUSTOM_TOWERS_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "assets", "Towers", "Custom")

# Tower types. Sheets are horizontal strips of equal frames; sprites point up.
# The base (generated with PixelLab), weapon and projectile (drawn pixel by pixel) are at map
# pixel size (1 image pixel = 1 map pixel); the impact is the tower pack's, drawn at impact_scale.
TOWER_TYPES = {
    "ballista": {
        "base_file": os.path.join(CUSTOM_TOWERS_DIR, "Tower_01_Base.png"),
        # Frame 0 is the loaded crossbow at rest, then (like the pack's crossbow) the shot,
        # the arms settling and the string being pulled back. The frames have no bolt: the
        # projectile sprite is drawn on the crossbow while it is loaded and flies from there.
        "weapon_file": os.path.join(CUSTOM_TOWERS_DIR, "Tower_01_Weapon.png"),
        "weapon_frame": (32, 32),
        "weapon_fps": 12,
        "weapon_release_frame": 1,  # the frame where the bolt leaves the crossbow
        "projectile_file": os.path.join(CUSTOM_TOWERS_DIR, "Tower_01_Bolt.png"),
        "projectile_frame": (6, 20),
        "projectile_rest": (0, -4),  # bolt centre on the loaded weapon, from the pivot (weapon pixels, pointing up)
        "projectile_fps": 12,
        "impact_file": os.path.join(_WEAPONS_DIR, "Tower 01 - Weapon - Impact.png"),
        "impact_frame": (64, 64),
        "impact_frames": 5,  # the sheet's 6th frame is empty
        "impact_fps": 12,
        "impact_scale": 0.5,  # the pack is drawn at half size to fit the 16 px tile grid
        "platform": (16, 12),  # centre of the round platform on top of the base (base pixels)
        "weapon_pivot": (16, 16),  # point of the weapon placed on the platform (weapon pixels)
        "cost": 5,
        "range": 64,  # map pixels from the weapon to the enemy (4 tiles)
        "fire_interval": 1.0,  # seconds between shots
        "damage": ARROW_DAMAGE,  # same as the soldier's bow
        "projectile_speed": 160,  # map pixels per second, same as the soldier's arrows
    },
}

FOOTPRINT_TILES = (2, 2)  # tiles a tower occupies (columns, rows)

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
        weapon_frames = split_strip(load_image(tower_type["weapon_file"]), tower_type["weapon_frame"])
        platform_x, platform_y = tower_type["platform"]
        pivot_x, pivot_y = tower_type["weapon_pivot"]

        # Base and resting weapon together, on a canvas big enough for both (the weapon may
        # reach above the base), then cropped. Everything is in map pixels.
        base_rect = base.get_rect()
        weapon_rect = weapon_frames[0].get_rect(topleft=(platform_x - pivot_x, platform_y - pivot_y))
        canvas = base_rect.union(weapon_rect)  # the bolt lies inside the weapon frame
        combined = pygame.Surface(canvas.size, pygame.SRCALPHA)
        combined.blit(base, (-canvas.x, -canvas.y))
        combined.blit(weapon_frames[0], (weapon_rect.x - canvas.x, weapon_rect.y - canvas.y))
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
        self.native_projectile_frames = split_strip(
            load_image(tower_type["projectile_file"]), tower_type["projectile_frame"]
        )
        self.native_impact_frames = split_strip(
            load_image(tower_type["impact_file"]), tower_type["impact_frame"], tower_type["impact_frames"]
        )
        self.scale = None

    def set_scale(self, scale):
        if scale == self.scale:
            return
        self.scale = scale
        self.image = scale_image(self.native_image, scale)
        self.base = scale_image(self.native_base, scale)
        self.anchor = (self.native_anchor[0] * scale, self.native_anchor[1] * scale)
        self.valid_preview = tinted(self.image, VALID_TINT, PLACEMENT_ALPHA)
        self.invalid_preview = tinted(self.image, INVALID_TINT, PLACEMENT_ALPHA)
        self.weapon_frames = [scale_image(frame, scale) for frame in self.native_weapon_frames]
        self.projectile_frames = [scale_image(frame, scale) for frame in self.native_projectile_frames]
        impact_scale = scale * self.tower_type["impact_scale"]
        self.impact_frames = [scale_image(frame, impact_scale) for frame in self.native_impact_frames]

    def weapon_position(self, footprint):
        """Map-pixel position of the weapon pivot of a tower standing on `footprint`."""
        return (
            footprint.centerx + self.native_platform[0] - self.native_anchor[0],
            footprint.bottom + self.native_platform[1] - self.native_anchor[1],
        )

    def draw(self, screen, view, footprint, image=None):
        """Draw with the base's bottom centre on the footprint's bottom centre."""
        screen_x, screen_y = view.to_screen(footprint.centerx, footprint.bottom)
        screen.blit(image or self.image, (round(screen_x - self.anchor[0]), round(screen_y - self.anchor[1])))


def footprint_at(column, row):
    """Map-pixel rect of a tower whose top-left footprint tile is (column, row)."""
    columns, rows = FOOTPRINT_TILES
    return pygame.Rect(column * TILE_SIZE, row * TILE_SIZE, columns * TILE_SIZE, rows * TILE_SIZE)


def footprint_under_mouse(view, mouse_pos):
    """The footprint centred (snapped to tiles) under the mouse cursor."""
    map_x = (mouse_pos[0] - view.topleft[0]) / view.scale
    map_y = (mouse_pos[1] - view.topleft[1]) / view.scale
    columns, rows = FOOTPRINT_TILES
    return footprint_at(round(map_x / TILE_SIZE - columns / 2), round(map_y / TILE_SIZE - rows / 2))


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

    @property
    def base_y(self):
        return self.footprint.bottom

    def nearest_target(self, enemies):
        best, best_distance = None, self.tower_type["range"]
        for enemy in enemies:
            if not enemy.targetable:
                continue
            distance = math.hypot(enemy.x - self.weapon_x, enemy.body_y - self.weapon_y)
            if distance <= best_distance:
                best, best_distance = enemy, distance
        return best

    def loaded_bolt_position(self):
        """Map-pixel centre of the bolt lying on the weapon, turned with the weapon."""
        dx, dy = rotate_offset(*self.tower_type["projectile_rest"], self.angle)
        return self.weapon_x + dx, self.weapon_y + dy

    def loaded(self):
        """True while the bolt lies on the weapon: at rest, or firing before the release frame."""
        return not self.firing or not self.bolt_released

    def aim_at(self, enemy):
        self.angle = angle_toward(enemy.x - self.weapon_x, enemy.body_y - self.weapon_y)

    def update(self, dt, enemies, projectiles):
        self.cooldown = max(0.0, self.cooldown - dt)
        if not self.firing and self.cooldown == 0:
            self.target = self.nearest_target(enemies)
            if self.target:
                self.firing = True
                self.animation_time = 0.0
                self.bolt_released = False
                self.cooldown = self.tower_type["fire_interval"]

        if not self.firing:
            return
        self.animation_time += dt
        if self.target.targetable:
            self.aim_at(self.target)
        frame = int(self.animation_time * self.tower_type["weapon_fps"])
        if not self.bolt_released and frame >= self.tower_type["weapon_release_frame"]:
            self.bolt_released = True
            if self.target.targetable:
                # The bolt that lay on the crossbow flies off from the same spot and angle.
                projectiles.append(Bolt(self.sprite, self.loaded_bolt_position(), self.target, self.angle))
        if frame >= len(self.sprite.weapon_frames):
            self.firing = False

    def draw(self, screen, view):
        self.sprite.draw(screen, view, self.footprint, self.sprite.base)
        frame = 0
        if self.firing:
            frame = min(int(self.animation_time * self.tower_type["weapon_fps"]), len(self.sprite.weapon_frames) - 1)
        weapon = rotated(self.sprite.weapon_frames[frame], self.angle)
        screen.blit(weapon, weapon.get_rect(center=view.to_screen(self.weapon_x, self.weapon_y)))
        if self.loaded():
            bolt = rotated(self.sprite.projectile_frames[0], self.angle)
            screen.blit(bolt, bolt.get_rect(center=view.to_screen(*self.loaded_bolt_position())))


class Bolt:
    """A tower's bolt: animated, homes on its target like the soldier's arrows, deals the
    tower's damage on arrival and then plays the impact animation where it hit.
    It disappears if the target dies before it arrives."""

    def __init__(self, sprite, position, target, angle):
        self.sprite = sprite
        self.tower_type = sprite.tower_type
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
            self.target.take_hit(self.tower_type["damage"])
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
