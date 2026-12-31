"""In-level HUD: the health bar and coin counter (top left), the town's health bar (top right)
and the tower bar (bottom)."""

import math
import os

import pygame

from text import render_outlined_text
from tower import greyed_out

COIN_TEXT_COLOR = (255, 215, 80)
SLOT_TEXT_DISABLED_COLOR = (110, 110, 110)
HUD_MARGIN_RATIO = 1 / 60  # of the screen height

HEALTH_BAR_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "assets", "UI", "Health Bar")
# The three layers share one 64 x 16 canvas and are drawn on top of each other.
HEALTH_FRAME_FILE = "Health_01.png"  # the empty frame (heart outline + bar)
HEALTH_FILL_FILE = "Health_01_Bar01.png"  # the red fill, cut to the current health
HEALTH_FILL_LEFT = 16  # x where the fill starts
HEALTH_FILL_WIDTH = 45
HEART_FILE = "Heart_Red.png"  # 4 frames of 16 x 16: full, 3/4, 1/2 and 1/4 heart
HEART_FRAMES = 4
HEART_AREA = (1, 0, 15, 15)  # where the heart is in the health bar frame (x, y, width, height)


class HealthBar:
    """The player's health in the top-left corner: a bar that empties and a heart that
    shrinks in quarters. Drawn at the level's pixel scale, like the rest of the art."""

    def __init__(self, screen_rect, scale):
        def load(name):
            return pygame.image.load(os.path.join(HEALTH_BAR_DIR, name)).convert_alpha()

        self.scale = scale
        frame = load(HEALTH_FRAME_FILE)
        self.native_size = frame.get_size()
        self.frame = self.scaled(frame)
        self.fill = load(HEALTH_FILL_FILE)
        hearts = load(HEART_FILE)
        size = hearts.get_height()
        self.hearts = [self.scaled(hearts.subsurface((i * size, 0, size, size))) for i in range(HEART_FRAMES)]
        margin = round(screen_rect.height * HUD_MARGIN_RATIO)
        self.position = (margin, margin)
        self.rect = self.frame.get_rect(topleft=self.position)
        self.cached_fill = (None, None)  # (health fraction, scaled fill image)

    def scaled(self, image):
        width, height = image.get_size()
        return pygame.transform.scale(image, (round(width * self.scale), round(height * self.scale)))

    def draw(self, screen, health, max_health):
        fraction = max(0.0, min(1.0, health / max_health))
        screen.blit(self.frame, self.position)
        if fraction > 0:
            if self.cached_fill[0] != fraction:
                width = HEALTH_FILL_LEFT + round(HEALTH_FILL_WIDTH * fraction)
                self.cached_fill = (fraction, self.scaled(self.fill.subsurface((0, 0, width, self.native_size[1]))))
            screen.blit(self.cached_fill[1], self.position)
            # Full heart above 3/4 health, then 3/4, 1/2 and 1/4 hearts; none at 0.
            heart = HEART_FRAMES - math.ceil(fraction * HEART_FRAMES)
            screen.blit(self.hearts[heart], self.position)


# The town's health bar (top right): Town_Health.png is the soldier's bar frame with a castle in
# place of the heart (made with the PixelLab workbench: two towers with red cone roofs and gold
# finials, a crenellated gatehouse with an arched gate, on a gold base), 64 x 20: the castle is
# taller than the heart, so the bar sits TOWN_BAR_TOP pixels lower than in Health_01.png.
TOWN_FRAME_FILE = "Town_Health.png"
TOWN_BAR_TOP = 4
# The red fill's two tones and the gold that replaces them.
TOWN_FILL_COLORS = {(255, 59, 25): (255, 210, 70), (153, 23, 0): (196, 128, 16)}


