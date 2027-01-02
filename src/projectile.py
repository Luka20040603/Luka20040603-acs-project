"""Projectiles: the soldier's arrows and the bow demons' arrows, which play the tower pack's impact
smoke when they hit."""

import functools
import math
import os

import pygame

from animation import angle_toward, rotated
import sound

ARROW_SPEED = 160  # map pixels per second (10 tiles per second)
ARROW_DAMAGE = 25  # the soldier's arrows: 2 kill a new enemy (50 health)

ARROW_FILE = os.path.join(
    os.path.dirname(os.path.abspath(__file__)), "..", "assets", "Player", "Soldier", "Arrow(projectile)",
    "Arrow01(32x32).png",
)  # points right
ARROW_SCALE = 0.9  # 0.6 of the soldier's pixel scale, which is 1.5 (19 x 7 image -> about 17 x 6 map pixels)

# Impact smoke shared with the crossbow tower's bolts (64 x 64 frames, drawn at half size
# like the rest of the tower pack).
IMPACT_FILE = os.path.join(
    os.path.dirname(os.path.abspath(__file__)), "..", "assets", "Towers", "Foozle_2DS0017_Spire_TowerPack_1",
    "Towers Weapons", "Tower 01", "Spritesheets", "Tower 01 - Weapon - Impact.png",
)
IMPACT_FRAME_SIZE = 64
IMPACT_FRAMES = 5  # the sheet's 6th frame is empty
IMPACT_FPS = 12
IMPACT_SCALE = 0.75  # half size, times the sprite scale (1.5)


def load_arrow_image():
    """The soldier's arrow, cropped and turned to point up (like every rotated sprite)."""
    image = pygame.image.load(ARROW_FILE).convert_alpha()
    image = image.subsurface(image.get_bounding_rect()).copy()
    return pygame.transform.rotate(image, 90)


@functools.lru_cache(maxsize=4)
def arrow_images(view_scale):
    """The arrow and the impact frames, scaled for a level view scale (cached)."""
    arrow = load_arrow_image()
    arrow_scale = view_scale * ARROW_SCALE
    arrow = pygame.transform.scale(arrow, (round(arrow.get_width() * arrow_scale), round(arrow.get_height() * arrow_scale)))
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
            self.target.take_hit(ARROW_DAMAGE, from_player=True)
            sound.play_combat_sound("bow_impact", (self.x, self.y))  # quieter if it lands off screen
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


# The bow demon's arrow (points up, 5 x 12): the same pixels as the arrow nocked on its bow in the
# Shoot animation, drawn at the sprites' scale so it looks the same once it flies.
ENEMY_ARROW_FILE = os.path.join(
    os.path.dirname(os.path.abspath(__file__)), "..", "assets", "Enemies", "Bow Demon", "Demon_Arrow.png"
)
ENEMY_ARROW_SCALE = 1.5  # animation.SPRITE_SCALE, like the demon's own pixels
ENEMY_ARROW_SPEED = 120  # map pixels per second
# An arrow shot at the soldier flies straight: it hits him if it passes within this many map pixels
# of his body, and is gone after ENEMY_ARROW_RANGE map pixels (three grid cells) if it misses.
ENEMY_ARROW_HIT_RADIUS = 8
ENEMY_ARROW_RANGE = 144


@functools.lru_cache(maxsize=4)
def enemy_arrow_image(view_scale):
    image = pygame.image.load(ENEMY_ARROW_FILE).convert_alpha()
    scale = view_scale * ENEMY_ARROW_SCALE
    return pygame.transform.scale(image, (round(image.get_width() * scale), round(image.get_height() * scale)))


class DemonArrow:
    """A bow demon's arrow (its target has x, body_y, targetable and take_hit). Shot at a tower
    (`homing`), it homes on it and disappears if the tower is gone first. Shot at the soldier, it
    flies straight in the direction it was aimed at release, so he can dodge it: it hits him if it
    passes within ENEMY_ARROW_HIT_RADIUS of his body, else it vanishes after ENEMY_ARROW_RANGE.
    A hit deals `damage` and plays the impact smoke."""

    def __init__(self, position, target, damage, homing=True):
        self.x, self.y = position
        self.target = target
        self.damage = damage
        self.homing = homing
        dx, dy = target.x - self.x, target.body_y - self.y
        self.angle = angle_toward(dx, dy)
        length = math.hypot(dx, dy) or 1
        self.direction = (dx / length, dy / length)  # the aim at release, for a straight flight
        self.travelled = 0.0
        self.impact_time = None
        self.removed = False

    def update(self, dt):
        if self.impact_time is not None:
            self.impact_time += dt
            if self.impact_time >= IMPACT_FRAMES / IMPACT_FPS:
                self.removed = True
            return
        if not self.homing:
            self.fly_straight(dt)
            return
        if not self.target.targetable:
            self.removed = True
            return
        dx, dy = self.target.x - self.x, self.target.body_y - self.y
        distance = math.hypot(dx, dy)
        step = ENEMY_ARROW_SPEED * dt
        if distance <= step:
            self.x, self.y = self.target.x, self.target.body_y
            self.target.take_hit(self.damage)
            self.impact_time = 0.0
            return
        self.angle = angle_toward(dx, dy)
        self.x += dx / distance * step
        self.y += dy / distance * step

    def fly_straight(self, dt):
        step = ENEMY_ARROW_SPEED * dt
        self.x += self.direction[0] * step
        self.y += self.direction[1] * step
        self.travelled += step
        target = self.target
        if target.targetable and math.hypot(target.x - self.x, target.body_y - self.y) <= ENEMY_ARROW_HIT_RADIUS:
            target.take_hit(self.damage)
            sound.play_combat_sound("bow_impact")  # only arrows at the soldier fly straight
            self.impact_time = 0.0
        elif self.travelled >= ENEMY_ARROW_RANGE:
            self.removed = True

    def draw(self, screen, view):
        if self.impact_time is None:
            image = rotated(enemy_arrow_image(view.scale), self.angle)
        else:
            impact = arrow_images(view.scale)[1]
            image = impact[min(int(self.impact_time * IMPACT_FPS), IMPACT_FRAMES - 1)]
        screen.blit(image, image.get_rect(center=view.to_screen(self.x, self.y)))
