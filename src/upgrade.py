"""Tower levels: the pixel art and overlays shown when a tower can level up or in build mode.

A tower that is ready to level up (see `Tower.ready_to_level`) gets a blinking white border
(`ready_outline`) and a floating LEVEL UP sign (`LevelUpSign`, after Inspiration/Level up.png);
next to it, the soldier sees the E key (`UpgradePrompt`). In build mode every attack tower shows
its level on a plaque with a roman numeral (`LevelBadge`, after Inspiration/level badge.png).
"""

import functools
import math

import pygame

from animation import SPRITE_SCALE

OUTLINE = (20, 16, 18)

# --- LEVEL UP sign -------------------------------------------------------------------------
# Chunky 5 x 5 letters with 2 px strokes, filled from yellow at the top to red at the bottom
# like the reference, with the game's dark outline and one row of depth below; a green arrow
# right of "UP", poking up above the letters.
LETTERS = {
    "L": ("##...", "##...", "##...", "##...", "#####"),
    "E": ("#####", "##...", "####.", "##...", "#####"),
    "V": ("##.##", "##.##", "##.##", ".###.", "..#.."),
    "U": ("##.##", "##.##", "##.##", "##.##", ".###."),
    "P": ("####.", "##.##", "####.", "##...", "##..."),
}
ARROW = ("...#...", "..###..", ".#####.", "#######", "..###..", "..###..")
LETTER_ROWS = ((255, 226, 92), (255, 196, 64), (246, 150, 44), (232, 108, 42), (210, 66, 46))
ARROW_COLORS = {"light": (150, 222, 102), "mid": (98, 186, 72), "dark": (54, 130, 54)}
LEVEL_UP_GAP = 4  # map pixels between the top of the tower and the sign
LEVEL_UP_BOB_HEIGHT = 2  # map pixels the sign moves up and down
LEVEL_UP_BOB_PERIOD = 1.2  # seconds per bob
UPGRADE_PROMPT_GAP = 2  # map pixels between the sign and the E key

# --- Blinking border of a tower ready to level up -------------------------------------------
READY_OUTLINE_COLOR = (255, 255, 255)
READY_OUTLINE_ALPHA = (90, 230)  # alpha range of the blink
READY_OUTLINE_PERIOD = 1.0  # seconds per blink

# --- Level badge (build mode) --------------------------------------------------------------
# Roman numerals with joined serifs (like the reference's XII), raised in light stone.
NUMERALS = {
    1: ("###", ".#.", ".#.", ".#.", "###"),
    2: ("#####", ".#.#.", ".#.#.", ".#.#.", "#####"),
    3: ("#######", ".#.#.#.", ".#.#.#.", ".#.#.#.", "#######"),
}
BADGE_COLORS = {
    "frame_light": (196, 166, 138),
    "frame": (150, 116, 92),
    "frame_dark": (98, 72, 60),
    "face": (122, 94, 78),
    "face_dark": (100, 76, 64),
    "rivet": (232, 216, 196),
    "numeral": (230, 212, 188),
    "numeral_shadow": (62, 44, 38),
}
BADGE_GAP = 3  # map pixels between the top of the tower and the badge
BADGE_LABEL_GAP = 3  # extra map pixels above a countdown or a health bar, so the badge doesn't crowd it


def outlined(pixels_image):
    """`pixels_image` with a 1 px OUTLINE around it and one more OUTLINE row below (depth),
    on a canvas 1 px bigger on every side and 2 px taller at the bottom."""
    width, height = pixels_image.get_size()
    result = pygame.Surface((width + 2, height + 3), pygame.SRCALPHA)
    mask = pygame.mask.from_surface(pixels_image)
    shape = mask.to_surface(setcolor=OUTLINE, unsetcolor=(0, 0, 0, 0))
    for dx, dy in ((0, 1), (2, 1), (1, 0), (1, 2), (0, 0), (2, 0), (0, 2), (2, 2), (1, 3), (0, 3), (2, 3)):
        result.blit(shape, (dx, dy))
    result.blit(pixels_image, (1, 1))
    return result