class TownHealthBar(HealthBar):
    """The town's health in the top-right corner: the bar empties as enemies reach the end of
    the path; a castle stands where the soldier's bar has its heart."""

    def __init__(self, screen_rect, scale):
        super().__init__(screen_rect, scale)
        frame = pygame.image.load(os.path.join(HEALTH_BAR_DIR, TOWN_FRAME_FILE)).convert_alpha()
        self.native_size = frame.get_size()
        self.frame = self.scaled(frame)
        # The gold fill, moved down with the bar onto a canvas the frame's size.
        red = self.fill
        self.fill = pygame.Surface(self.native_size, pygame.SRCALPHA)
        self.fill.blit(red, (0, TOWN_BAR_TOP))
        pixels = pygame.PixelArray(self.fill)
        for red_color, gold in TOWN_FILL_COLORS.items():
            pixels.replace(red_color, gold)
        del pixels
        margin = round(screen_rect.height * HUD_MARGIN_RATIO)
        self.rect = self.frame.get_rect(topright=(screen_rect.right - margin, margin))
        self.position = self.rect.topleft

    def draw(self, screen, health, max_health):
        fraction = max(0.0, min(1.0, health / max_health))
        screen.blit(self.frame, self.position)
        if fraction > 0:
            if self.cached_fill[0] != fraction:
                width = HEALTH_FILL_LEFT + round(HEALTH_FILL_WIDTH * fraction)
                self.cached_fill = (fraction, self.scaled(self.fill.subsurface((0, 0, width, self.native_size[1]))))
            screen.blit(self.cached_fill[1], self.position)


TOWER_UI_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "assets", "UI", "Towers")
SLOT_BACKGROUND_FILE = "UI_TravelBook_Slot01b.png"  # 30 x 30 brown box
SLOT_FRAME_FILE = "UI_TravelBook_Select01a.png"  # 30 x 30 corner brackets, drawn over the box
SLOT_FRAME_LIGHT_COLOR = (208, 196, 192)  # the brackets' light colour, turned gold while affordable
SLOT_ICON_HEIGHT = 0.55  # of the slot height; the cost goes below the tower
SLOT_COST_FONT_SIZE = 6  # slot pixels (so the cost scales with the slot)
SLOT_TEXT_INSET = 2  # slot pixels between the cost and the slot's bottom edge

# The coin next to the coin counter, one character per pixel (" " = transparent).
COIN_PIXELS = (
    "  KKKKKK  ",
    " KYYYYYYK ",
    "KYWWYYYYOK",
    "KYWYYYYYOK",
    "KYYYDDYYOK",
    "KYYYDDYYOK",
    "KYYYYYYYOK",
    "KYYYYYYOOK",
    " KOOOOOOK ",
    "  KKKKKK  ",
)
COIN_COLORS = {
    "K": (70, 40, 20),  # outline
    "Y": (245, 190, 50),  # gold
    "W": (255, 240, 160),  # highlight
    "O": (200, 130, 30),  # shade
    "D": (200, 130, 30),  # mark in the middle
}
COIN_GAP = 3  # coin pixels between the coin and the number


def build_coin_image():
    image = pygame.Surface((len(COIN_PIXELS[0]), len(COIN_PIXELS)), pygame.SRCALPHA)
    for y, row in enumerate(COIN_PIXELS):
        for x, char in enumerate(row):
            if char != " ":
                image.set_at((x, y), COIN_COLORS[char])
    return image


def scale_by(image, scale):
    width, height = image.get_size()
    return pygame.transform.scale(image, (round(width * scale), round(height * scale)))


class CoinCounter:
    """A pixel-art coin (centred under the health bar's heart) and the number of coins."""

    def __init__(self, health_bar, font, scale):
        self.font = font
        self.coin = scale_by(build_coin_image(), scale)
        self.gap = round(COIN_GAP * scale)
        # Centred under the heart of the health bar.
        x, y = health_bar.position
        heart_x, heart_y, heart_width, heart_height = HEART_AREA
        self.coin_rect = self.coin.get_rect(
            midtop=(round(x + (heart_x + heart_width / 2) * scale), round(y + (heart_y + heart_height) * scale) + self.gap)
        )

    def number_rect(self, coins):
        """The coin count's text and where it is drawn."""
        number = render_outlined_text(self.font, str(coins), COIN_TEXT_COLOR)
        return number, number.get_rect(midleft=(self.coin_rect.right + self.gap, self.coin_rect.centery))

    def rect(self, coins):
        """The screen area of the coin and the count."""
        return self.coin_rect.union(self.number_rect(coins)[1])

    def draw(self, screen, coins):
        screen.blit(self.coin, self.coin_rect)
        number, rect = self.number_rect(coins)
        screen.blit(number, rect)


