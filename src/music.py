"""In-game music: a playlist of battle songs while playing, and a game over song.

A random battle song plays when a level starts; when it ends the next one is chosen at
random, never the one that just played. On game over the battle song fades out and Lost
Shrine fades in, looping for as long as the game over screen is open. Everything goes
through `pygame.mixer.music`, which streams the files.
"""

import os

import pygame

MUSIC_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "assets", "Music and sounds", "Play music")
BATTLE_SONGS = (
    "05 - Battle 1.ogg",
    "09 - Battle 2.ogg",
    "13 - Decisive Battle 1 - Don't Be Afraid.ogg",
)
GAME_OVER_SONG = "10 - Lost Shrine.ogg"
GAME_OVER_FADE_OUT = 2000  # ms the battle song takes to fade out when the game is lost
GAME_OVER_FADE_IN = 2000  # ms Lost Shrine takes to fade in after that
BATTLE_FADE_IN = 3000  # ms the first battle song takes to fade in when a game starts


class MusicPlayer:
    """Plays the battle playlist and the game over song; `update()` runs every frame.

    `mode` is None (not in charge: the menu music or silence), "battle", "fading" (the
    battle song fading out after game over) or "game_over" (Lost Shrine). `apply_volume`
    is called after every play so the Music Volume option applies.
    """

    def __init__(self, rng, apply_volume):
        self.rng = rng
        self.apply_volume = apply_volume
        self.mode = None
        self.last_battle_song = None
        self.paused = False  # held by the pause screen (get_busy is False while paused)

    def set_paused(self, paused):
        """Pause or resume the song (the pause screen and the menus opened from it)."""
        if paused == self.paused or self.mode is None:
            return
        self.paused = paused
        if pygame.mixer.get_init():
            if paused:
                pygame.mixer.music.pause()
            else:
                pygame.mixer.music.unpause()

    def start_battle(self, fade_ms=0):
        """Play a random battle song, not the one that played last, fading in over `fade_ms`
        (a game's first song; the next songs of the playlist start at once)."""
        self.mode = "battle"
        self.paused = False
        if not pygame.mixer.get_init():
            return
        song = self.rng.choice([song for song in BATTLE_SONGS if song != self.last_battle_song])
        self.last_battle_song = song
        pygame.mixer.music.load(os.path.join(MUSIC_DIR, song))
        self.apply_volume()
        pygame.mixer.music.play(fade_ms=fade_ms)

    def game_over(self):
        """Fade the battle song out; `update` then fades Lost Shrine in."""
        self.mode = "fading"
        if pygame.mixer.get_init():
            pygame.mixer.music.fadeout(GAME_OVER_FADE_OUT)

    def stop(self):
        """Hand the music back (the menu music takes over)."""
        self.mode = None
        self.paused = False

    def update(self):
        if self.mode is None or self.paused or not pygame.mixer.get_init() or pygame.mixer.music.get_busy():
            return
        if self.mode == "battle":  # the song ended: the next one
            self.start_battle()
        elif self.mode == "fading":  # the fade-out has finished
            self.mode = "game_over"
            pygame.mixer.music.load(os.path.join(MUSIC_DIR, GAME_OVER_SONG))
            self.apply_volume()
            pygame.mixer.music.play(loops=-1, fade_ms=GAME_OVER_FADE_IN)
