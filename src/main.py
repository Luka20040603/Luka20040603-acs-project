"""Bastion - a tower defense game built with Python and Pygame.

Entry point of the game: opens the game window locked to 60 FPS and shows
the main menu and the options screen.
"""

import functools
import os

import pygame

from settings import load_settings, save_settings

FPS = 60
WINDOWED_SIZE = (1280, 720)

ASSETS_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "assets")
MAIN_MENU_LAYERS_DIR = os.path.join(ASSETS_DIR, "Moving_MainMenu_BG", "MountainsLayers")
MAIN_MENU_FONT = os.path.join(ASSETS_DIR, "Font", "BoldPixels.ttf")
MAIN_MENU_MUSIC = os.path.join(ASSETS_DIR, "Music and sounds", "02 - Title Theme.mp3")

# Native height of the parallax layer images; layers are scaled up from this.
PARALLAX_SOURCE_HEIGHT = 240

# Parallax layers from back to front: (file name, scroll speed in source pixels per second).
# Speeds match the original Godot scene (shader direction * 0.02 * texture width).
MAIN_MENU_LAYERS = (
    ("sky.png", 0.0),
    ("far-clouds.png", 2.56),
    ("near-clouds.png", 8.64),
    ("far-mountains.png", 19.2),
    ("mountains.png", 38.4),
    ("trees.png", 48.0),
)

TITLE_COLOR = (230, 230, 230)
BUTTON_TEXT_COLOR = (230, 230, 230)
TEXT_OUTLINE_COLOR = (0, 0, 0)
TEXT_OUTLINE_WIDTH = 4

BUTTON_LABELS = ("Start", "Options", "Exit")

# Options screen rows: (settings key, label shown on screen).
OPTION_ROWS = (
    ("fullscreen", "Display"),
    ("show_fps", "Show FPS"),
    ("music_volume", "Music Volume"),
)
# Every value an option can show; used to size the space between the arrows.
OPTION_VALUE_SAMPLES = ("Fullscreen", "Windowed", "On", "Off", "100%")
VOLUME_STEP = 1

FPS_COUNTER_MARGIN = 10

MAIN_MENU = "main_menu"
OPTIONS = "options"


def menu_slot_geometry(screen_rect, row_count):
    """Return (top, slot_height, spacing) for a vertically centered column of rows."""
    slot_height = screen_rect.height // 12
    spacing = slot_height // 2
    total_height = row_count * slot_height + (row_count - 1) * spacing
    top = screen_rect.centery - total_height // 2
    return top, slot_height, spacing