def level_up_image():
    """The LEVEL UP sign at native size (sprite pixels)."""
    lines = [("LEVEL", False), ("UP", True)]
    widths = [len(text) * 6 - 1 + (len(ARROW[0]) + 2 if arrow else 0) for text, arrow in lines]
    width, height = max(widths), 5 * 2 + 2
    image = pygame.Surface((width, height), pygame.SRCALPHA)
    for line, ((text, arrow), line_width) in enumerate(zip(lines, widths)):
        left, top = (width - line_width) // 2, line * 7
        for index, char in enumerate(text):
            for y, row in enumerate(LETTERS[char]):
                for x, cell in enumerate(row):
                    if cell == "#":
                        image.set_at((left + index * 6 + x, top + y), LETTER_ROWS[y])
        if arrow:
            arrow_left, arrow_top = left + len(text) * 6 + 1, top + 5 - len(ARROW)
            for y, row in enumerate(ARROW):
                for x, cell in enumerate(row):
                    if cell == "#":
                        # light along its left edges, dark along its right edges
                        left_open = x == 0 or row[x - 1] != "#"
                        right_open = x == len(row) - 1 or row[x + 1] != "#"
                        shade = "light" if left_open else "dark" if right_open else "mid"
                        image.set_at((arrow_left + x, arrow_top + y), ARROW_COLORS[shade])
    return outlined(image)


def badge_image(level):
    """The plaque with the roman numeral for `level`, at native size (sprite pixels)."""
    numeral = NUMERALS[level]
    width, height = len(numeral[0]) + 8, len(numeral) + 6
    colors = BADGE_COLORS
    image = pygame.Surface((width, height), pygame.SRCALPHA)
    image.fill(OUTLINE, (1, 0, width - 2, height))
    image.fill(OUTLINE, (0, 1, width, height - 2))
    image.fill(colors["frame"], (1, 1, width - 2, height - 2))
    image.fill(colors["frame_light"], (1, 1, width - 2, 1))
    image.fill(colors["frame_light"], (1, 1, 1, height - 2))
    image.fill(colors["frame_dark"], (1, height - 2, width - 2, 1))
    image.fill(colors["frame_dark"], (width - 2, 1, 1, height - 2))
    image.fill(colors["frame_dark"], (2, 2, width - 4, height - 4))  # the face's sunken edge
    image.fill(colors["face"], (3, 3, width - 6, height - 6))
    image.fill(colors["face_dark"], (3, 3, width - 6, 1))
    for x, y in ((1, 1), (width - 2, 1), (1, height - 2), (width - 2, height - 2)):
        image.set_at((x, y), colors["rivet"])
    for y, row in enumerate(numeral):
        for x, cell in enumerate(row):
            if cell == "#":
                image.set_at((4 + x + 1, 3 + y + 1), colors["numeral_shadow"])
    for y, row in enumerate(numeral):
        for x, cell in enumerate(row):
            if cell == "#":
                image.set_at((4 + x, 3 + y), colors["numeral"])
    return image


@functools.lru_cache(maxsize=None)
def scaled_level_up(scale):
    image = level_up_image()
    size = (round(image.get_width() * scale * SPRITE_SCALE), round(image.get_height() * scale * SPRITE_SCALE))
    return pygame.transform.scale(image, size)


@functools.lru_cache(maxsize=None)
def scaled_badge(level, scale):
    image = badge_image(level)
    size = (round(image.get_width() * scale * SPRITE_SCALE), round(image.get_height() * scale * SPRITE_SCALE))
    return pygame.transform.scale(image, size)


def images_top(tower, view):
    """Screen y of the top of a tower's images (its construction site while building)."""
    return min(topleft[1] for _, topleft in tower.images(view))


def sign_base(tower, view):
    """Screen y above which the LEVEL UP sign and the level badge go: the top of the tower's images, of a food
    table's floating food, of a damaged tower's health bar, and of a countdown shown above it
    (see BuildTimer)."""
    from tower import BUILD_TIMER_VISIBLE_HEIGHT, countdown_bottom, health_bar_space  # tower imports this module
    top = images_top(tower, view)
    if getattr(tower, "food", None):
        top = min(top, tower.food_screen_rect(view).top)
    if tower.damaged:
        top -= health_bar_space(view)
    if tower.countdown() is not None:
        # From the countdown's digits (where BuildTimer puts it), like a health bar.
        top = min(top, countdown_bottom(tower, view) - round(BUILD_TIMER_VISIBLE_HEIGHT * view.scale))
    return top


