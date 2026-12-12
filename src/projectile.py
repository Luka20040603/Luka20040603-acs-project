"""Projectiles: the soldier's arrows, a small pixel-art arrow (brown shaft, steel tip)
that plays the tower pack's impact smoke when it hits."""

import functools
import math
import os

import pygame

from animation import angle_toward, rotated

ARROW_SPEED = 160  # map pixels per second (10 tiles per second)
ARROW_DAMAGE = 3  # 5 arrows kill an enemy with 15 health

# The arrow, pointing up, one character per map pixel (" " = transparent).
ARROW_PIXELS = (
    " T ",
    "TtT",
    " t ",
    " B ",
    " B ",
    " B ",
    " B ",
    " B ",
    "FBF",
    "F F",
)
ARROW_COLORS = {
    "T": (205, 215, 225),  # steel tip
    "t": (120, 130, 145),  # steel, shaded
    "B": (125, 80, 45),  # wooden shaft
    "F": (225, 220, 205),  # fletching
}

# Impact smoke shared with the crossbow tower's bolts (64 x 64 frames, drawn at half size
# like the rest of the tower pack).
IMPACT_FILE = os.path.join(
    os.path.dirname(os.path.abspath(__file__)), "..", "assets", "Towers", "Foozle_2DS0017_Spire_TowerPack_1",
    "Towers Weapons", "Tower 01", "Spritesheets", "Tower 01 - Weapon - Impact.png",
)
IMPACT_FRAME_SIZE = 64
IMPACT_FRAMES = 5  # the sheet's 6th frame is empty
IMPACT_FPS = 12
IMPACT_SCALE = 0.5


def build_arrow_image():
    width, height = len(ARROW_PIXELS[0]), len(ARROW_PIXELS)
    image = pygame.Surface((width, height), pygame.SRCALPHA)
    for y, row in enumerate(ARROW_PIXELS):
        for x, char in enumerate(row):
            if char != " ":
                image.set_at((x, y), ARROW_COLORS[char])
    return image


@functools.lru_cache(maxsize=4)
def arrow_images(view_scale):
    """The arrow and the impact frames, scaled for a level view scale (cached)."""
    arrow = build_arrow_image()
    arrow = pygame.transform.scale(arrow, (round(arrow.get_width() * view_scale), round(arrow.get_height() * view_scale)))
    sheet = pygame.image.load(IMPACT_FILE).convert_alpha()
    size = round(IMPACT_FRAME_SIZE * view_scale * IMPACT_SCALE)
    impact = [
        pygame.transform.scale(sheet.subsurface((i * IMPACT_FRAME_SIZE, 0, IMPACT_FRAME_SIZE, IMPACT_FRAME_SIZE)), (size, size))
        for i in range(IMPACT_FRAMES)
    ]
    return arrow, impact


class Arrow:
    """Flies straight at its target, following it if it moves, and hits on arrival, then
    plays the impact smoke there. The arrow disappears if the target dies before it arrives."""

    def __init__(self, position, target):
        self.x, self.y = position
        self.target = target
        self.angle = angle_toward(target.x - self.x, target.body_y - self.y)
        self.impact_time = None  # seconds since the hit, while the smoke plays
        self.removed = False

    def update(self, dt):
        if self.impact_time is not None:
            self.impact_time += dt
            if self.impact_time >= IMPACT_FRAMES / IMPACT_FPS:
                self.removed = True
            return
        if not self.target.targetable:
            self.removed = True
            return
        dx, dy = self.target.x - self.x, self.target.body_y - self.y
        distance = math.hypot(dx, dy)
        step = ARROW_SPEED * dt
        if distance <= step:
            self.x, self.y = self.target.x, self.target.body_y
            self.target.take_hit(ARROW_DAMAGE)
            self.impact_time = 0.0
            return
        self.angle = angle_toward(dx, dy)
        self.x += dx / distance * step
        self.y += dy / distance * step

    def draw(self, screen, view):
        arrow, impact = arrow_images(view.scale)
        if self.impact_time is None:
            image = rotated(arrow, self.angle)
        else:
            image = impact[min(int(self.impact_time * IMPACT_FPS), IMPACT_FRAMES - 1)]
        screen.blit(image, image.get_rect(center=view.to_screen(self.x, self.y)))
