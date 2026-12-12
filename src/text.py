"""Outlined UI text, shared by the menus and the in-game HUD."""

import functools

import pygame

TEXT_OUTLINE_COLOR = (0, 0, 0)
TEXT_OUTLINE_WIDTH = 4


@functools.lru_cache(maxsize=None)
def render_outlined_text(font, text, color, outline_color=TEXT_OUTLINE_COLOR, width=TEXT_OUTLINE_WIDTH):
    """Render text with a solid outline `width` pixels thick around every glyph.

    Results are cached, because building the outline is too slow to repeat every frame.
    """
    text_surface = font.render(text, True, color)
    outline_surface = font.render(text, True, outline_color)

    size = (text_surface.get_width() + 2 * width, text_surface.get_height() + 2 * width)
    result = pygame.Surface(size, pygame.SRCALPHA)
    for dx in range(-width, width + 1):
        for dy in range(-width, width + 1):
            if dx or dy:
                result.blit(outline_surface, (width + dx, width + dy))
    result.blit(text_surface, (width, width))
    return result
