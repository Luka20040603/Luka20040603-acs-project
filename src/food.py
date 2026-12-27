"""Food dropped by dead enemies: picking it up heals the player."""

import os
import random

import pygame

from animation import remember_scales

FOOD_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "assets", "Food", "1x upscale")
FOOD_FILES = ("26. Cooked beef.png", "11. A slice of cheese.png", "27. Cooked beef.png", "17. Bread.png")

FOOD_DROP_CHANCE = 0.10  # chance that a killed enemy drops food
FOOD_HEAL = 50  # health points restored (up to the player's maximum)
FOOD_LIFETIME = 10.0  # seconds before it starts blinking
FOOD_BLINK_TIME = 3.0  # seconds of blinking before it disappears
FOOD_BLINK_INTERVAL = 0.125  # seconds per blink phase (normal / white)


def white_silhouette(image):
    """The image's shape filled with white (keeping its transparency)."""
    white = image.copy()
    white.fill((255, 255, 255, 0), special_flags=pygame.BLEND_RGBA_MAX)
    return white


class FoodSprites:
    """The food images (1 image pixel = 1 map pixel), scaled to the level, with white copies for blinking."""

    def __init__(self):
        self.native = []
        for name in FOOD_FILES:
            image = pygame.image.load(os.path.join(FOOD_DIR, name)).convert_alpha()
            self.native.append(image.subsurface(image.get_bounding_rect()).copy())
        self.scale = None

    @remember_scales
    def set_scale(self, scale):
        if scale == self.scale:
            return
        self.scale = scale
        self.images = []
        self.white_images = []
        for image in self.native:
            width, height = image.get_size()
            scaled = pygame.transform.scale(image, (round(width * scale), round(height * scale)))
            self.images.append(scaled)
            self.white_images.append(white_silhouette(scaled))


class Food:
    """A food item lying on the map, centred on where the enemy died (map pixels)."""

    def __init__(self, sprites, position, rng=random):
        self.sprites = sprites
        self.kind = rng.randrange(len(FOOD_FILES))
        width, height = sprites.native[self.kind].get_size()
        self.rect = pygame.Rect(0, 0, width, height)
        self.rect.midbottom = (round(position[0]), round(position[1]))
        self.age = 0.0
        self.removed = False

    @property
    def base_y(self):
        return self.rect.bottom

    def update(self, dt):
        self.age += dt
        if self.age >= FOOD_LIFETIME + FOOD_BLINK_TIME:
            self.removed = True

    def draw(self, screen, view):
        image = self.sprites.images[self.kind]
        if self.age >= FOOD_LIFETIME:
            blink_phase = int((self.age - FOOD_LIFETIME) / FOOD_BLINK_INTERVAL)
            if blink_phase % 2 == 0:
                image = self.sprites.white_images[self.kind]
        screen.blit(image, view.to_screen(self.rect.x, self.rect.y))


FOOD_SPREAD_STEP = 2  # map pixels between the spots tried when moving food off other food
FOOD_SPREAD_MAX = 48  # farthest (map pixels) food is moved to find a free spot


def free_spot(rect, others, allowed):
    """The rect itself if it overlaps none of `others`, else the nearest shifted copy that
    doesn't and for which `allowed(rect)` is true. If there is no such spot nearby, the rect
    is left where it is."""
    if rect.collidelist(others) == -1:
        return rect
    candidates = []
    for dx in range(-FOOD_SPREAD_MAX, FOOD_SPREAD_MAX + 1, FOOD_SPREAD_STEP):
        for dy in range(-FOOD_SPREAD_MAX, FOOD_SPREAD_MAX + 1, FOOD_SPREAD_STEP):
            if dx * dx + dy * dy <= FOOD_SPREAD_MAX * FOOD_SPREAD_MAX:
                candidates.append((dx * dx + dy * dy, dx, dy))
    for _, dx, dy in sorted(candidates):
        moved = rect.move(dx, dy)
        if allowed(moved) and moved.collidelist(others) == -1:
            return moved
    return rect


def maybe_drop_food(sprites, position, view, existing=(), rng=random):
    """A new Food at position with FOOD_DROP_CHANCE, else None. If it would cover an
    `existing` food item, it is shifted to the nearest spot that is entirely on path tiles,
    clear of decor and not covering other food."""
    if rng.random() >= FOOD_DROP_CHANCE:
        return None
    food = Food(sprites, position, rng)
    food.rect = free_spot(food.rect, [other.rect for other in existing], view.is_clear_path)
    return food
