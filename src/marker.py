"""Arrows: one above the soldier while at least half of him is hidden behind a tower or
decor (such as a tree canopy), pointing down at him and bobbing slowly up and down; and one
at the screen edge pointing to the right-most enemy while that enemy is off screen."""

import functools
import math

import pygame

from animation import angle_toward, remember_scales, rotated

# The arrow, one character per pixel (" " = transparent), 1 pixel = 1 map pixel.
MARKER_PIXELS = (
    "KKKK       KKKK",
    "KORRK     KRRDK",
    " KORRK   KRRDK ",
    "  KORRK KRRDK  ",
    "   KORRKRRDK   ",
    "    KORRRDK    ",
    "     KRRDK     ",
    "      KRK      ",
    "       K       ",
)
MARKER_COLORS = {
    "K": (74, 16, 28),  # outline
    "R": (196, 64, 42),  # body
    "O": (244, 140, 56),  # highlight
    "D": (140, 38, 34),  # shade
}
MARKER_COVER_FRACTION = 0.5  # share of the soldier's pixels that must be covered (from any side)
MARKER_GAP = 2  # map pixels between the arrow's tip and the top of the soldier's sprite
MARKER_BOB_HEIGHT = 2  # map pixels the arrow moves up and down
MARKER_BOB_PERIOD = 1.6  # seconds for one full up-and-down
# Seconds the soldier must stay less than half covered before the arrow disappears. Near the
# threshold his animation can cross it on some frames; this is longer than one animation
# frame, so the arrow doesn't flicker there.
MARKER_HIDE_DELAY = 0.25


def build_marker_image():
    image = pygame.Surface((len(MARKER_PIXELS[0]), len(MARKER_PIXELS)), pygame.SRCALPHA)
    for y, row in enumerate(MARKER_PIXELS):
        for x, char in enumerate(row):
            if char != " ":
                image.set_at((x, y), MARKER_COLORS[char])
    return image


@functools.lru_cache(maxsize=1024)
def mask_of(surface):
    """The opaque pixels of a surface (cached: sprites are reused every frame)."""
    return pygame.mask.from_surface(surface)


def covered_fraction(image, topleft, occluders):
    """Share (0-1) of the opaque pixels of `image` drawn at `topleft` that are covered by
    the occluders, (surface, topleft) pairs drawn after it (all in screen pixels)."""
    mask = mask_of(image)
    total = mask.count()
    if total == 0:
        return 0.0
    rect = image.get_rect(topleft=topleft)
    cover = pygame.Mask(rect.size)
    for surface, position in occluders:
        if rect.colliderect(surface.get_rect(topleft=position)):
            cover.draw(mask_of(surface), (position[0] - rect.x, position[1] - rect.y))
    return mask.overlap_area(cover, (0, 0)) / total


class PlayerMarker:
    """Drawn as an overlay above everything while `visible`."""

    def __init__(self, player):
        self.player = player
        self.native = build_marker_image()
        self.scale = None
        self.visible = False
        self.time = 0.0  # seconds since the arrow appeared (for the bobbing)
        self.exposed_time = 0.0  # seconds the soldier has been visible while the arrow shows

    @remember_scales
    def set_scale(self, scale):
        if scale != self.scale:
            self.scale = scale
            width, height = self.native.get_size()
            self.image = pygame.transform.scale(self.native, (round(width * scale), round(height * scale)))

    def update(self, dt, hidden):
        if hidden:
            if not self.visible:
                self.visible = True
                self.time = 0.0
            self.exposed_time = 0.0
        elif self.visible:
            self.exposed_time += dt
            if self.exposed_time >= MARKER_HIDE_DELAY:
                self.visible = False
        if self.visible:
            self.time += dt

    def draw(self, screen, view):
        if not self.visible:
            return
        frame, topleft = self.player.screen_image(view)
        sprite_top = topleft[1] + frame.get_bounding_rect().top
        # Whole map pixels, so the arrow moves in steps like the rest of the pixel art.
        bob = round(MARKER_BOB_HEIGHT * math.sin(2 * math.pi * self.time / MARKER_BOB_PERIOD))
        bottom = sprite_top - (MARKER_GAP + MARKER_BOB_HEIGHT + bob) * view.scale
        screen_x, _ = view.to_screen(self.player.x, self.player.y)
        screen.blit(self.image, self.image.get_rect(midbottom=(round(screen_x), round(bottom))))


EDGE_ARROW_GAP = 4  # map pixels between the edge arrow and the screen edge


class EnemyArrow:
    """The marker arrow at the screen edge, pointing to the right-most enemy (the one closest
    to leaving the map: the routes never go left) while that enemy is off screen."""

    def __init__(self):
        native = build_marker_image()
        self.native = pygame.transform.flip(native, False, True)  # pointing up, like other turned sprites
        self.scale = None
        self.target = None
        self.visible = False
        self.time = 0.0

    @remember_scales
    def set_scale(self, scale):
        if scale != self.scale:
            self.scale = scale
            width, height = self.native.get_size()
            self.image = pygame.transform.scale(self.native, (round(width * scale), round(height * scale)))

    def update(self, dt, enemies, view):
        targets = [enemy for enemy in enemies if enemy.targetable]
        # Right-most; on a tie (a vertical stretch of the route), the one further along it.
        self.target = max(targets, key=lambda enemy: (enemy.x, enemy.next_waypoint), default=None)
        visible = self.target is not None and not view.is_on_screen(self.target.x, self.target.body_y)
        if visible and not self.visible:
            self.time = 0.0
        self.visible = visible
        if visible:
            self.time += dt

    def draw(self, screen, view):
        if not self.visible:
            return
        rect = view.screen_rect
        target_x, target_y = view.to_screen(self.target.x, self.target.body_y)
        dx, dy = target_x - rect.centerx, target_y - rect.centery
        image = rotated(self.image, angle_toward(dx, dy))
        # Where the line from the screen centre to the enemy meets the screen edge, kept far
        # enough inside that the whole arrow shows, then bobbed along its direction.
        inset = (max(self.image.get_size()) / 2 + EDGE_ARROW_GAP * view.scale)
        half_width, half_height = rect.width / 2 - inset, rect.height / 2 - inset
        factor = min(half_width / abs(dx) if dx else math.inf, half_height / abs(dy) if dy else math.inf)
        length = math.hypot(dx, dy)
        bob = round(MARKER_BOB_HEIGHT * math.sin(2 * math.pi * self.time / MARKER_BOB_PERIOD)) * view.scale
        x = rect.centerx + dx * factor + dx / length * bob
        y = rect.centery + dy * factor + dy / length * bob
        screen.blit(image, image.get_rect(center=(round(x), round(y))))
