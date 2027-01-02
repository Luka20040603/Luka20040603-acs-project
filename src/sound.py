"""Sound effects.

UI: Select plays when a menu option is pressed, Cancel when a Back option is pressed or Esc
goes back. Both are from JDSherbert's Wooden UI SFX Pack (free version), in
`assets/Music and sounds/UI`.

Coins: picking up a coin plays one of three coin sounds (`assets/Music and sounds/Coins`) on a
channel of its own, and only if that channel is free, so coins collected together never overlap.

Combat and game events: the soldier's sword and bow, enemy hits on him (`assets/Music and
sounds/Sword and bow`), the towers' shots, a tower destroyed and eating (`assets/Music and
sounds/Towers`), played through `play_combat_sound(name)` from the moment in the code where
they happen.
"""

import math
import os

import pygame

SOUNDS_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "assets", "Music and sounds")
UI_SOUND_DIR = os.path.join(SOUNDS_DIR, "UI")
UI_SOUND_FILES = {
    "select": "JDSherbert - Wooden UI SFX Pack - Confirm - 1.wav",
    "cancel": "JDSherbert - Wooden UI SFX Pack - Cancel - 1.wav",
}
UI_SOUND_VOLUME = 0.6  # a fixed level for now; there is no sound effects volume option yet


def load_ui_sounds():
    """Return {name: pygame.mixer.Sound}, or {} when there is no audio device."""
    if not pygame.mixer.get_init():
        return {}
    sounds = {}
    for name, file in UI_SOUND_FILES.items():
        sound = pygame.mixer.Sound(os.path.join(UI_SOUND_DIR, file))
        sound.set_volume(UI_SOUND_VOLUME)
        sounds[name] = sound
    return sounds


COIN_SOUND_DIR = os.path.join(SOUNDS_DIR, "Coins")
COIN_SOUND_FILES = ("coin_jingle_small.wav", "coins_gather_quick.wav", "coins_gather_small.wav")
COIN_SOUND_VOLUME = 0.5  # the files peak at full scale
COIN_CHANNEL = 0  # reserved for coin sounds, so other sounds never take it


class CoinSound:
    """Plays a random coin sound on its own channel; a pickup while one is still playing is
    silent, so several coins collected together sound like one pickup, never overlapping."""

    def __init__(self, rng):
        self.rng = rng
        self.sounds = []
        self.channel = None
        if not pygame.mixer.get_init():
            return
        for file in COIN_SOUND_FILES:
            sound = pygame.mixer.Sound(os.path.join(COIN_SOUND_DIR, file))
            sound.set_volume(COIN_SOUND_VOLUME)
            self.sounds.append(sound)
        pygame.mixer.set_reserved(COIN_CHANNEL + 1)  # Sound.play() no longer picks this channel
        self.channel = pygame.mixer.Channel(COIN_CHANNEL)

    def play(self):
        if self.channel is None or self.channel.get_busy():
            return
        self.channel.play(self.rng.choice(self.sounds))