def create_menu_buttons(screen_rect, font):
    """Return (label, rect) pairs for the menu buttons, centered horizontally.

    Each rect is the clickable area and matches the size of the rendered label.
    """
    top, slot_height, spacing = menu_slot_geometry(screen_rect, len(BUTTON_LABELS))

    buttons = []
    for index, label in enumerate(BUTTON_LABELS):
        rect = pygame.Rect((0, 0), font.size(label))
        rect.center = (screen_rect.centerx, top + index * (slot_height + spacing) + slot_height // 2)
        buttons.append((label, rect))
    return buttons


class OptionRow:
    """Screen positions of one option: its label, its two arrows and its value."""

    def __init__(self, key, label, label_rect, left_arrow, right_arrow, value_center, row_rect):
        self.key = key
        self.label = label
        self.label_rect = label_rect
        self.left_arrow = left_arrow
        self.right_arrow = right_arrow
        self.value_center = value_center
        self.row_rect = row_rect


def create_options_layout(screen_rect, font):
    """Return (option rows, back button rect) for the options screen.

    Labels form a left column and the "< value >" controls a right column; the
    whole block is centered on the screen, with Back centered below it.
    """
    top, slot_height, spacing = menu_slot_geometry(screen_rect, len(OPTION_ROWS) + 1)

    label_width = max(font.size(label)[0] for _, label in OPTION_ROWS)
    column_gap = slot_height
    padding = font.size(" ")[0]
    left_arrow_width = font.size("<")[0]
    right_arrow_width = font.size(">")[0]
    value_width = max(font.size(value)[0] for value in OPTION_VALUE_SAMPLES)
    control_width = left_arrow_width + padding + value_width + padding + right_arrow_width

    block_width = label_width + column_gap + control_width
    left = screen_rect.centerx - block_width // 2
    control_left = left + label_width + column_gap

    rows = []
    for index, (key, label) in enumerate(OPTION_ROWS):
        center_y = top + index * (slot_height + spacing) + slot_height // 2

        label_rect = pygame.Rect((0, 0), font.size(label))
        label_rect.midleft = (left, center_y)
        left_arrow = pygame.Rect((0, 0), font.size("<"))
        left_arrow.midleft = (control_left, center_y)
        right_arrow = pygame.Rect((0, 0), font.size(">"))
        right_arrow.midright = (control_left + control_width, center_y)
        value_center = (control_left + control_width // 2, center_y)
        row_rect = pygame.Rect(left, center_y - slot_height // 2, block_width, slot_height)

        rows.append(OptionRow(key, label, label_rect, left_arrow, right_arrow, value_center, row_rect))

    back_rect = pygame.Rect((0, 0), font.size("Back"))
    back_rect.center = (
        screen_rect.centerx,
        top + len(OPTION_ROWS) * (slot_height + spacing) + slot_height // 2,
    )
    return rows, back_rect


def option_value_text(key, settings):
    """Return the text shown between the arrows for an option."""
    if key == "fullscreen":
        return "Fullscreen" if settings["fullscreen"] else "Windowed"
    if key == "show_fps":
        return "On" if settings["show_fps"] else "Off"
    return f"{settings['music_volume']}%"


class ParallaxLayer:
    """One horizontally tiling background layer that scrolls to the left."""

    def __init__(self, image, speed):
        self.image = image
        self.speed = speed  # screen pixels per second
        self.offset = 0.0

    def update(self, dt):
        self.offset = (self.offset + self.speed * dt) % self.image.get_width()

    def draw(self, screen):
        width = self.image.get_width()
        x = -int(self.offset)
        while x < screen.get_width():
            screen.blit(self.image, (x, 0))
            x += width


def load_parallax_layers(screen_size):
    """Load the main menu parallax layers, scaled to fill the screen height."""
    screen_width, screen_height = screen_size
    scale = screen_height / PARALLAX_SOURCE_HEIGHT

    layers = []
    for file_name, source_speed in MAIN_MENU_LAYERS:
        image = pygame.image.load(os.path.join(MAIN_MENU_LAYERS_DIR, file_name)).convert_alpha()
        if source_speed == 0:
            # The static sky is stretched to cover the whole screen.
            size = (screen_width, screen_height)
        else:
            size = (round(image.get_width() * scale), screen_height)
        layers.append(ParallaxLayer(pygame.transform.scale(image, size), source_speed * scale))
    return layers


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


def blit_text_centered(screen, font, text, center):
    """Draw outlined button-style text centered on a point."""
    surface = render_outlined_text(font, text, BUTTON_TEXT_COLOR)
    screen.blit(surface, surface.get_rect(center=center))


def draw_main_menu(screen, title_font, button_font, buttons):
    """Draw the title and the menu buttons."""
    screen_rect = screen.get_rect()
    title_surface = render_outlined_text(title_font, "BASTION", TITLE_COLOR)
    title_rect = title_surface.get_rect(centerx=screen_rect.centerx, centery=screen_rect.height // 6)
    screen.blit(title_surface, title_rect)

    for label, rect in buttons:
        blit_text_centered(screen, button_font, label, rect.center)


def draw_options(screen, font, rows, back_rect, settings):
    """Draw the option rows and the Back button."""
    for row in rows:
        blit_text_centered(screen, font, row.label, row.label_rect.center)
        blit_text_centered(screen, font, "<", row.left_arrow.center)
        blit_text_centered(screen, font, option_value_text(row.key, settings), row.value_center)
        blit_text_centered(screen, font, ">", row.right_arrow.center)
    blit_text_centered(screen, font, "Back", back_rect.center)


def draw_fps_counter(screen, font, fps):
    """Draw the FPS counter in the top left corner."""
    surface = render_outlined_text(font, str(round(fps)), BUTTON_TEXT_COLOR)
    screen.blit(surface, (FPS_COUNTER_MARGIN, FPS_COUNTER_MARGIN))


class Game:
    """Owns the window, the settings and the current screen."""

    def __init__(self):
        pygame.init()
        pygame.display.set_caption("Bastion")
        self.clock = pygame.time.Clock()
        self.settings = load_settings()
        self.scene = MAIN_MENU
        self.running = True
        self.apply_display_mode()
        self.play_menu_music()

    def play_menu_music(self):
        """Loop the main menu music at the saved volume (skipped if there is no audio device)."""
        if not pygame.mixer.get_init():
            return
        pygame.mixer.music.load(MAIN_MENU_MUSIC)
        self.apply_music_volume()
        pygame.mixer.music.play(loops=-1)

    def apply_music_volume(self):
        if pygame.mixer.get_init():
            pygame.mixer.music.set_volume(self.settings["music_volume"] / 100)

    def apply_display_mode(self):
        """Open the window in the current display mode and size everything to it."""
        if self.settings["fullscreen"]:
            self.screen = pygame.display.set_mode((0, 0), pygame.FULLSCREEN)
        else:
            self.screen = pygame.display.set_mode(WINDOWED_SIZE)

        # Cached text was rendered for the old window size.
        render_outlined_text.cache_clear()

        screen_rect = self.screen.get_rect()
        self.layers = load_parallax_layers(screen_rect.size)
        self.title_font = pygame.font.Font(MAIN_MENU_FONT, screen_rect.height // 6)
        self.button_font = pygame.font.Font(MAIN_MENU_FONT, screen_rect.height // 16)
        self.fps_font = pygame.font.Font(MAIN_MENU_FONT, screen_rect.height // 24)
        self.menu_buttons = create_menu_buttons(screen_rect, self.button_font)
        self.option_rows, self.back_rect = create_options_layout(screen_rect, self.button_font)

    def change_option(self, key, direction):
        """Step an option left (-1) or right (+1) and save the result."""
        if key == "fullscreen":
            self.settings["fullscreen"] = not self.settings["fullscreen"]
            save_settings(self.settings)
            self.apply_display_mode()
        elif key == "show_fps":
            self.settings["show_fps"] = not self.settings["show_fps"]
            save_settings(self.settings)
        elif key == "music_volume":
            volume = self.settings["music_volume"] + direction * VOLUME_STEP
            volume = max(0, min(100, volume))
            if volume != self.settings["music_volume"]:
                self.settings["music_volume"] = volume
                save_settings(self.settings)
                self.apply_music_volume()

    def handle_event(self, event):
        if event.type == pygame.QUIT:
            self.running = False
        elif self.scene == MAIN_MENU:
            self.handle_main_menu_event(event)
        elif self.scene == OPTIONS:
            self.handle_options_event(event)

    def handle_main_menu_event(self, event):
        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            for label, rect in self.menu_buttons:
                if rect.collidepoint(event.pos):
                    if label == "Options":
                        self.scene = OPTIONS
                    elif label == "Exit":
                        self.running = False
                    return

    def handle_options_event(self, event):
        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            if self.back_rect.collidepoint(event.pos):
                self.scene = MAIN_MENU
                return
            for row in self.option_rows:
                if row.left_arrow.collidepoint(event.pos):
                    self.change_option(row.key, -1)
                    return
                if row.right_arrow.collidepoint(event.pos):
                    self.change_option(row.key, 1)
                    return
        elif event.type == pygame.MOUSEWHEEL:
            mouse_pos = pygame.mouse.get_pos()
            for row in self.option_rows:
                if row.key == "music_volume" and row.row_rect.collidepoint(mouse_pos):
                    self.change_option(row.key, event.y)

    def draw(self):
        for layer in self.layers:
            layer.draw(self.screen)

        if self.scene == MAIN_MENU:
            draw_main_menu(self.screen, self.title_font, self.button_font, self.menu_buttons)
        elif self.scene == OPTIONS:
            draw_options(self.screen, self.button_font, self.option_rows, self.back_rect, self.settings)

        if self.settings["show_fps"]:
            draw_fps_counter(self.screen, self.fps_font, self.clock.get_fps())

    def run(self):
        dt = 0.0
        while self.running:
            for event in pygame.event.get():
                self.handle_event(event)

            for layer in self.layers:
                layer.update(dt)

            self.draw()
            pygame.display.flip()
            dt = self.clock.tick(FPS) / 1000

        pygame.quit()


if __name__ == "__main__":
    Game().run()
