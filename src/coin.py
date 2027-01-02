"""Coins dropped by dead enemies: one hops out of the body and spins on the ground until picked up."""

import math
import os
import random

import pygame

from animation import remember_scales
from food import FOOD_BLINK_INTERVAL, FOOD_BLINK_TIME, FOOD_LIFETIME, white_silhouette

COIN_FILE = os.path.join(
    os.path.dirname(os.path.abspath(__file__)), "..", "assets", "Coin and drops", "SpinningCoin", "Spinning Coin.png"
)
COIN_FRAME = 16  # the strip is 8 frames of 16 x 16
COIN_FPS = 10  # one spin takes 0.8 s
COIN_SCALE = 0.75  # half the sprite scale (1.5): 12 x 12 map pixels, 15 x 15 with the outline
# Dark outline like the other sprites: 2 image pixels wide, which is 1 map pixel at COIN_SCALE.
COIN_OUTLINE_COLOR = (20, 16, 18)  # the crossbow's outline colour
COIN_OUTLINE_WIDTH = 2

COIN_DROP_CHANCE = 0.5  # chance that a killed enemy drops a coin before enrage...
ENRAGE_COIN_DROP = 0.025  # ...falling by this per enrage level (25% at level 10)


def coin_drop_chance(enrage):
    return COIN_DROP_CHANCE - ENRAGE_COIN_DROP * enrage
COIN_FLY_TIME = 0.4  # seconds from the body to the ground
COIN_FLY_HEIGHT = 10  # map pixels at the top of the hop
COIN_FLY_DISTANCE = (10, 18)  # map pixels between the body and where the coin lands
# A longer hop (a windmill's coin) is the same hop scaled up, like a throw under the same
# gravity: its height grows with the distance and its time with the square root of the height.
COIN_FLY_REFERENCE = sum(COIN_FLY_DISTANCE) / 2  # the distance COIN_FLY_TIME and COIN_FLY_HEIGHT are for
COIN_FLY_TRIES = 12  # random landing spots tried before it lands on the body's spot
# Seconds a landed coin lies on the ground before it can be picked up, so it is seen resting
# there even when the soldier stands where it lands.
COIN_PICKUP_DELAY = 0.2


def outlined(image):
    """A copy of the image with a COIN_OUTLINE_COLOR outline COIN_OUTLINE_WIDTH pixels wide around it."""
    width = COIN_OUTLINE_WIDTH
    result = pygame.Surface((image.get_width() + 2 * width, image.get_height() + 2 * width), pygame.SRCALPHA)
    outline = pygame.mask.from_surface(image).to_surface(setcolor=(*COIN_OUTLINE_COLOR, 255), unsetcolor=(0, 0, 0, 0))
    for dx in range(-width, width + 1):
        for dy in range(-width, width + 1):
            if abs(dx) + abs(dy) <= width:
                result.blit(outline, (width + dx, width + dy))
    result.blit(image, (width, width))
    return result


class CoinSprites:
    """The spinning coin frames scaled to the level (with white copies for blinking)."""

    def __init__(self):
        strip = pygame.image.load(COIN_FILE).convert_alpha()
        frames = [strip.subsurface((i * COIN_FRAME, 0, COIN_FRAME, COIN_FRAME)) for i in range(strip.get_width() // COIN_FRAME)]
        # One shared box for every frame, so the coin spins in place.
        crop = frames[0].get_bounding_rect()
        for frame in frames[1:]:
            crop = crop.union(frame.get_bounding_rect())
        self.native = [outlined(frame.subsurface(crop)) for frame in frames]
        # Size on the map, in map pixels.
        width, height = self.native[0].get_size()
        self.size = (round(width * COIN_SCALE), round(height * COIN_SCALE))
        self.scale = None

    @remember_scales
    def set_scale(self, scale):
        if scale == self.scale:
            return
        self.scale = scale
        size = (round(self.size[0] * scale), round(self.size[1] * scale))
        self.images = [pygame.transform.scale(frame, size) for frame in self.native]
        self.white_images = [white_silhouette(image) for image in self.images]


class Coin:
    """A coin that hops from `position` (a dead enemy's feet, map pixels) to a nearby clear spot
    on the path, then spins there until it is picked up or its time runs out."""

    def __init__(self, sprites, position, view, rng=random, landing=None):
        """`landing`: where it lands (bottom centre, map pixels); by default a clear spot on
        the path near `position` (see choose_landing)."""
        self.sprites = sprites
        self.start = position
        self.landing = landing if landing is not None else self.choose_landing(position, view, rng)
        self.x, self.y = position  # ground position (bottom centre), map pixels
        stretch = max(1.0, math.dist(position, self.landing) / COIN_FLY_REFERENCE)
        self.fly_time = COIN_FLY_TIME * math.sqrt(stretch)
        self.fly_height = COIN_FLY_HEIGHT * stretch
        self.height = 0.0  # map pixels above the ground while flying
        self.time = 0.0  # seconds since it was dropped
        self.removed = False

    def rect_at(self, x, y):
        width, height = self.sprites.size
        return pygame.Rect(round(x - width / 2), round(y - height), width, height)

    def choose_landing(self, position, view, rng):
        """A random spot COIN_FLY_DISTANCE away that is clear path, else the body's own spot."""
        for _ in range(COIN_FLY_TRIES):
            angle = rng.uniform(0, 2 * math.pi)
            distance = rng.uniform(*COIN_FLY_DISTANCE)
            x = position[0] + math.cos(angle) * distance
            y = position[1] + math.sin(angle) * distance
            if view.is_clear_path(self.rect_at(x, y)):
                return (x, y)
        return position

    @property
    def landed(self):
        return self.time >= self.fly_time

    @property
    def can_be_picked_up(self):
        return self.time >= self.fly_time + COIN_PICKUP_DELAY

    @property
    def rect(self):
        return self.rect_at(self.x, self.y)

    @property
    def base_y(self):
        # In the air it stays just in front of what it hopped out of (a windmill's coin flies
        # over the windmill, whose base is the coin's start).
        return self.y if self.landed else max(self.y, self.start[1] + 0.5)

    def update(self, dt):
        self.time += dt
        if self.landed:
            self.x, self.y = self.landing
            self.height = 0.0
            if self.time >= self.fly_time + FOOD_LIFETIME + FOOD_BLINK_TIME:
                self.removed = True
            return
        t = self.time / self.fly_time
        self.x = self.start[0] + (self.landing[0] - self.start[0]) * t
        self.y = self.start[1] + (self.landing[1] - self.start[1]) * t
        self.height = 4 * self.fly_height * t * (1 - t)

    def draw(self, screen, view):
        index = int(self.time * COIN_FPS) % len(self.sprites.images)
        image = self.sprites.images[index]
        age = self.time - self.fly_time
        if age >= FOOD_LIFETIME and int((age - FOOD_LIFETIME) / FOOD_BLINK_INTERVAL) % 2 == 0:
            image = self.sprites.white_images[index]
        rect = self.rect
        screen.blit(image, view.to_screen(rect.x, rect.y - self.height))