SWORD_AND_BOW = "Sword and bow"
TOWERS = "Towers"
# Name -> files (folder in assets/Music and sounds, file); one is picked at random each time.
COMBAT_SOUNDS = {
    "sword_draw": ((SWORD_AND_BOW, "Sword Unsheath 1.wav"),),  # the soldier pulls out his sword
    "sword_impact": tuple((SWORD_AND_BOW, f"Sword Impact Hit {n}.wav") for n in (1, 2, 3)),  # sword or melee hit
    "bow_draw": ((SWORD_AND_BOW, "Bow Take Out 1.wav"),),  # the soldier pulls out his bow
    "bow_shot": ((SWORD_AND_BOW, "Bow Attack 1.wav"), (SWORD_AND_BOW, "Bow Attack 2.wav")),  # he releases an arrow
    "bow_impact": tuple((SWORD_AND_BOW, f"Bow Impact Hit {n}.wav") for n in (1, 2, 3)),  # an arrow hits
    "swipe": ((SWORD_AND_BOW, "swipe.wav"),),  # a Blood Monster swipes at the soldier
    # The towers' shots (TOWER_TYPES "shot_sound"): the ballista uses the soldier's bow shots.
    "ballista_shot": ((SWORD_AND_BOW, "Bow Attack 1.wav"), (SWORD_AND_BOW, "Bow Attack 2.wav")),
    "cannon_shot": ((TOWERS, "cannon_fire.ogg"),),
    "fireball_shot": tuple((TOWERS, f"Fireball {n}.wav") for n in (1, 2, 3)),
    "tower_destroy": ((TOWERS, "tower destroy.wav"),),  # an attack tower shot down turns to rubble
    "eat": tuple((TOWERS, f"crunch.{n}.ogg") for n in (1, 2, 3)),  # eating from a food table
    "level_up": ((TOWERS, "8_bit_chime_quick.wav"),),  # E levels up a tower or building
}
COMBAT_SOUND_VOLUME = 0.8  # the files peak at 0.3-0.6, so this is about as loud as the coins
# Other volumes, set from each file's peak. The towers' shots are quieter than the soldier's
# sounds, so his fight stays in front.
COMBAT_SOUND_VOLUMES = {
    "swipe": 0.4,  # peaks at full scale
    "ballista_shot": 0.6,
    "cannon_shot": 0.3,  # peaks at full scale
    "fireball_shot": 0.5,
    "tower_destroy": 0.6,
    "eat": 0.5,
    "level_up": 1.0,  # a quiet file: peaks at 0.14
}
MIXER_CHANNELS = 16  # enough that impacts at the same moment don't cut each other off

_combat_sounds = {}  # name -> list of Sounds, filled by load_combat_sounds
_combat_rng = None

# Distance: a sound from something off screen is quieter, as if further away. Just past the
# screen edge it plays at OFFSCREEN_EDGE_VOLUME, fading to OFFSCREEN_FAR_VOLUME at
# OFFSCREEN_FALLOFF map pixels beyond the edge (and staying there further out).
OFFSCREEN_EDGE_VOLUME = 0.6
OFFSCREEN_FAR_VOLUME = 0.15
OFFSCREEN_FALLOFF = 400  # map pixels (25 tiles)
_listener_view = None  # the LevelView the player is looking through (set every frame)


def set_listener(view):
    """The view whose screen counts as "here" for positioned sounds."""
    global _listener_view
    _listener_view = view


def distance_volume(position):
    """Volume factor for a sound made at a map position: 1 on screen, quieter off screen."""
    view = _listener_view
    if position is None or view is None:
        return 1.0
    x, y = view.to_screen(*position)
    area = view.screen_rect
    dx = max(area.left - x, 0, x - area.right)
    dy = max(area.top - y, 0, y - area.bottom)
    if dx == 0 and dy == 0:
        return 1.0
    beyond = math.hypot(dx, dy) / view.scale  # map pixels past the screen edge
    fade = min(1.0, beyond / OFFSCREEN_FALLOFF)
    return OFFSCREEN_EDGE_VOLUME + (OFFSCREEN_FAR_VOLUME - OFFSCREEN_EDGE_VOLUME) * fade


def load_combat_sounds(rng):
    """Load the combat sounds (nothing without an audio device); `play_combat_sound` uses them."""
    global _combat_rng
    _combat_sounds.clear()
    _combat_rng = rng
    if not pygame.mixer.get_init():
        return
    pygame.mixer.set_num_channels(MIXER_CHANNELS)
    for name, files in COMBAT_SOUNDS.items():
        sounds = []
        for folder, file in files:
            sound = pygame.mixer.Sound(os.path.join(SOUNDS_DIR, folder, file))
            sound.set_volume(COMBAT_SOUND_VOLUMES.get(name, COMBAT_SOUND_VOLUME))
            sounds.append(sound)
        _combat_sounds[name] = sounds


def play_combat_sound(name, position=None):
    """Play a random one of the `name` combat sounds (silent if they aren't loaded). With a map
    `position` (where it happens), it is quieter the further off screen that is. Returns the
    channel it plays on, or None."""
    sounds = _combat_sounds.get(name)
    if not sounds:
        return None
    channel = _combat_rng.choice(sounds).play()
    if channel is not None:
        channel.set_volume(distance_volume(position))
    return channel