class TowerBar:
    """One slot per tower type, centred at the bottom of the screen.

    A slot is the UI slot sprite (box + corner frame) at the level's pixel scale, showing the
    tower and its cost; the tower is greyed out while the player cannot afford it.
    """

    def __init__(self, screen_rect, font_file, tower_sprites, costs, scale):
        """`tower_sprites` and `costs` are dicts keyed by tower type name."""
        self.font = pygame.font.Font(font_file, round(SLOT_COST_FONT_SIZE * scale))
        self.outline = max(1, round(scale / 2))
        self.costs = costs
        self.scale = scale
        self.margin = round(screen_rect.height * HUD_MARGIN_RATIO)

        def load(name):
            return scale_by(pygame.image.load(os.path.join(TOWER_UI_DIR, name)).convert_alpha(), scale)

        self.slot_background = load(SLOT_BACKGROUND_FILE)
        self.slot_frame = load(SLOT_FRAME_FILE)
        self.slot_frame_gold = self.slot_frame.copy()
        pixels = pygame.PixelArray(self.slot_frame_gold)
        pixels.replace(SLOT_FRAME_LIGHT_COLOR, COIN_TEXT_COLOR)
        del pixels
        slot_width, slot_height = self.slot_background.get_size()
        gap = self.margin

        names = list(tower_sprites)
        total_width = len(names) * slot_width + (len(names) - 1) * gap
        left = screen_rect.centerx - total_width // 2
        top = screen_rect.bottom - self.margin - slot_height

        self.slots = {}
        self.icons = {}
        self.disabled_icons = {}
        for index, name in enumerate(names):
            rect = pygame.Rect(left + index * (slot_width + gap), top, slot_width, slot_height)
            self.slots[name] = rect
            image = tower_sprites[name].native_image
            icon_height = round(slot_height * SLOT_ICON_HEIGHT)
            icon_width = round(image.get_width() * icon_height / image.get_height())
            icon = pygame.transform.scale(image, (icon_width, icon_height))
            self.icons[name] = icon
            self.disabled_icons[name] = greyed_out(icon)
        self.rect = pygame.Rect(left, top, total_width, slot_height)  # the whole bar

    def slot_at(self, position):
        """The tower type whose slot is at a screen position, or None."""
        for name, rect in self.slots.items():
            if rect.collidepoint(position):
                return name
        return None

    def draw(self, screen, coins, opacity=1.0):
        """Draw the slots; `opacity` (0-1) fades the whole bar (see Game.update_tower_bar)."""
        if opacity <= 0:
            return
        if opacity < 1:
            # Drawn on its own surface first, so overlapping parts don't show through each other.
            layer = pygame.Surface(self.rect.size, pygame.SRCALPHA)
            self.draw_slots(layer, coins, (-self.rect.x, -self.rect.y))
            layer.set_alpha(round(255 * opacity))
            screen.blit(layer, self.rect)
        else:
            self.draw_slots(screen, coins, (0, 0))

    def draw_slots(self, screen, coins, offset):
        inset = round(SLOT_TEXT_INSET * self.scale)
        for name, rect in self.slots.items():
            rect = rect.move(offset)
            affordable = coins >= self.costs[name]
            screen.blit(self.slot_background, rect)
            icon = self.icons[name] if affordable else self.disabled_icons[name]
            screen.blit(icon, icon.get_rect(midtop=(rect.centerx, rect.top + inset * 2)))
            color = COIN_TEXT_COLOR if affordable else SLOT_TEXT_DISABLED_COLOR
            cost = render_outlined_text(self.font, str(self.costs[name]), color, width=self.outline)
            screen.blit(cost, cost.get_rect(midbottom=(rect.centerx, rect.bottom - inset)))
            screen.blit(self.slot_frame_gold if affordable else self.slot_frame, rect)