def ready_outline(images, width):
    """A white ring `width` screen pixels wide around the opaque pixels of `images` ((surface,
    screen top-left) pairs), as (surface, top-left)."""
    area = pygame.Rect(images[0][1], images[0][0].get_size())
    for image, topleft in images[1:]:
        area.union_ip(pygame.Rect(topleft, image.get_size()))
    area.inflate_ip(2 * width, 2 * width)
    mask = pygame.mask.Mask(area.size)
    for image, (left, top) in images:
        mask.draw(pygame.mask.from_surface(image), (left - area.x, top - area.y))
    brush = pygame.mask.Mask((2 * width + 1, 2 * width + 1), fill=True)
    ring = mask.convolve(brush, None, (-width, -width))
    ring.erase(mask, (0, 0))
    return ring.to_surface(setcolor=READY_OUTLINE_COLOR, unsetcolor=(0, 0, 0, 0)), area.topleft


def ready_outline_alpha():
    low, high = READY_OUTLINE_ALPHA
    phase = pygame.time.get_ticks() / 1000 / READY_OUTLINE_PERIOD * 2 * math.pi
    return round(low + (high - low) * (math.sin(phase) + 1) / 2)


class LevelUpSign:
    """The LEVEL UP sign floating above a tower that is ready to level up (an overlay)."""

    def __init__(self, tower):
        self.tower = tower

    def rect(self, view):
        image = scaled_level_up(view.scale)
        phase = pygame.time.get_ticks() / 1000 / LEVEL_UP_BOB_PERIOD * 2 * math.pi
        bob = round(LEVEL_UP_BOB_HEIGHT * (math.sin(phase) - 1) / 2) * view.scale  # whole map pixels
        bottom = sign_base(self.tower, view) - round(LEVEL_UP_GAP * view.scale) + bob
        centre_x = view.to_screen(self.tower.footprint.centerx, 0)[0]
        return image.get_rect(midbottom=(round(centre_x), round(bottom)))

    def draw(self, screen, view):
        screen.blit(scaled_level_up(view.scale), self.rect(view))


@functools.lru_cache(maxsize=None)
def scaled_key(scale):
    """The food table's E key, at the sprite scale of a view."""
    from building import eat_key_image  # building imports tower, which imports this module
    image = eat_key_image()
    size = (round(image.get_width() * scale * SPRITE_SCALE), round(image.get_height() * scale * SPRITE_SCALE))
    return pygame.transform.scale(image, size)


class UpgradePrompt:
    """The flashing E key right of a tower's LEVEL UP sign, while the soldier can level it up
    (it blinks like the food table's, every EAT_PROMPT_BLINK seconds)."""

    def __init__(self, tower):
        self.sign = LevelUpSign(tower)

    def draw(self, screen, view):
        from building import EAT_PROMPT_BLINK
        if (pygame.time.get_ticks() / 1000 / EAT_PROMPT_BLINK) % 2 >= 1:
            return
        sign = self.sign.rect(view)
        key = scaled_key(view.scale)
        screen.blit(key, key.get_rect(
            midleft=(sign.right + round(UPGRADE_PROMPT_GAP * view.scale), sign.centery)))


class LevelBadge:
    """A tower's level on a plaque above it, shown in build mode (an overlay, so nothing covers it)."""

    def __init__(self, tower):
        self.tower = tower

    def draw(self, screen, view):
        image = scaled_badge(self.tower.level, view.scale)
        gap = BADGE_GAP
        if self.tower.countdown() is not None or self.tower.damaged:
            gap += BADGE_LABEL_GAP
        bottom = sign_base(self.tower, view) - round(gap * view.scale)
        centre_x = view.to_screen(self.tower.footprint.centerx, 0)[0]
        screen.blit(image, image.get_rect(midbottom=(round(centre_x), round(bottom))))
