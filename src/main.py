"""Bastion - a tower defense game built with Python and Pygame.

Entry point of the game: opens the game window locked to 60 FPS and shows
the main menu and the options screen.
"""

import math
import os
import random

import pygame

from enemy import EnemySpawner, enrage_level, load_enemy_sheets
from coin import Coin, CoinSprites, coin_drop_chance
from food import FOOD_HEAL, FoodSprites
from marker import MARKER_COVER_FRACTION, EnemyArrow, HiddenOutline, PlayerMarker, covered_fraction, hidden_outline
from level import LEVELS, TILE_SIZE, LevelView, path_to_map_pixels
from hud import ENRAGE_BLINK_TIME, CoinCounter, EnrageText, HealthBar, TowerBar, TownHealthBar
from building import BUILDING_TYPES, BuildingSprite, EatPrompt, FloatingFood, reachable_tiles
from orc import Orc, OrcSpawner
from player import PLAYER_MAX_HEALTH, Player
from music import BATTLE_FADE_IN, MusicPlayer
import sound
from sound import CoinSound, load_combat_sounds, load_ui_sounds
from tower import (
    BUILD_TIMER_HEIGHT,
    DEMOLISH_HOVER_OVERLAY,
    DEMOLISH_OVERLAY,
    TOWER_TYPES,
    BuildTimer,
    GridOverlay,
    PlacementPreview,
    Rubble,
    TowerHealthBar,
    TowerSprite,
    buildable_cells,
    can_place,
    footprint_under_mouse,
)
from settings import load_settings, save_settings
from upgrade import LevelBadge, LevelUpSign, UpgradePrompt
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

BUTTON_LABELS = ("Singleplayer", "Options", "Cheats", "Exit")
PAUSE_BUTTON_LABELS = ("Resume", "Options", "Exit")
GAME_OVER_BUTTON_LABELS = ("Retry", "Exit")
# Exit on the main menu or the pause menu asks first, so a stray click doesn't quit.
CONFIRM_QUIT_BUTTON_LABELS = ("Exit to desktop", "Back")  # after Exit on the main menu
CONFIRM_LEAVE_BUTTON_LABELS = ("Exit to main menu", "Back")  # after Exit on the pause menu
CONFIRM_EXIT_TITLE = "ARE YOU SURE?"
# The town: every enemy that reaches the end of the path takes TOWN_DAMAGE of its health; at 0
# the game is over.
TOWN_MAX_HEALTH = 100
TOWN_DAMAGE = 10
STARTING_COINS = 20  # two ballistas (or a ballista and a windmill or food table) right away

# Options screen rows: (settings key, label shown on screen).
OPTION_ROWS = (
    ("fullscreen", "Display"),
    ("show_fps", "Show FPS"),
    ("music_volume", "Music Volume"),
)
# Cheats screen rows (only reachable from the main menu): (key in Game.cheats, label).
# Cheats are on for the rest of the session (they are not saved in settings.json).
CHEAT_ROWS = (
    ("infinite_money", "Infinite Money"),
    ("one_shot_kill", "One Shot Kill"),
    ("instant_build", "Instant Build"),
)
# Controls screen (from the Options screen): (name, key, description shown when hovering the name).
CONTROL_ROWS = (
    ("Move", "W A S D", "Walks the soldier around the map."),
    ("Zoom out", "Hold Space", "Shows the whole map while held, and the soldier stands still."),
    ("Build mode", "B", "Opens build mode to place towers and buildings on the grid."),
    ("Select tower", "1 - 9", "Picks that tower bar slot and opens build mode with it."),
    ("Place / demolish", "Left click", "Places the selected tower, or in demolish mode removes the tower clicked."),
    ("Demolish mode", "X", "Opens demolish mode, where towers can be removed for a full refund."),
    ("Interact", "E", "Eats from a nearby food table or levels up a nearby ready tower."),
    ("Leave mode", "Right click / Esc", "Leaves build or demolish mode."),
    ("Pause", "Esc", "Pauses the game."),
)
CONTROLS_TITLE = "CONTROLS"
TOOLTIP_BACKGROUND = (0, 0, 0, 170)  # translucent box behind a control's description
TOOLTIP_PADDING = 0.3  # box padding, in tooltip font heights
TOOLTIP_CURSOR_OFFSET = 0.8  # tooltip distance below and right of the cursor, in tooltip font heights
INFINITE_MONEY_TEXT = "INF"  # shown by the coin counter while Infinite Money is on
# Every value an option can show; used to size the space between the arrows.
OPTION_VALUE_SAMPLES = ("Fullscreen", "Windowed", "On", "Off", "100%")
VOLUME_STEP = 1

FPS_COUNTER_MARGIN = 10
# Towers' shot sounds overlap, so several towers firing sound like a volley. Towers often fire in
# the same frame: a shot within TOWER_SHOT_SOUND_GAP (seconds of play) of the last one of its type
# is delayed to a random TOWER_SHOT_STAGGER after it, so they are heard one after another. At
# most TOWER_SHOT_MAX_OVERLAP shots of a type start within TOWER_SHOT_OVERLAP_WINDOW; more are
# dropped, so a big group doesn't pile up. Towers off screen are quieter (sound.distance_volume).
TOWER_SHOT_SOUND_GAP = 0.05
TOWER_SHOT_STAGGER = (0.05, 0.12)
TOWER_SHOT_MAX_OVERLAP = 3
TOWER_SHOT_OVERLAP_WINDOW = 0.6
QUIT_SOUND_WAIT = 400  # ms the game waits at most for the Exit to desktop click before closing

MAIN_MENU = "main_menu"
OPTIONS = "options"
CHEATS = "cheats"
CONTROLS = "controls"  # the list of controls, opened from the Options screen
CONFIRM_EXIT = "confirm_exit"  # "Are you sure?" after Exit on the main menu or the pause menu
LEVEL = "level"
PAUSED = "paused"
PLACING = "placing"  # the game is frozen while the player places a bought tower
DEMOLISHING = "demolishing"  # the game is frozen while the player removes towers (X) for a refund
MODE_TITLES = {PLACING: "BUILD MODE", DEMOLISHING: "DEMOLISH MODE"}  # shown at the top of the screen
GAME_OVER = "game_over"  # the player's or the town's health ran out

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


