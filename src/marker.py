"""The arrow shown above the soldier while at least half of him is hidden behind a tower
or decor (such as a tree canopy): it points down at him and bobs slowly up and down."""

import functools
import math

import pygame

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
