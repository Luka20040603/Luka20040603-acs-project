"""Food items (made by food tables, see building.py): eating one heals the player."""

import os
import random

import pygame

from animation import SPRITE_SCALE, remember_scales

FOOD_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "assets", "Food", "1x upscale")
FOOD_FILES = ("26. Cooked beef.png", "11. A slice of cheese.png", "27. Cooked beef.png", "17. Bread.png")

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
        scale *= SPRITE_SCALE
        self.images = []
        self.white_images = []
        for image in self.native:
            width, height = image.get_size()
            scaled = pygame.transform.scale(image, (round(width * scale), round(height * scale)))
            self.images.append(scaled)
            self.white_images.append(white_silhouette(scaled))


class Food:
    """A food item at a map position (the midbottom of its rect, in map pixels). It lasts
    FOOD_LIFETIME seconds, then blinks white for FOOD_BLINK_TIME seconds and is `removed`."""

    def __init__(self, sprites, position, rng=random):
        self.sprites = sprites
        self.kind = rng.randrange(len(FOOD_FILES))
        width, height = (round(size * SPRITE_SCALE) for size in sprites.native[self.kind].get_size())
        self.rect = pygame.Rect(0, 0, width, height)
        self.rect.midbottom = (round(position[0]), round(position[1]))
        self.age = 0.0
        self.removed = False

    def update(self, dt):
        self.age += dt
        if self.age >= FOOD_LIFETIME + FOOD_BLINK_TIME:
            self.removed = True

    def image(self):
        """The current image: white during the blink phases at the end of its life."""
        if self.age >= FOOD_LIFETIME:
            blink_phase = int((self.age - FOOD_LIFETIME) / FOOD_BLINK_INTERVAL)
            if blink_phase % 2 == 0:
                return self.sprites.white_images[self.kind]
        return self.sprites.images[self.kind]
