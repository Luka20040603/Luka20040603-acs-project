"""Bastion - a tower defense game built with Python and Pygame.

Entry point of the game: opens the game window locked to 60 FPS and shows
the main menu and the options screen.
"""

import os
import random

import pygame

from enemy import EnemySpawner, load_enemy_sheets
from coin import Coin, CoinSprites
from food import FOOD_HEAL, FoodSprites, maybe_drop_food
from marker import MARKER_COVER_FRACTION, PlayerMarker, covered_fraction
from level import LEVELS, LevelView, path_to_map_pixels
from hud import CoinCounter, HealthBar, TowerBar
from player import PLAYER_MAX_HEALTH, Player
from tower import TOWER_TYPES, PlacementPreview, Tower, TowerSprite, can_place, footprint_under_mouse
from settings import load_settings, save_settings
from text import render_outlined_text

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

BUTTON_LABELS = ("Start", "Options", "Exit")
PAUSE_BUTTON_LABELS = ("Resume", "Options", "Exit")
GAME_OVER_BUTTON_LABELS = ("Try Again", "Exit")
# Level select screen: one button per level, then Back.
LEVEL_SELECT_LABELS = tuple(level["name"] for level in LEVELS) + ("Back",)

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
LEVEL = "level"
PAUSED = "paused"
PLACING = "placing"  # the game is frozen while the player places a bought tower
GAME_OVER = "game_over"  # the player's health ran out
LEVEL_SELECT = "level_select"

LEVEL_BACKGROUND_COLOR = (0, 0, 0)
# Translucent black drawn over the level while the game is paused.
PAUSE_OVERLAY_COLOR = (0, 0, 0, 150)


def menu_slot_geometry(screen_rect, row_count):
    """Return (top, slot_height, spacing) for a vertically centered column of rows."""
    slot_height = screen_rect.height // 12
    spacing = slot_height // 2
    total_height = row_count * slot_height + (row_count - 1) * spacing
    top = screen_rect.centery - total_height // 2
    return top, slot_height, spacing


def create_menu_buttons(screen_rect, font, labels=BUTTON_LABELS):
    """Return (label, rect) pairs for the menu buttons, centered horizontally.

    Each rect is the clickable area and matches the size of the rendered label.
    """
    top, slot_height, spacing = menu_slot_geometry(screen_rect, len(labels))

    buttons = []
    for index, label in enumerate(labels):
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


def blit_text_centered(screen, font, text, center):
    """Draw outlined button-style text centered on a point."""
    surface = render_outlined_text(font, text, BUTTON_TEXT_COLOR)
    screen.blit(surface, surface.get_rect(center=center))


def draw_menu(screen, title_font, button_font, title, buttons):
    """Draw a menu: a title at the top and a centered column of buttons."""
    screen_rect = screen.get_rect()
    title_surface = render_outlined_text(title_font, title, TITLE_COLOR)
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
    """Draw the FPS counter in the top right corner."""
    surface = render_outlined_text(font, str(round(fps)), BUTTON_TEXT_COLOR)
    screen.blit(surface, surface.get_rect(topright=(screen.get_width() - FPS_COUNTER_MARGIN, FPS_COUNTER_MARGIN)))


