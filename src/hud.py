"""In-level HUD: the coin counter and the tower bar at the bottom of the screen."""

import pygame

from text import render_outlined_text
from tower import greyed_out

HUD_TEXT_COLOR = (230, 230, 230)
COIN_TEXT_COLOR = (255, 215, 80)
SLOT_COLOR = (20, 20, 30, 170)
SLOT_BORDER_COLOR = (230, 230, 230)
SLOT_BORDER_DISABLED_COLOR = (110, 110, 110)
HUD_MARGIN_RATIO = 1 / 60  # of the screen height


class TowerBar:
    """One slot per tower type, centred at the bottom of the screen, plus the coin counter.

    A slot shows the tower and its cost, and is greyed out while the player cannot afford it.
    """

    def __init__(self, screen_rect, font, tower_sprites, costs):
        """`tower_sprites` and `costs` are dicts keyed by tower type name."""
        self.font = font
        self.costs = costs
        self.margin = round(screen_rect.height * HUD_MARGIN_RATIO)
        slot_size = screen_rect.height // 8
        gap = self.margin

        names = list(tower_sprites)
        total_width = len(names) * slot_size + (len(names) - 1) * gap
        left = screen_rect.centerx - total_width // 2
        top = screen_rect.bottom - self.margin - slot_size

        self.slots = {}
        self.icons = {}
        self.disabled_icons = {}
        for index, name in enumerate(names):
            rect = pygame.Rect(left + index * (slot_size + gap), top, slot_size, slot_size)
            self.slots[name] = rect
            image = tower_sprites[name].native_image
            # Fit the tower in the upper part of the slot, leaving room for the cost below.
            icon_height = round(slot_size * 0.62)
            icon_width = round(image.get_width() * icon_height / image.get_height())
            icon = pygame.transform.scale(image, (icon_width, icon_height))
            self.icons[name] = icon
            self.disabled_icons[name] = greyed_out(icon)

        self.slot_background = pygame.Surface((slot_size, slot_size), pygame.SRCALPHA)
        self.slot_background.fill(SLOT_COLOR)
        self.coin_position = (self.margin, screen_rect.bottom - self.margin)

    def slot_at(self, position):
        """The tower type whose slot is at a screen position, or None."""
        for name, rect in self.slots.items():
            if rect.collidepoint(position):
                return name
        return None

    def draw(self, screen, coins):
        for name, rect in self.slots.items():
            affordable = coins >= self.costs[name]
            screen.blit(self.slot_background, rect)
            border = SLOT_BORDER_COLOR if affordable else SLOT_BORDER_DISABLED_COLOR
            pygame.draw.rect(screen, border, rect, max(2, rect.width // 40))

            icon = self.icons[name] if affordable else self.disabled_icons[name]
            screen.blit(icon, icon.get_rect(midtop=(rect.centerx, rect.top + self.margin // 2)))

            color = COIN_TEXT_COLOR if affordable else SLOT_BORDER_DISABLED_COLOR
            cost = render_outlined_text(self.font, str(self.costs[name]), color)
            screen.blit(cost, cost.get_rect(midbottom=(rect.centerx, rect.bottom)))

        coins_text = render_outlined_text(self.font, f"Coins: {coins}", COIN_TEXT_COLOR)
        screen.blit(coins_text, coins_text.get_rect(bottomleft=self.coin_position))