def create_options_layout(screen_rect, font, option_rows=OPTION_ROWS, buttons=()):
    """Return (option rows, back button rect, button rects) for the options screen (or, with
    `option_rows` = CHEAT_ROWS, the cheats screen).

    Labels form a left column and the "< value >" controls a right column; the
    whole block is centered on the screen. Each of `buttons` (labels; the options screen has
    Controls) is centred in its own slot below the rows, as {label: rect}, and Back is
    centred below them.
    """
    top, slot_height, spacing = menu_slot_geometry(screen_rect, len(option_rows) + len(buttons) + 1)

    label_width = max(font.size(label)[0] for _, label in option_rows)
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
    for index, (key, label) in enumerate(option_rows):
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

    button_rects = {}
    for index, label in enumerate((*buttons, "Back"), start=len(option_rows)):
        rect = pygame.Rect((0, 0), font.size(label))
        rect.center = (screen_rect.centerx, top + index * (slot_height + spacing) + slot_height // 2)
        button_rects[label] = rect
    back_rect = button_rects.pop("Back")
    return rows, back_rect, button_rects


class ControlRow:
    """Screen positions of one control on the Controls screen."""

    def __init__(self, name, key, description, name_rect, colon_center, key_rect):
        self.name = name
        self.key = key
        self.description = description
        self.name_rect = name_rect  # hovering it shows the description
        self.colon_center = colon_center
        self.key_rect = key_rect


def create_controls_layout(screen_rect, font, title_font):
    """Return (title center, control rows, back button rect) for the Controls screen.

    Names are right-aligned to the left of the screen centre, the ":" is at the centre and
    the keys are left-aligned to its right, so the rows line up. The rows use the smaller
    `font` so all of them fit on a 4:3 screen; the title and Back use `title_font`.
    """
    height = screen_rect.height
    title_center = (screen_rect.centerx, height // 10)
    row_height = round(font.get_height() * 1.35)
    gap = font.size(" ")[0]
    colon_width = font.size(":")[0]
    block_height = len(CONTROL_ROWS) * row_height
    top = height // 2 - block_height // 2
    rows = []
    for index, (name, key, description) in enumerate(CONTROL_ROWS):
        center_y = top + index * row_height + row_height // 2
        name_rect = pygame.Rect((0, 0), font.size(name))
        name_rect.midright = (screen_rect.centerx - colon_width // 2 - gap, center_y)
        key_rect = pygame.Rect((0, 0), font.size(key))
        key_rect.midleft = (screen_rect.centerx + colon_width // 2 + gap, center_y)
        rows.append(ControlRow(name, key, description, name_rect, (screen_rect.centerx, center_y), key_rect))
    back_rect = pygame.Rect((0, 0), title_font.size("Back"))
    back_rect.center = (screen_rect.centerx, height - height // 10)
    return title_center, rows, back_rect


def option_value_text(key, settings):
    """Return the text shown between the arrows for an option."""
    if key == "fullscreen":
        return "Fullscreen" if settings["fullscreen"] else "Windowed"
    if isinstance(settings[key], bool):  # Show FPS and the cheats
        return "On" if settings[key] else "Off"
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


def draw_options(screen, font, rows, back_rect, settings, buttons=None):
    """Draw the option rows, any extra buttons ({label: rect}) and the Back button."""
    for row in rows:
        blit_text_centered(screen, font, row.label, row.label_rect.center)
        blit_text_centered(screen, font, "<", row.left_arrow.center)
        blit_text_centered(screen, font, option_value_text(row.key, settings), row.value_center)
        blit_text_centered(screen, font, ">", row.right_arrow.center)
    for label, rect in (buttons or {}).items():
        blit_text_centered(screen, font, label, rect.center)
    blit_text_centered(screen, font, "Back", back_rect.center)


def draw_tooltip(screen, font, text, mouse):
    """Draw `text` on a translucent box just below and right of the mouse, kept on screen."""
    text_surface = render_outlined_text(font, text, BUTTON_TEXT_COLOR)
    padding = round(font.get_height() * TOOLTIP_PADDING)
    offset = round(font.get_height() * TOOLTIP_CURSOR_OFFSET)
    box = text_surface.get_rect().inflate(2 * padding, 2 * padding)
    box.topleft = (mouse[0] + offset, mouse[1] + offset)
    box.clamp_ip(screen.get_rect())
    background = pygame.Surface(box.size, pygame.SRCALPHA)
    background.fill(TOOLTIP_BACKGROUND)
    screen.blit(background, box)
    screen.blit(text_surface, text_surface.get_rect(center=box.center))


def draw_controls(screen, title_font, font, tooltip_font, layout, mouse):
    """Draw the Controls screen; hovering a control's name shows its description."""
    title_center, rows, back_rect = layout
    blit_text_centered(screen, title_font, CONTROLS_TITLE, title_center)
    for row in rows:
        screen.blit(render_outlined_text(font, row.name, BUTTON_TEXT_COLOR), row.name_rect)
        blit_text_centered(screen, font, ":", row.colon_center)
        screen.blit(render_outlined_text(font, row.key, BUTTON_TEXT_COLOR), row.key_rect)
    blit_text_centered(screen, title_font, "Back", back_rect.center)
    for row in rows:
        if row.name_rect.collidepoint(mouse):
            draw_tooltip(screen, tooltip_font, row.description, mouse)
            break


def draw_fps_counter(screen, font, fps, top=FPS_COUNTER_MARGIN):
    """Draw the FPS counter at the right edge of the screen, `top` pixels down."""
    surface = render_outlined_text(font, str(round(fps)), BUTTON_TEXT_COLOR)
    screen.blit(surface, surface.get_rect(topright=(screen.get_width() - FPS_COUNTER_MARGIN, top)))


ZOOM_TIME = 0.4  # seconds to zoom between the close-up camera and the whole map
# HUD parts fade out while the grid cell being built on or demolished is under them (so the
# tiles there can be seen and clicked) and fade back in once it has moved away.
HUD_FADE_TIME = 0.2  # seconds for a full fade out or in
HUD_REFERENCE_ROWS = 18  # the HUD is sized as if the map were this many tiles tall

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
        self.confirm_return_scene = MAIN_MENU  # the menu whose Exit opened CONFIRM_EXIT
        # Index into LEVELS of the level being played.
        self.current_level = 0
        self.player = None
        self.enemy_sheets = {}
        self.enemies = []
        self.projectiles = []
        self.spawner = None
        self.towers = []
        self.coins = 0
        self.play_time = 0.0  # seconds played, for the enemies' enrage level (reset in start_level)
        self.enrage_level = 0
        self.enrage_blink = 0.0  # seconds left of the enrage text's blinking
        self.placing_tower = None  # tower type being placed, in the PLACING scene
        # 1 = shown, 0 = faded out: the tower bar, the health bar with the coin counter, and
        # the mode title (see update_hud_fade).
        self.hud_opacity = {"tower_bar": 1.0, "status": 1.0, "title": 1.0, "enrage": 1.0}
        self.town_health = TOWN_MAX_HEALTH
        self.grid_overlay = None  # lines around the buildable cells, shown while placing
        self.food_sprites = None
        self.cheats = {key: False for key, _ in CHEAT_ROWS}  # set on the main menu's Cheats screen
        self.dropped_coins = []
        self.coin_sprites = None
        # 0 = close-up camera, 1 = whole map. It eases toward 1 while Space is held (the soldier
        # then holds still) or a tower is being placed, and back to 0 otherwise.
        self.zoom = 0.0
        self.zoom_buffer = None  # the overview drawn off screen, scaled up for in-between zooms
        self.rng = random.Random()
        self.music = MusicPlayer(self.rng, self.apply_music_volume)  # battle playlist and game over song
        self.coin_sound = CoinSound(self.rng)  # one of the coin sounds on pickup, never overlapping
        load_combat_sounds(self.rng)  # sword and bow sounds, played by the player, enemies and arrows
        # Tower images are loaded once; they only need rescaling when the window changes.
        self.tower_sprites = None
        self.running = True
        self.ui_sounds = load_ui_sounds()
        self.apply_display_mode()
        self.play_menu_music()

    def play_menu_music(self):
        """Loop the main menu music at the saved volume (skipped if there is no audio device)."""
        self.music.stop()  # the battle / game over music no longer picks the next song
        if not pygame.mixer.get_init():
            return
        pygame.mixer.music.load(MAIN_MENU_MUSIC)
        self.apply_music_volume()
        pygame.mixer.music.play(loops=-1)

    def play_ui_sound(self, name):
        """Play a UI sound: "select" (a menu option pressed) or "cancel" (Back, or Esc going back)."""
        ui_sound = self.ui_sounds.get(name)  # not `sound`, the module
        if ui_sound:
            ui_sound.play()

    def update_music(self):
        """Pause the song on the pause screen and the menus opened from it (options, controls,
        the exit question), resume it when play goes on, and let the playlist move on."""
        self.music.set_paused(self.in_gameplay() and self.scene not in (LEVEL, PLACING, DEMOLISHING, GAME_OVER))
        self.music.update()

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
        self.tooltip_font = pygame.font.Font(MAIN_MENU_FONT, screen_rect.height // 32)
        self.menu_buttons = create_menu_buttons(screen_rect, self.button_font)
        self.pause_buttons = create_menu_buttons(screen_rect, self.button_font, PAUSE_BUTTON_LABELS)
        self.game_over_buttons = create_menu_buttons(screen_rect, self.button_font, GAME_OVER_BUTTON_LABELS)
        self.confirm_title_font = pygame.font.Font(MAIN_MENU_FONT, screen_rect.height // 10)  # smaller than title_font
        self.confirm_quit_buttons = create_menu_buttons(screen_rect, self.button_font, CONFIRM_QUIT_BUTTON_LABELS)
        self.confirm_leave_buttons = create_menu_buttons(screen_rect, self.button_font, CONFIRM_LEAVE_BUTTON_LABELS)
        self.option_rows, self.back_rect, self.option_buttons = create_options_layout(
            screen_rect, self.button_font, buttons=("Controls",)
        )
        self.cheat_rows, self.cheats_back_rect, _ = create_options_layout(screen_rect, self.button_font, CHEAT_ROWS)
        self.controls_layout = create_controls_layout(screen_rect, self.fps_font, self.button_font)
        self.build_current_level()
        self.pause_overlay = pygame.Surface(screen_rect.size, pygame.SRCALPHA)
        self.pause_overlay.fill(PAUSE_OVERLAY_COLOR)

    def build_current_level(self):
        """Draw the current level's map, sized to the window: the close-up view that follows the
        soldier and the zoomed-out view of the whole map (shown while Space is held)."""
        level = LEVELS[self.current_level]
        args = (level["map"], level["decor"], self.screen.get_size(), level.get("ponds", ()))
        self.close_view = LevelView(*args)
        self.overview = LevelView(*args, view_rows=len(level["map"]))
        if self.food_sprites is None:
            self.food_sprites = FoodSprites()
        if self.tower_sprites is None:
            # Towers, then non-combat buildings: one tower bar slot each.
            self.tower_sprites = {name: TowerSprite(tower_type) for name, tower_type in TOWER_TYPES.items()}
            self.tower_sprites.update(
                {
                    name: BuildingSprite(name, building_type, self.food_sprites)
                    for name, building_type in BUILDING_TYPES.items()
                }
            )
        if self.coin_sprites is None:
            self.coin_sprites = CoinSprites()
        self.use_view(self.overview if self.zoom > 0 else self.close_view)
        # Countdown font above construction sites, one per view so it scales with the map.
        self.build_timer_fonts = {
            view.scale: pygame.font.Font(MAIN_MENU_FONT, round(BUILD_TIMER_HEIGHT * view.scale))
            for view in (self.close_view, self.overview)
        }
        costs = {name: sprite.tower_type["cost"] for name, sprite in self.tower_sprites.items()}
        # The HUD keeps the size it had with the old 18-row map, whatever the map's own scale.
        hud_scale = self.screen.get_height() / (HUD_REFERENCE_ROWS * TILE_SIZE)
        self.tower_bar = TowerBar(self.screen.get_rect(), MAIN_MENU_FONT, self.tower_sprites, costs, hud_scale)
        self.health_bar = HealthBar(self.screen.get_rect(), hud_scale)
        # The town's bar under the soldier's, and the coins under the town's castle.
        self.town_health_bar = TownHealthBar(self.health_bar, hud_scale)
        self.coin_counter = CoinCounter(self.town_health_bar, self.fps_font, hud_scale)
        self.enrage_text = EnrageText(self.screen.get_rect(), self.fps_font)

    def use_view(self, view):
        """Draw the level through `view`, scaling every sprite to it (cached per scale)."""
        self.level_view = view
        scale = view.scale
        if self.player:
            self.player.set_scale(scale)
            self.player_marker.set_scale(scale)
            self.enemy_arrow.set_scale(scale)
            view.follow(self.player.x, self.player.y)
        for sheet in self.enemy_sheets.values():
            sheet.set_scale(scale)
        for sprite in self.tower_sprites.values():
            sprite.set_scale(scale)
            if hasattr(sprite, "rubble"):  # attack towers: the rubble they leave when destroyed
                sprite.rubble.set_scale(scale)
        self.food_sprites.set_scale(scale)
        self.coin_sprites.set_scale(scale)

    def space_held(self):
        return bool(pygame.key.get_pressed()[pygame.K_SPACE])

    def hud_cover_rect(self):
        """The screen rect of the grid cell being worked on: the cell under the mouse while a
        tower is selected in build mode, or in demolish mode; None otherwise."""
        if not (self.scene == PLACING and self.placing_tower) and self.scene != DEMOLISHING:
            return None
        footprint = footprint_under_mouse(self.level_view, pygame.mouse.get_pos())
        left, top = self.level_view.to_screen(footprint.left, footprint.top)
        right, bottom = self.level_view.to_screen(footprint.right, footprint.bottom)
        return pygame.Rect(left, top, right - left, bottom - top)

    def hud_rects(self):
        """Screen areas of the HUD parts that fade: name -> rect (None if not shown)."""
        coins = INFINITE_MONEY_TEXT if self.cheats["infinite_money"] else self.coins
        title = self.mode_title()
        return {
            "tower_bar": self.tower_bar.rect,
            # The soldier's bar, the town's bar under it and the coins fade together.
            "status": self.health_bar.rect.union(self.town_health_bar.rect).union(self.coin_counter.rect(coins)),
            "title": title[1] if title else None,
            "enrage": self.enrage_text.rect(self.enrage_level),
        }

    def hud_covered(self, name):
        """True while the cell being worked on is under that HUD part. The tower bar is the
        exception: it never fades in build mode and is hidden for the whole of demolish mode."""
        if name == "tower_bar":
            return self.scene == DEMOLISHING
        cover = self.hud_cover_rect()
        if cover is None:
            return False
        rect = self.hud_rects()[name]
        return rect is not None and rect.colliderect(cover)

    def update_hud_fade(self, dt):
        """Fade each HUD part out while it is covered, back in otherwise."""
        step = dt / HUD_FADE_TIME
        for name, opacity in self.hud_opacity.items():
            if self.hud_covered(name):
                self.hud_opacity[name] = max(0.0, opacity - step)
            else:
                self.hud_opacity[name] = min(1.0, opacity + step)

    def mode_title(self):
        """The build / demolish mode title and where it is drawn, or None."""
        if self.scene not in MODE_TITLES:
            return None
        title = render_outlined_text(self.button_font, MODE_TITLES[self.scene], BUTTON_TEXT_COLOR)
        return title, title.get_rect(midtop=(self.screen.get_width() // 2, self.screen.get_height() // 40))

    def draw_faded(self, opacity, area, draw):
        """Call draw(surface) for HUD drawn inside `area`, at `opacity` (0-1)."""
        if opacity <= 0:
            return
        if opacity >= 1:
            draw(self.screen)
            return
        # Drawn on its own surface first, so overlapping parts don't show through each other.
        layer = pygame.Surface(area.bottomright, pygame.SRCALPHA)
        draw(layer)
        part = layer.subsurface(area).copy()
        part.set_alpha(round(255 * opacity))
        self.screen.blit(part, area)

    def update_zoom(self, dt):
        """Move the zoom toward the whole map while Space is held or a tower is being placed,
        and back to the close-up otherwise. The game uses the overview whenever it isn't fully
        zoomed in (in-between zooms are drawn by scaling the overview, see draw_level)."""
        target = 1.0 if self.space_held() or self.scene in (PLACING, DEMOLISHING) else 0.0
        step = dt / ZOOM_TIME
        if self.zoom < target:
            self.zoom = min(target, self.zoom + step)
        elif self.zoom > target:
            self.zoom = max(target, self.zoom - step)
        view = self.overview if self.zoom > 0 else self.close_view
        if view is not self.level_view:
            self.use_view(view)

    def visible_map_rect(self):
        """Map area on screen: the close view's area blended toward the whole map by the eased zoom."""
        t = self.zoom * self.zoom * (3 - 2 * self.zoom)  # smoothstep: starts and ends gently
        close = self.close_view
        close_rect = (*close.camera, close.screen_rect.width / close.scale, close.screen_rect.height / close.scale)
        far = self.overview
        far_rect = (*far.camera, far.screen_rect.width / far.scale, far.screen_rect.height / far.scale)
        return [a + (b - a) * t for a, b in zip(close_rect, far_rect)]

    def start_level(self, index):
        """Load a level and start playing it, with the soldier in the middle of the map."""
        self.current_level = index
        self.town_health = TOWN_MAX_HEALTH
        self.player = None
        self.zoom = 0.0
        self.build_current_level()
        self.player = Player(self.level_view.map_rect.center)
        self.player.set_scale(self.level_view.scale)
        self.player_marker = PlayerMarker(self.player)
        self.player_marker.set_scale(self.level_view.scale)
        self.enemy_arrow = EnemyArrow()
        self.enemy_arrow.set_scale(self.level_view.scale)
        self.level_view.follow(self.player.x, self.player.y)

        self.enemy_sheets = load_enemy_sheets()
        for sheet in self.enemy_sheets.values():
            sheet.set_scale(self.level_view.scale)
        self.enemies = []
        self.projectiles = []
        self.towers = []
        self.coins = STARTING_COINS
        self.play_time = 0.0
        self.tower_shot_sound_times = {}  # shot sound name -> play_times its recent shots start at
        self.pending_tower_shots = []  # (play_time, name, position) of staggered shots still to play
        self.enrage_level = 0
        self.enrage_blink = 0.0
        self.placing_tower = None
        self.dropped_coins = []
        paths = [path_to_map_pixels(path) for path in LEVELS[index]["paths"]]
        self.spawner = EnemySpawner(self.enemy_sheets, paths)
        self.orc_spawner = OrcSpawner(self.enemy_sheets["orc"], self.rng)  # raids on food tables and windmills
        self.scene = LEVEL
        self.music.start_battle(BATTLE_FADE_IN)  # a random battle song fading in (also replaces Lost Shrine on Retry)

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
        elif self.scene == CHEATS:
            self.handle_cheats_event(event)
        elif self.scene == CONTROLS:
            self.handle_controls_event(event)
        elif self.scene == CONFIRM_EXIT:
            self.handle_confirm_exit_event(event)
        elif self.scene == LEVEL:
            self.handle_level_event(event)
        elif self.scene == PAUSED:
            self.handle_pause_event(event)
        elif self.scene == PLACING:
            self.handle_placing_event(event)
        elif self.scene == DEMOLISHING:
            self.handle_demolish_event(event)
        elif self.scene == GAME_OVER:
            self.handle_game_over_event(event)

    def in_gameplay(self):
        """True while the level is shown: playing, paused, or in options (or its controls)
        opened from pause."""
        return self.scene in (LEVEL, PAUSED, PLACING, DEMOLISHING, GAME_OVER) or (
            self.scene in (OPTIONS, CONTROLS) and self.options_return_scene == PAUSED
        ) or (self.scene == CONFIRM_EXIT and self.confirm_return_scene == PAUSED)

    def handle_main_menu_event(self, event):
        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            for label, rect in self.menu_buttons:
                if rect.collidepoint(event.pos):
                    self.play_ui_sound("select")
                    if label == "Singleplayer":
                        # Singleplayer starts on a random one of the level layouts.
                        self.start_level(random.randrange(len(LEVELS)))
                    elif label == "Options":
                        self.options_return_scene = MAIN_MENU
                        self.scene = OPTIONS
                    elif label == "Cheats":
                        self.scene = CHEATS
                    elif label == "Exit":
                        self.confirm_return_scene = MAIN_MENU
                        self.scene = CONFIRM_EXIT
                    return

    def handle_cheats_event(self, event):
        """Either arrow turns a cheat on or off; Back or Esc return to the main menu."""
        if event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
            self.play_ui_sound("cancel")
            self.scene = MAIN_MENU
        elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            if self.cheats_back_rect.collidepoint(event.pos):
                self.play_ui_sound("cancel")
                self.scene = MAIN_MENU
                return
            for row in self.cheat_rows:
                if row.left_arrow.collidepoint(event.pos) or row.right_arrow.collidepoint(event.pos):
                    self.play_ui_sound("select")
                    self.cheats[row.key] = not self.cheats[row.key]
                    return

    def handle_options_event(self, event):
        if event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
            # Esc works like the Back button.
            self.play_ui_sound("cancel")
            self.scene = self.options_return_scene
        elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            if self.back_rect.collidepoint(event.pos):
                self.play_ui_sound("cancel")
                self.scene = self.options_return_scene
                return
            if self.option_buttons["Controls"].collidepoint(event.pos):
                self.play_ui_sound("select")
                self.scene = CONTROLS
                return
            for row in self.option_rows:
                if row.left_arrow.collidepoint(event.pos):
                    self.play_ui_sound("select")
                    self.change_option(row.key, -1)
                    return
                if row.right_arrow.collidepoint(event.pos):
                    self.play_ui_sound("select")
                    self.change_option(row.key, 1)
                    return
        elif event.type == pygame.MOUSEWHEEL:
            mouse_pos = pygame.mouse.get_pos()
            for row in self.option_rows:
                if row.key == "music_volume" and row.row_rect.collidepoint(mouse_pos):
                    self.change_option(row.key, event.y)

    def handle_controls_event(self, event):
        """Back or Esc return to the Options screen."""
        if event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
            self.play_ui_sound("cancel")
            self.scene = OPTIONS
        elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            if self.controls_layout[2].collidepoint(event.pos):
                self.play_ui_sound("cancel")
                self.scene = OPTIONS

    def handle_level_event(self, event):
        if event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
            self.scene = PAUSED
        elif event.type == pygame.KEYDOWN and event.key == pygame.K_x:
            self.scene = DEMOLISHING
        elif event.type == pygame.KEYDOWN and event.key == pygame.K_b:
            self.enter_build_mode()
        elif event.type == pygame.KEYDOWN and event.key == pygame.K_e:
            target = self.e_target()
            if target is None:
                pass
            elif target.ready_to_level:
                target.level_up()
                sound.play_combat_sound("level_up")
            else:
                self.player.heal(FOOD_HEAL)
                target.eat()
                sound.play_combat_sound("eat")
        elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            name = self.tower_bar.slot_at(event.pos)
            if self.can_afford(name):
                self.enter_build_mode(name)
        elif self.can_afford(self.number_key_tower(event)):
            self.enter_build_mode(self.number_key_tower(event))  # like clicking that slot

    def table_in_reach(self):
        """The food table with food that the soldier is standing next to (the nearest), or None."""
        if self.player.dead:
            return None
        feet = self.player.feet_rect(self.player.x, self.player.y)
        tables = [tower for tower in self.towers if getattr(tower, "food", None) and tower.in_reach(feet)]
        return min(
            tables,
            key=lambda table: math.dist(table.footprint.center, (self.player.x, self.player.y)),
            default=None,
        )

    def upgradable_in_reach(self):
        """The tower ready to level up that the soldier is standing next to (the nearest), or None."""
        if self.player.dead:
            return None
        feet = self.player.feet_rect(self.player.x, self.player.y)
        towers = [tower for tower in self.towers if tower.ready_to_level and tower.in_reach(feet)]
        return min(
            towers,
            key=lambda tower: math.dist(tower.footprint.center, (self.player.x, self.player.y)),
            default=None,
        )

    def e_target(self):
        """What E acts on: the nearer of the table with food and the tower ready to level up
        that the soldier is standing next to, or None."""
        candidates = [thing for thing in (self.table_in_reach(), self.upgradable_in_reach()) if thing]
        return min(
            candidates,
            key=lambda thing: math.dist(thing.footprint.center, (self.player.x, self.player.y)),
            default=None,
        )

    def number_key_tower(self, event):
        """The tower type picked by a number key (1 = the left-most slot of the tower bar, on
        the top row or the keypad), or None."""
        if event.type != pygame.KEYDOWN:
            return None
        for first in (pygame.K_1, pygame.K_KP1):
            index = event.key - first
            if 0 <= index < 9:
                names = list(self.tower_sprites)
                return names[index] if index < len(names) else None
        return None

    def can_afford(self, name):
        if name is None:
            return False
        return self.cheats["infinite_money"] or self.coins >= self.tower_sprites[name].tower_type["cost"]

    def enter_build_mode(self, name=None):
        """Enter build mode (B, or a tower slot), with tower type `name` selected if given.
        Build mode can be entered without coins; a tower is then picked from the tower bar."""
        self.placing_tower = name
        self.grid_overlay = GridOverlay(buildable_cells(self.level_view, self.towers))
        self.scene = PLACING

    def leave_build_mode(self, scene):
        self.placing_tower = None
        self.grid_overlay = None
        self.scene = scene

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
        """Build mode: a tower slot selects that tower (if affordable); left click on a valid spot
        places the selected tower, pays for it and stays in build mode. B, Esc or right click go
        back to the game; X switches to demolish mode."""
        if (event.type == pygame.KEYDOWN and event.key in (pygame.K_b, pygame.K_ESCAPE)) or (
            event.type == pygame.MOUSEBUTTONDOWN and event.button == 3
        ):
            self.leave_build_mode(LEVEL)
        elif event.type == pygame.KEYDOWN and event.key == pygame.K_x:
            self.leave_build_mode(DEMOLISHING)
        elif self.number_key_tower(event):
            if self.can_afford(self.number_key_tower(event)):
                self.placing_tower = self.number_key_tower(event)  # like clicking that slot
        elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            name = self.tower_bar.slot_at(event.pos)
            if name:
                if self.can_afford(name):
                    self.placing_tower = name
            elif self.placing_tower and self.zoom == 1:
                # Clicks wait until the zoom-out has finished, so the cell isn't moving under the cursor.
                footprint, valid = self.placement_footprint()
                if valid:
                    sprite = self.tower_sprites[self.placing_tower]
                    tower = sprite.create(footprint)
                    if self.cheats["instant_build"]:
                        tower.build_time_left = 0  # no construction phase
                    self.towers.append(tower)
                    if not self.cheats["infinite_money"]:
                        self.coins -= sprite.tower_type["cost"]
                    self.grid_overlay = GridOverlay(buildable_cells(self.level_view, self.towers))
                    if not self.can_afford(self.placing_tower):
                        self.placing_tower = None

    def tower_under_mouse(self):
        """The tower under the mouse cursor (the front one if two overlap), or None."""
        mouse = pygame.mouse.get_pos()
        towers = [tower for tower in self.towers if tower.is_under(self.level_view, mouse)]
        return max(towers, key=lambda tower: tower.base_y, default=None)

    def handle_demolish_event(self, event):
        """Left click on a tower demolishes it and refunds its cost; X, Esc or right click leave."""
        leave = (event.type == pygame.KEYDOWN and event.key in (pygame.K_x, pygame.K_ESCAPE)) or (
            event.type == pygame.MOUSEBUTTONDOWN and event.button == 3
        )
        if leave:
            self.scene = LEVEL
        elif event.type == pygame.KEYDOWN and event.key == pygame.K_b:
            self.enter_build_mode()
        elif self.can_afford(self.number_key_tower(event)):
            self.enter_build_mode(self.number_key_tower(event))
        elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1 and self.zoom == 1:
            # Clicks wait until the zoom-out has finished, as when placing.
            tower = self.tower_under_mouse()
            if tower:
                # Rubble costs 0, so clearing it is free.
                self.towers.remove(tower)
                tower.removed = True  # arrows still flying at it vanish
                self.coins += tower.tower_type["cost"]

    def handle_pause_event(self, event):
        if event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
            self.play_ui_sound("cancel")  # Esc goes back to the game
            self.scene = LEVEL
        elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            for label, rect in self.pause_buttons:
                if rect.collidepoint(event.pos):
                    self.play_ui_sound("select")
                    if label == "Resume":
                        self.scene = LEVEL
                    elif label == "Options":
                        self.options_return_scene = PAUSED
                        self.scene = OPTIONS
                    elif label == "Exit":
                        self.confirm_return_scene = PAUSED
                        self.scene = CONFIRM_EXIT
                    return

    def confirm_exit_buttons(self):
        """Exit to desktop / Back after the main menu's Exit, Exit to main menu / Back after the pause menu's."""
        return self.confirm_leave_buttons if self.confirm_return_scene == PAUSED else self.confirm_quit_buttons

    def handle_confirm_exit_event(self, event):
        """Exit to desktop quits, Exit to main menu leaves the level; Back or Esc return to the menu
        it came from."""
        if event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
            self.play_ui_sound("cancel")
            self.scene = self.confirm_return_scene
        elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            for label, rect in self.confirm_exit_buttons():
                if rect.collidepoint(event.pos):
                    self.play_ui_sound("cancel" if label == "Back" else "select")
                    if label == "Back":
                        self.scene = self.confirm_return_scene
                    elif label == "Exit to main menu":
                        self.scene = MAIN_MENU
                        self.play_menu_music()
                    elif label == "Exit to desktop":
                        self.running = False
                    return

    def handle_game_over_event(self, event):
        """Retry restarts the same level layout; Exit returns to the main menu."""
        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            for label, rect in self.game_over_buttons:
                if rect.collidepoint(event.pos):
                    self.play_ui_sound("select")
                    if label == "Retry":
                        self.start_level(self.current_level)
                    elif label == "Exit":
                        self.scene = MAIN_MENU
                        self.play_menu_music()
                    return

    def draw_level(self, target):
        """Draw the level (not the HUD) through the current view onto `target`."""
        target.fill(LEVEL_BACKGROUND_COLOR)
        actors = [self.player, *self.enemies, *self.towers, *self.dropped_coins]
        ground_overlays = []
        if self.scene == PLACING:
            if self.placing_tower:
                footprint, valid = self.placement_footprint()
                actors.append(PlacementPreview(self.tower_sprites[self.placing_tower], footprint, valid))
            ground_overlays.append(self.grid_overlay)
        hovered = self.tower_under_mouse() if self.scene == DEMOLISHING else None
        for tower in self.towers:
            if self.scene != DEMOLISHING:
                tower.overlay = None
            else:
                tower.overlay = DEMOLISH_HOVER_OVERLAY if tower is hovered else DEMOLISH_OVERLAY
        # What E acts on gets the flashing E key: the food table the soldier can eat from (also
        # a white outline) or the tower he can level up.
        e_target = self.e_target() if self.scene == LEVEL else None
        for tower in self.towers:
            tower.highlighted = tower is e_target
            # Towers ready to level up: a blinking white border and the LEVEL UP sign.
            tower.ready_glow = self.scene == LEVEL and tower.ready_to_level
        prompts = []
        if e_target is not None:
            prompts.append(UpgradePrompt(e_target) if e_target.ready_to_level else EatPrompt(e_target))
        signs = [LevelUpSign(tower) for tower in self.towers if tower.ready_glow]
        # In build mode every tower and building with levels shows its level on a badge.
        badges = [LevelBadge(tower) for tower in self.towers if self.scene == PLACING and tower.has_levels]
        font = self.build_timer_fonts[self.level_view.scale]
        timers = [BuildTimer(tower, font) for tower in self.towers if tower.countdown() is not None]
        # Floating food and the E key are drawn in front of every sprite (canopies, the soldier).
        foods = [FloatingFood(tower) for tower in self.towers if getattr(tower, "food", None)]
        health_bars = [TowerHealthBar(tower) for tower in self.towers if tower.damaged]
        overlays = [*self.projectiles, *self.hidden_tower_outlines(), *health_bars, *timers, *foods, *signs, *prompts, *badges, self.player_marker]
        self.level_view.draw(target, actors, overlays, ground_overlays)

    def draw_level_background(self, dimmed):
        if 0 < self.zoom < 1:
            # Zooming: the overview drawn off screen, the visible area cut out and scaled up.
            if self.zoom_buffer is None or self.zoom_buffer.get_size() != self.screen.get_size():
                self.zoom_buffer = pygame.Surface(self.screen.get_size())
            self.draw_level(self.zoom_buffer)
            x, y, width, height = self.visible_map_rect()
            view = self.overview
            left, top = view.to_screen(x, y)
            right, bottom = view.to_screen(x + width, y + height)
            area = pygame.Rect(left, top, right - left, bottom - top).clip(self.zoom_buffer.get_rect())
            self.screen.fill(LEVEL_BACKGROUND_COLOR)
            self.screen.blit(pygame.transform.scale(self.zoom_buffer.subsurface(area), view.screen_rect.size), view.screen_rect)
        else:
            self.draw_level(self.screen)
            self.enemy_arrow.draw(self.screen, self.level_view)
        infinite = self.cheats["infinite_money"]
        opacity, rects = self.hud_opacity, self.hud_rects()
        self.tower_bar.draw(self.screen, math.inf if infinite else self.coins, opacity["tower_bar"])

        def draw_status(surface):
            self.health_bar.draw(surface, self.player.health, PLAYER_MAX_HEALTH)
            self.town_health_bar.draw(surface, self.town_health, TOWN_MAX_HEALTH)
            self.coin_counter.draw(surface, INFINITE_MONEY_TEXT if infinite else self.coins)

        self.draw_faded(opacity["status"], rects["status"], draw_status)
        title = self.mode_title()
        if title:
            self.draw_faded(opacity["title"], title[1], lambda surface: surface.blit(*title))
        if rects["enrage"]:
            self.draw_faded(
                opacity["enrage"], rects["enrage"],
                lambda surface: self.enrage_text.draw(surface, self.enrage_level, self.enrage_blink),
            )
        if dimmed:
            self.screen.blit(self.pause_overlay, (0, 0))

    def draw(self):
        if self.in_gameplay():
            self.draw_level_background(dimmed=self.scene not in (LEVEL, PLACING, DEMOLISHING))
        else:
            for layer in self.layers:
                layer.draw(self.screen)

        if self.scene == MAIN_MENU:
            draw_menu(self.screen, self.title_font, self.button_font, "BASTION", self.menu_buttons)
        elif self.scene == PAUSED:
            draw_menu(self.screen, self.title_font, self.button_font, "PAUSED", self.pause_buttons)
        elif self.scene == GAME_OVER:
            draw_menu(self.screen, self.title_font, self.button_font, "GAME OVER", self.game_over_buttons)
        elif self.scene == CONFIRM_EXIT:
            draw_menu(
                self.screen, self.confirm_title_font, self.button_font, CONFIRM_EXIT_TITLE, self.confirm_exit_buttons()
            )
        elif self.scene == OPTIONS:
            draw_options(
                self.screen, self.button_font, self.option_rows, self.back_rect, self.settings, self.option_buttons
            )
        elif self.scene == CONTROLS:
            draw_controls(
                self.screen, self.button_font, self.fps_font, self.tooltip_font,
                self.controls_layout, pygame.mouse.get_pos(),
            )
        elif self.scene == CHEATS:
            draw_options(self.screen, self.button_font, self.cheat_rows, self.cheats_back_rect, self.cheats)

        if self.settings["show_fps"]:
            draw_fps_counter(self.screen, self.fps_font, self.clock.get_fps())

    def update_level(self, dt):
        sound.set_listener(self.level_view)  # positioned sounds are quieter off this view's screen
        self.update_zoom(dt)
        # The enrage clock only runs while playing (pausing, build and demolish mode freeze it).
        self.play_time += dt
        self.enrage_blink = max(0.0, self.enrage_blink - dt)
        level = enrage_level(self.play_time)
        if level > self.enrage_level:
            self.enrage_level = level
            self.enrage_blink = ENRAGE_BLINK_TIME
        self.spawner.update(dt, self.enemies, self.enrage_level)
        for enemy in self.enemies:
            enemy.one_shot = self.cheats["one_shot_kill"]
        self.player.update(
            dt,
            pygame.key.get_pressed(),
            self.level_view.colliders + [rect for tower in self.towers for rect in tower.colliders()],
            self.level_view.map_rect,
            self.enemies,
            self.projectiles,
            hold=self.space_held(),
        )
        for tower in self.towers:
            tower.update(dt, self.enemies, self.projectiles)
            if tower.shot_fired:
                self.play_tower_shot_sound(tower.tower_type["shot_sound"], (tower.x, tower.y))
            if getattr(tower, "coins_ready", 0):
                self.drop_windmill_coins(tower)
        self.play_pending_tower_shots()
        for projectile in self.projectiles:
            projectile.update(dt)
        # Orcs find their way around decor, the pond, towers and buildings.
        orc_blockers = self.level_view.colliders + [tower.footprint for tower in self.towers]
        self.orc_spawner.update(dt, self.enemies, self.towers, self.level_view.map_rect, orc_blockers)
        for enemy in self.enemies:
            if isinstance(enemy, Orc):
                enemy.update(dt, self.player, self.towers, self.projectiles, self.level_view.map_rect, orc_blockers)
            else:
                enemy.update(dt, self.player, self.towers, self.projectiles)
        # A tower the bow demons have shot down turns into rubble in the same grid cell.
        for index, tower in enumerate(self.towers):
            if tower.tower_type in TOWER_TYPES.values() and tower.health <= 0:
                tower.removed = True
                self.towers[index] = Rubble(tower.sprite.rubble, tower.footprint)
                sound.play_combat_sound("tower_destroy", (tower.x, tower.y))
        # A food table or windmill the orcs have hacked down disappears.
        for tower in self.towers:
            if tower.tower_type in BUILDING_TYPES.values() and tower.health <= 0:
                tower.removed = True
                sound.play_combat_sound("tower_destroy", (tower.x, tower.y))
        self.towers = [tower for tower in self.towers if not tower.removed]
        self.projectiles = [projectile for projectile in self.projectiles if not projectile.removed]
        for enemy in self.enemies:
            if enemy.died and self.rng.random() < coin_drop_chance(self.enrage_level):
                self.dropped_coins.append(Coin(self.coin_sprites, (enemy.x, enemy.y), self.level_view, self.rng))
        for enemy in self.enemies:
            # A road enemy removed without dying walked off the end of the path into the town
            # (an orc leaving the map doesn't).
            if enemy.removed and not enemy.died and enemy.reaches_town:
                self.town_health = max(0, self.town_health - TOWN_DAMAGE)
        self.enemies = [enemy for enemy in self.enemies if not enemy.removed]

        feet = self.player.feet_rect(self.player.x, self.player.y)
        for coin in self.dropped_coins:
            coin.update(dt)
            if coin.can_be_picked_up and not coin.removed and not self.player.dead and coin.rect.colliderect(feet):
                self.coins += 1
                coin.removed = True
                self.coin_sound.play()  # silent while a coin sound is still playing
        self.dropped_coins = [coin for coin in self.dropped_coins if not coin.removed]

        # The close camera keeps following while zoomed out, so zooming back in ends on him.
        self.close_view.follow(self.player.x, self.player.y)
        self.level_view.follow(self.player.x, self.player.y)
        self.enemy_arrow.update(dt, self.enemies, self.level_view)
        self.player_marker.update(dt, self.player_hidden())

        # The game over screen appears once the soldier's death animation has played, or at
        # once when the town has no health left.
        if self.player.death_finished or self.town_health <= 0:
            self.scene = GAME_OVER
            self.music.game_over()  # the battle song fades out, then Lost Shrine fades in

    def play_tower_shot_sound(self, name, position):
        """Play a tower type's shot (quieter off screen), staggered after one of its type that
        started just before, and dropped if TOWER_SHOT_MAX_OVERLAP already started in the window."""
        starts = [start for start in self.tower_shot_sound_times.get(name, ())
                  if start > self.play_time - TOWER_SHOT_OVERLAP_WINDOW]
        if len(starts) >= TOWER_SHOT_MAX_OVERLAP:
            return
        start = self.play_time
        if starts and start - max(starts) < TOWER_SHOT_SOUND_GAP:
            start = max(starts) + self.rng.uniform(*TOWER_SHOT_STAGGER)
        starts.append(start)
        self.tower_shot_sound_times[name] = starts
        if start <= self.play_time:
            sound.play_combat_sound(name, position)
        else:
            self.pending_tower_shots.append((start, name, position))

    def play_pending_tower_shots(self):
        """Play the staggered tower shots whose time has come."""
        due = [shot for shot in self.pending_tower_shots if shot[0] <= self.play_time]
        self.pending_tower_shots = [shot for shot in self.pending_tower_shots if shot[0] > self.play_time]
        for _, name, position in due:
            sound.play_combat_sound(name, position)

    def drop_windmill_coins(self, windmill):
        """Each coin a windmill has ready hops out to a free spot around it that the soldier
        can walk to (see Windmill.coin_landing)."""
        view = self.level_view
        blockers = view.colliders + [tower.footprint for tower in self.towers]
        reachable = reachable_tiles(view.map_rect, blockers, (self.player.x, self.player.y))
        for _ in range(windmill.coins_ready):
            landing = windmill.coin_landing(self.coin_sprites.size, view.map_rect, blockers, reachable, self.rng)
            self.dropped_coins.append(Coin(self.coin_sprites, windmill.entrance, view, self.rng, landing=landing))
        windmill.coins_ready = 0

    def hidden_tower_outlines(self):
        """Dashed outlines of the towers and buildings that are mostly hidden behind decor (such
        as tree canopies) or other towers drawn in front of them, drawn where they are covered."""
        view = self.level_view
        decor = [(base_y, image, view.to_screen(*position)) for base_y, image, position in view.decor_images()]
        outlines = []
        for tower in self.towers:
            # In front of it: decor at or below its base (decor wins ties), towers below it.
            occluders = [(image, position) for base_y, image, position in decor if base_y >= tower.base_y]
            for other in self.towers:
                if other.base_y > tower.base_y:
                    occluders += other.images(view)
            outline = hidden_outline(tower.images(view), occluders, view.scale)
            if outline:
                outlines.append(HiddenOutline(*outline))
        return outlines

    def player_hidden(self):
        """True if at least MARKER_COVER_FRACTION of the soldier is covered by decor or towers
        drawn in front of him (later in the level's depth order: decor and towers at or below
        his feet)."""
        view = self.level_view
        occluders = [
            (image, view.to_screen(*position)) for base_y, image, position in view.decor_images() if base_y >= self.player.base_y
        ]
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
            elif self.scene in (PLACING, DEMOLISHING):
                self.update_zoom(dt)
            if self.scene in (LEVEL, PLACING, DEMOLISHING):
                self.update_hud_fade(dt)
            elif not self.in_gameplay():
                for layer in self.layers:
                    layer.update(dt)

            self.update_music()
            self.draw()
            pygame.display.flip()
            dt = self.clock.tick(FPS) / 1000

        # Let the Exit to desktop click finish (its audible part) before the window closes.
        quit_time = pygame.time.get_ticks()
        while pygame.mixer.get_init() and pygame.mixer.get_busy() and pygame.time.get_ticks() - quit_time < QUIT_SOUND_WAIT:
            pygame.time.wait(10)
        pygame.quit()


if __name__ == "__main__":
    Game().run()