class Game:
    """Owns the window, the settings and the current screen."""

    def __init__(self):
        pygame.init()
        pygame.display.set_caption("Bastion")
        self.clock = pygame.time.Clock()
        self.settings = load_settings()
        self.scene = MAIN_MENU
        # Where the options screen's Back button returns to.
        self.options_return_scene = MAIN_MENU
        # Index into LEVELS of the level being played.
        self.current_level = 0
        self.player = None
        self.enemy_sheets = {}
        self.enemies = []
        self.projectiles = []
        self.spawner = None
        self.towers = []
        self.coins = 0
        self.placing_tower = None  # tower type being placed, in the PLACING scene
        self.food = []
        self.food_sprites = None
        self.dropped_coins = []
        self.coin_sprites = None
        self.rng = random.Random()
        # Tower images are loaded once; they only need rescaling when the window changes.
        self.tower_sprites = None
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
        self.pause_buttons = create_menu_buttons(screen_rect, self.button_font, PAUSE_BUTTON_LABELS)
        self.game_over_buttons = create_menu_buttons(screen_rect, self.button_font, GAME_OVER_BUTTON_LABELS)
        self.level_select_buttons = create_menu_buttons(screen_rect, self.button_font, LEVEL_SELECT_LABELS)
        self.option_rows, self.back_rect = create_options_layout(screen_rect, self.button_font)
        self.build_current_level()
        self.pause_overlay = pygame.Surface(screen_rect.size, pygame.SRCALPHA)
        self.pause_overlay.fill(PAUSE_OVERLAY_COLOR)

    def build_current_level(self):
        """Draw the current level's map, sized to the window."""
        level = LEVELS[self.current_level]
        self.level_view = LevelView(level["map"], level["decor"], self.screen.get_size(), level.get("ponds", ()))
        if self.player:
            self.player.set_scale(self.level_view.scale)
            self.player_marker.set_scale(self.level_view.scale)
        for sheet in self.enemy_sheets.values():
            sheet.set_scale(self.level_view.scale)
        if self.tower_sprites is None:
            self.tower_sprites = {name: TowerSprite(tower_type) for name, tower_type in TOWER_TYPES.items()}
        for sprite in self.tower_sprites.values():
            sprite.set_scale(self.level_view.scale)
        if self.food_sprites is None:
            self.food_sprites = FoodSprites()
        self.food_sprites.set_scale(self.level_view.scale)
        if self.coin_sprites is None:
            self.coin_sprites = CoinSprites()
        self.coin_sprites.set_scale(self.level_view.scale)
        costs = {name: tower_type["cost"] for name, tower_type in TOWER_TYPES.items()}
        self.tower_bar = TowerBar(self.screen.get_rect(), MAIN_MENU_FONT, self.tower_sprites, costs, self.level_view.scale)
        self.health_bar = HealthBar(self.screen.get_rect(), self.level_view.scale)
        self.coin_counter = CoinCounter(self.health_bar, self.fps_font, self.level_view.scale)

    def start_level(self, index):
        """Load a level and start playing it, with the soldier in the middle of the map."""
        self.current_level = index
        self.player = None
        self.build_current_level()
        self.player = Player(self.level_view.map_rect.center)
        self.player.set_scale(self.level_view.scale)
        self.player_marker = PlayerMarker(self.player)
        self.player_marker.set_scale(self.level_view.scale)

        self.enemy_sheets = load_enemy_sheets()
        for sheet in self.enemy_sheets.values():
            sheet.set_scale(self.level_view.scale)
        self.enemies = []
        self.projectiles = []
        self.towers = []
        self.coins = 0
        self.placing_tower = None
        self.food = []
        self.dropped_coins = []
        paths = [path_to_map_pixels(path) for path in LEVELS[index]["paths"]]
        self.spawner = EnemySpawner(self.enemy_sheets, paths)
        self.scene = LEVEL
        if pygame.mixer.get_init():
            pygame.mixer.music.stop()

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
        elif self.scene == LEVEL:
            self.handle_level_event(event)
        elif self.scene == PAUSED:
            self.handle_pause_event(event)
        elif self.scene == PLACING:
            self.handle_placing_event(event)
        elif self.scene == GAME_OVER:
            self.handle_game_over_event(event)
        elif self.scene == LEVEL_SELECT:
            self.handle_level_select_event(event)

    def in_gameplay(self):
        """True while the level is shown: playing, paused, or in options opened from pause."""
        return self.scene in (LEVEL, PAUSED, PLACING, GAME_OVER) or (
            self.scene == OPTIONS and self.options_return_scene == PAUSED
        )

    def handle_main_menu_event(self, event):
        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            for label, rect in self.menu_buttons:
                if rect.collidepoint(event.pos):
                    if label == "Start":
                        self.scene = LEVEL_SELECT
                    elif label == "Options":
                        self.options_return_scene = MAIN_MENU
                        self.scene = OPTIONS
                    elif label == "Exit":
                        self.running = False
                    return

    def handle_level_select_event(self, event):
        if event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
            # Esc works like the Back button.
            self.scene = MAIN_MENU
        elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            for index, (label, rect) in enumerate(self.level_select_buttons):
                if rect.collidepoint(event.pos):
                    if label == "Back":
                        self.scene = MAIN_MENU
                    else:
                        self.start_level(index)
                    return

    def handle_options_event(self, event):
        if event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
            # Esc works like the Back button.
            self.scene = self.options_return_scene
        elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            if self.back_rect.collidepoint(event.pos):
                self.scene = self.options_return_scene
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

    def handle_level_event(self, event):
        if event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
            self.scene = PAUSED
        elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            name = self.tower_bar.slot_at(event.pos)
            if name and self.coins >= TOWER_TYPES[name]["cost"]:
                self.placing_tower = name
                self.scene = PLACING

    def placement_footprint(self):
        """The footprint under the mouse, and whether the tower can be placed there."""
        footprint = footprint_under_mouse(self.level_view, pygame.mouse.get_pos())
        blockers = (
            self.level_view.placement_blockers
            + [tower.footprint for tower in self.towers]
            + [self.player.feet_rect(self.player.x, self.player.y)]
        )
        valid = can_place(footprint, self.level_view.level_map, blockers, self.level_view.map_rect)
        return footprint, valid

    def handle_placing_event(self, event):
        """Left click on a valid spot places the tower; right click or Esc cancels (no cost)."""
        cancel = (event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE) or (
            event.type == pygame.MOUSEBUTTONDOWN and event.button == 3
        )
        if cancel:
            self.placing_tower = None
            self.scene = LEVEL
        elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            footprint, valid = self.placement_footprint()
            if valid:
                self.towers.append(Tower(self.tower_sprites[self.placing_tower], footprint))
                self.coins -= TOWER_TYPES[self.placing_tower]["cost"]
                self.placing_tower = None
                self.scene = LEVEL

    def handle_pause_event(self, event):
        if event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
            self.scene = LEVEL
        elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            for label, rect in self.pause_buttons:
                if rect.collidepoint(event.pos):
                    if label == "Resume":
                        self.scene = LEVEL
                    elif label == "Options":
                        self.options_return_scene = PAUSED
                        self.scene = OPTIONS
                    elif label == "Exit":
                        self.scene = MAIN_MENU
                        self.play_menu_music()
                    return

    def handle_game_over_event(self, event):
        """Try Again restarts the current level; Exit returns to the main menu."""
        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            for label, rect in self.game_over_buttons:
                if rect.collidepoint(event.pos):
                    if label == "Try Again":
                        self.start_level(self.current_level)
                    elif label == "Exit":
                        self.scene = MAIN_MENU
                        self.play_menu_music()
                    return

    def draw_level_background(self, dimmed):
        self.screen.fill(LEVEL_BACKGROUND_COLOR)
        actors = [self.player, *self.enemies, *self.towers, *self.food, *self.dropped_coins]
        if self.scene == PLACING:
            footprint, valid = self.placement_footprint()
            actors.append(PlacementPreview(self.tower_sprites[self.placing_tower], footprint, valid))
        self.level_view.draw(self.screen, actors, [*self.projectiles, self.player_marker])
        self.tower_bar.draw(self.screen, self.coins)
        self.health_bar.draw(self.screen, self.player.health, PLAYER_MAX_HEALTH)
        self.coin_counter.draw(self.screen, self.coins)
        if dimmed:
            self.screen.blit(self.pause_overlay, (0, 0))

    def draw(self):
        if self.in_gameplay():
            self.draw_level_background(dimmed=self.scene not in (LEVEL, PLACING))
        else:
            for layer in self.layers:
                layer.draw(self.screen)

        if self.scene == MAIN_MENU:
            draw_menu(self.screen, self.title_font, self.button_font, "BASTION", self.menu_buttons)
        elif self.scene == PAUSED:
            draw_menu(self.screen, self.title_font, self.button_font, "PAUSED", self.pause_buttons)
        elif self.scene == GAME_OVER:
            draw_menu(self.screen, self.title_font, self.button_font, "GAME OVER", self.game_over_buttons)
        elif self.scene == LEVEL_SELECT:
            draw_menu(self.screen, self.title_font, self.button_font, "SELECT LEVEL", self.level_select_buttons)
        elif self.scene == OPTIONS:
            draw_options(self.screen, self.button_font, self.option_rows, self.back_rect, self.settings)

        if self.settings["show_fps"]:
            draw_fps_counter(self.screen, self.fps_font, self.clock.get_fps())

    def update_level(self, dt):
        self.spawner.update(dt, self.enemies)
        self.player.update(
            dt,
            pygame.key.get_pressed(),
            self.level_view.colliders + [tower.footprint for tower in self.towers],
            self.level_view.map_rect,
            self.enemies,
            self.projectiles,
        )
        for tower in self.towers:
            tower.update(dt, self.enemies, self.projectiles)
        for projectile in self.projectiles:
            projectile.update(dt)
        for enemy in self.enemies:
            enemy.update(dt, self.player)
        self.projectiles = [projectile for projectile in self.projectiles if not projectile.removed]
        for enemy in self.enemies:
            if enemy.died:
                self.dropped_coins.append(Coin(self.coin_sprites, (enemy.x, enemy.y), self.level_view, self.rng))
                food = maybe_drop_food(
                    self.food_sprites, (enemy.x, enemy.y), self.level_view, self.food, self.rng
                )
                if food:
                    self.food.append(food)
        self.enemies = [enemy for enemy in self.enemies if not enemy.removed]

        feet = self.player.feet_rect(self.player.x, self.player.y)
        for food in self.food:
            food.update(dt)
            if not food.removed and not self.player.dead and food.rect.colliderect(feet):
                self.player.heal(FOOD_HEAL)
                food.removed = True
        self.food = [food for food in self.food if not food.removed]
        for coin in self.dropped_coins:
            coin.update(dt)
            if coin.landed and not coin.removed and not self.player.dead and coin.rect.colliderect(feet):
                self.coins += 1
                coin.removed = True
        self.dropped_coins = [coin for coin in self.dropped_coins if not coin.removed]

        self.player_marker.update(dt, self.player_hidden())

        # The game over screen appears once the soldier's death animation has played.
        if self.player.death_finished:
            self.scene = GAME_OVER

    def player_hidden(self):
        """True if at least MARKER_COVER_FRACTION of the soldier is covered by decor or towers
        drawn in front of him (later in the level's depth order: decor below his feet, towers
        at or below)."""
        view = self.level_view
        occluders = [(sprite, position) for base_y, sprite, position in view.decor if base_y > self.player.base_y]
        for tower in self.towers:
            if tower.base_y >= self.player.base_y:
                occluders += tower.images(view)
        frame, topleft = self.player.screen_image(view)
        return covered_fraction(frame, topleft, occluders) >= MARKER_COVER_FRACTION

    def run(self):
        dt = 0.0
        while self.running:
            for event in pygame.event.get():
                self.handle_event(event)

            if self.scene == LEVEL:
                self.update_level(dt)
            elif not self.in_gameplay():
                for layer in self.layers:
                    layer.update(dt)

            self.draw()
            pygame.display.flip()
            dt = self.clock.tick(FPS) / 1000

        pygame.quit()


if __name__ == "__main__":
    Game().run()
