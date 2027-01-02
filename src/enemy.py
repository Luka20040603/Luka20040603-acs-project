"""Enemies that walk along a level's lanes, and the spawner that sends them in."""

import math
import os
import random

from animation import SPRITE_SCALE, SpriteSheet
from level import TILE_SIZE
from projectile import DemonArrow
import sound

ENEMIES_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "assets", "Enemies")

# Enemy types: folder in assets/Enemies, file name prefix, feet position inside a
# 100 x 100 frame, and frames per second of each animation. Both use Attack01 as melee.
ENEMY_TYPES = {
    "blood_monster": {
        "folder": os.path.join("Blood Monster_A", "Blood Monster_A with shadows"),
        "prefix": "Blood Monster_A",
        "anchor": (51.5, 58),  # x: the middle of its ground shadow, so it walks centred on the path
        "fps": {"walk": 10, "idle": 8, "attack": 12, "hurt": 12, "death": 8},
        "hit_frame": 4,  # frame of the attack where the hit lands
        "swing_sound": "swipe",  # its claw swipe, at the hit frame whether or not it lands
    },
    "demon": {
        "folder": os.path.join("Demon_A", "Demon_A with shadows"),
        "prefix": "Demon_A",
        "anchor": (50.5, 58),  # x: the middle of its ground shadow (the scythe makes the sprite lopsided)
        "fps": {"walk": 10, "idle": 8, "attack": 12, "hurt": 12, "death": 8},
        "hit_frame": 4,
        "hit_sound": "sword_impact",  # its cleaver, when the hit lands on the soldier
    },
    # The ranged enemy: Demon_A with a bow instead of its cleaver (assets/Enemies/Bow Demon: Demon_A's
    # standing pose with the cleaver removed and the arms holding a bow out in front; Walk and Shoot
    # were animated from that pose with PixelLab, Shoot after the bow attack in
    # Inspiration/Bow demon.gif: reach over the shoulder for an arrow, raise it, nock, draw, release
    # with a white streak, back to rest). It shoots towers and the soldier.
    "bow_demon": {
        "folder": "Bow Demon",
        "prefix": "Bow_Demon",
        "anchor": (50.5, 58),
        "fps": {"walk": 10, "idle": 8, "attack": 10, "hurt": 12, "death": 8},
        "files": {"attack": "Shoot"},
        "ranged": True,
        "release_frame": 8,  # frame of the Shoot strip where the arrow leaves
    },
    # The wild orc (src/orc.py): it raids food tables and windmills instead of walking the roads,
    # so the road spawner never sends it (`wild`). Strips exported from Orc.aseprite (shadow,
    # body and fx layers, 100x100 frames like Demon_A); Attack01 is an axe swing landing at frame 3.
    "orc": {
        "folder": os.path.join("Orc", "Orc with shadows"),
        "prefix": "Orc",
        "anchor": (50.5, 58),  # the middle of its ground shadow
        "fps": {"walk": 10, "idle": 8, "attack": 12, "hurt": 12, "death": 8},
        "hit_frame": 3,
        "hit_sound": "sword_impact",  # its axe, on the soldier or a building
        "wild": True,
    },
}
# Animation name -> file suffix (a type's "files" can override some).
ENEMY_ANIMATION_FILES = {"walk": "Walk", "idle": "Idle", "attack": "Attack01", "hurt": "Hurt", "death": "Death"}

ENEMY_SPEED = 32  # map pixels per second (2 tiles per second), before enrage
ENEMY_ATTACK_RANGE = 27  # map pixels between feet; the enemy stops and attacks the player this close
ENEMY_HEALTH = 50  # before enrage: 2 sword hits or soldier's arrows (25), 3 ballista bolts, 2 cannonballs or fireballs
ENEMY_DAMAGE = 20  # player health lost per enemy hit before enrage: the soldier survives 5 hits
ENEMY_HIT_REACH = ENEMY_ATTACK_RANGE + 12  # the hit still lands if the player stepped back a bit
# After each attack the enemy stands idle this long before it can attack (or walk) again,
# so the soldier can recover from his hurt animation and land his next sword hit.
ENEMY_ATTACK_PAUSE = 0.75

# Enemies come alone or in groups (waves) that march together along one road: a group of
# 1 to 5 (group_size_chances(enrage)), one every GROUP_SPACING seconds, then the next group
# after group size * spawn_interval(enrage) seconds, so spawn_interval is the average time per enemy.
ENEMY_SPAWN_INTERVAL = 4.0  # average seconds per enemy before enrage (15 a minute)
# Group size -> (first enrage level, chance at that level, growth per level after it). A single
# enemy takes the rest and stays the most common, then 2, 3, 4 and 5 (at level 10: 40%, 35%,
# 15%, 7%, 3%).
GROUP_CHANCES = {
    2: (0, 0.20, 0.015),  # 20% -> 35% at level 10
    3: (0, 0.05, 0.01),  # 5% -> 15%
    4: (5, 0.02, 0.01),  # from level 5: 2% -> 7%
    5: (10, 0.03, 0.0),  # at level 10: 3%
}
GROUP_SPACING = 0.9  # seconds between the enemies of a group (about 30 map px apart)

# Enrage: the longer a level runs, the stronger the enemies (like a difficulty clock). The level
# rises every ENRAGE_INTERVAL seconds of play, from 0 (calm) up to ENRAGE_MAX. An enemy's stats
# are fixed when it spawns, from the level at that moment (see enrage_stats).
ENRAGE_INTERVAL = 45.0  # level 10 after 7.5 minutes
ENRAGE_MAX = 10
ENRAGE_HEALTH = 0.18  # +18% health per level (linear, as tower defense waves usually grow): 140 at level 10
ENRAGE_DAMAGE = 0.08  # +8% damage per level (melee and arrows): 20 -> 36 melee at level 10
ENRAGE_SPEED = 0.03  # +3% speed per level: 41.6 px/s at level 10, still well below the soldier's 64
ENRAGE_SPAWN = 0.96  # the spawn interval is multiplied by this per level (4 s -> 2.7 s at level 10)...
MIN_SPAWN_INTERVAL = 2.0  # ...but never below this
RANGED_SPAWN_CHANCE = 0.15  # share of spawns that are bow demons at level 0 (the rest are melee types)...
ENRAGE_RANGED = 0.02  # ...growing by this per level...
MAX_RANGED_SPAWN_CHANCE = 0.35  # ...up to this (bow demons shoot towers to rubble, so too many swamp a defence)

# Bow demons: they stop and shoot an attack tower once their feet are in the tower's grid cell
# or one of the 8 around it (edges count), and otherwise the soldier when his feet are in the
# demon's own cell or one of the 8 around it.
GRID_CELL = 3 * TILE_SIZE  # a tower grid cell, in map pixels
TOWER_ARROW_DAMAGE = 8  # tower health per arrow before enrage (towers have 200: 25 arrows)
PLAYER_ARROW_DAMAGE = 10
RANGED_SHOT_PAUSE = 0.4  # seconds between shots (the Shoot animation takes 1.2 s)
BOW_OFFSET = (15.5 * SPRITE_SCALE, -5 * SPRITE_SCALE)  # where the arrow leaves, from the feet (facing right)


def enrage_level(play_time):
    """The enrage level after `play_time` seconds of play: 0 in the first minute, up to ENRAGE_MAX."""
    return min(ENRAGE_MAX, int(play_time // ENRAGE_INTERVAL))


def spawn_interval(level):
    return max(MIN_SPAWN_INTERVAL, ENEMY_SPAWN_INTERVAL * ENRAGE_SPAWN ** level)


def group_size_chances(level):
    """Chances of a group of 1, 2, 3, 4 and 5 enemies at an enrage level."""
    chances = [
        start_chance + growth * (level - start) if level >= start else 0.0
        for start, start_chance, growth in (GROUP_CHANCES[size] for size in sorted(GROUP_CHANCES))
    ]
    return (1.0 - sum(chances), *chances)


def group_size(level, rng):
    chances = group_size_chances(level)
    return rng.choices(range(1, len(chances) + 1), weights=chances)[0]


def ranged_spawn_chance(level):
    return min(MAX_RANGED_SPAWN_CHANCE, RANGED_SPAWN_CHANCE + ENRAGE_RANGED * level)


def enrage_stats(level):
    """An enemy's health, speed and damage (melee, arrows at towers, arrows at the soldier) at an enrage level."""
    hits = 1 + ENRAGE_DAMAGE * level
    return {
        "health": round(ENEMY_HEALTH * (1 + ENRAGE_HEALTH * level)),
        "speed": ENEMY_SPEED * (1 + ENRAGE_SPEED * level),
        "damage": round(ENEMY_DAMAGE * hits),
        "tower_arrow_damage": round(TOWER_ARROW_DAMAGE * hits),
        "player_arrow_damage": round(PLAYER_ARROW_DAMAGE * hits),
    }


def load_enemy_sheets():
    """Return a SpriteSheet for every enemy type, keyed by type name."""
    sheets = {}
    for name, enemy_type in ENEMY_TYPES.items():
        files = {**ENEMY_ANIMATION_FILES, **enemy_type.get("files", {})}
        animations = {
            animation: (f"{enemy_type['prefix']}_{suffix}.png", enemy_type["fps"][animation])
            for animation, suffix in files.items()
        }
        directory = os.path.join(ENEMIES_DIR, enemy_type["folder"])
        sheets[name] = SpriteSheet(directory, animations, enemy_type["anchor"])
        sheets[name].hit_frame = enemy_type.get("hit_frame")
        sheets[name].ranged = enemy_type.get("ranged", False)
        sheets[name].wild = enemy_type.get("wild", False)  # not sent along the roads (the orc)
        sheets[name].swing_sound = enemy_type.get("swing_sound")  # sound names in sound.COMBAT_SOUNDS
        sheets[name].hit_sound = enemy_type.get("hit_sound")
        sheets[name].release_frame = enemy_type.get("release_frame")
    return sheets


class Enemy:
    """A monster following a list of waypoints (map pixels), feet on the path.

    Its `body_y` (a bit above the feet) is where arrows aim.
    """

    reaches_town = True  # removed without dying means it walked off the end of its road into the town

    def __init__(self, sheet, path, enrage=0):
        self.sheet = sheet
        self.path = path
        self.x, self.y = path[0]
        self.next_waypoint = 1
        self.facing_right = True
        self.state = "walk"  # walk, attack, idle (pause after an attack), hurt or death
        self.animation_time = 0.0
        self.enrage = enrage  # the enrage level it spawned at; its stats come from it
        stats = enrage_stats(enrage)
        self.health = stats["health"]
        self.speed = stats["speed"]
        self.damage = stats["damage"]
        self.tower_arrow_damage = stats["tower_arrow_damage"]
        self.player_arrow_damage = stats["player_arrow_damage"]
        self.one_shot = False  # One Shot Kill cheat: any hit kills (set by Game.update_level)
        self.removed = False  # set when it has left the map or finished dying
        self.died = False  # removed because its death animation finished (not by leaving the map)
        self.attack_hit_done = False  # the current attack has reached its hit frame (or released its arrow)
        self.ranged = sheet.ranged
        self.shot_target = None  # a bow demon's target: a tower or the soldier

    @property
    def base_y(self):
        return self.y

    @property
    def body_y(self):
        return self.y - 12

    @property
    def targetable(self):
        return self.state != "death" and not self.removed

    def set_state(self, state):
        self.state = state
        self.animation_time = 0.0
        self.attack_hit_done = False

    def take_hit(self, damage, interrupts_attack=False, from_player=False):
        """Lose health; play hurt, or death once health runs out.

        Sword hits (`interrupts_attack=True`) always play the hurt animation. Other
        hits (arrows, tower shots) don't interrupt a melee attack already in progress,
        but every hit interrupts a bow demon's shot (its arrow is not released).
        `from_player` marks the soldier's arrows (the orc reacts to it).
        """
        if not self.targetable:
            return
        self.health -= self.health if self.one_shot else damage
        if self.health <= 0:
            self.set_state("death")
        elif interrupts_attack or self.ranged or self.state != "attack":
            self.set_state("hurt")

    def recovery_time(self):
        """Seconds for this enemy to play its hurt animation and then one full attack."""
        return self.sheet.duration("hurt") + self.sheet.duration("attack")

    def update(self, dt, player, towers=(), projectiles=None):
        # A faster (enraged) enemy's walk plays faster too, so its feet don't slide.
        self.animation_time += dt * (self.speed / ENEMY_SPEED if self.state == "walk" else 1)
        animation_done = self.animation_time >= self.sheet.duration(self.state)

        if self.state == "death":
            if animation_done:
                self.removed = True
                self.died = True
            return
        if self.ranged:
            self.update_ranged(dt, player, towers, projectiles, animation_done)
            return
        if self.state == "attack" and not self.attack_hit_done:
            if int(self.animation_time * self.sheet.fps["attack"]) >= self.sheet.hit_frame:
                self.attack_hit_done = True
                if self.sheet.swing_sound and not player.dead:
                    sound.play_combat_sound(self.sheet.swing_sound)
                if not player.dead and math.hypot(player.x - self.x, player.y - self.y) <= ENEMY_HIT_REACH:
                    player.take_hit(self.damage)
                    if self.sheet.hit_sound:
                        sound.play_combat_sound(self.sheet.hit_sound)
        if self.state in ("hurt", "attack") and not animation_done:
            return
        if self.state == "attack":
            self.set_state("idle")
        if self.state == "idle" and self.animation_time < ENEMY_ATTACK_PAUSE:
            return

        # Attack the player when close: stand still and swing.
        if not player.dead and math.hypot(player.x - self.x, player.y - self.y) <= ENEMY_ATTACK_RANGE:
            self.facing_right = player.x >= self.x
            self.set_state("attack")
            return

        if self.state != "walk":
            self.set_state("walk")
        self.walk(self.speed * dt)

    def update_ranged(self, dt, player, towers, projectiles, animation_done):
        """A bow demon: shoot a tower in reach, else the soldier in reach, else walk on."""
        if self.state == "attack" and not self.attack_hit_done:
            if self.sheet.frame_index("attack", self.animation_time, loop=False) >= self.sheet.release_frame:
                self.attack_hit_done = True
                target = self.shot_target
                if target is not None and target.targetable and projectiles is not None:
                    damage = self.player_arrow_damage if target is player else self.tower_arrow_damage
                    offset_x, offset_y = BOW_OFFSET
                    start = (self.x + (offset_x if self.facing_right else -offset_x), self.y + offset_y)
                    projectiles.append(DemonArrow(start, target, damage, homing=target is not player))
        if self.state in ("hurt", "attack") and not animation_done:
            return
        if self.state == "attack":
            self.set_state("idle")
        if self.state == "idle" and self.animation_time < RANGED_SHOT_PAUSE:
            return

        target = self.ranged_target(player, towers)
        if target is not None:
            self.shot_target = target
            self.facing_right = target.x >= self.x
            self.set_state("attack")
            return
        if self.state != "walk":
            self.set_state("walk")
        self.walk(self.speed * dt)

    def ranged_target(self, player, towers):
        """The nearest attack tower whose cell or 8 surrounding cells hold the demon's feet;
        else the soldier if his feet are in the demon's cell or the 8 around it; else None."""
        best, best_distance = None, math.inf
        for tower in towers:
            if not tower.shootable:
                continue
            area = tower.footprint.inflate(2 * GRID_CELL, 2 * GRID_CELL)
            if area.left <= self.x <= area.right and area.top <= self.y <= area.bottom:
                distance = math.hypot(tower.x - self.x, tower.body_y - self.y)
                if distance < best_distance:
                    best, best_distance = tower, distance
        if best is not None:
            return best
        if player.dead:
            return None
        left = (self.x // GRID_CELL - 1) * GRID_CELL
        top = (self.y // GRID_CELL - 1) * GRID_CELL
        if left <= player.x <= left + 3 * GRID_CELL and top <= player.y <= top + 3 * GRID_CELL:
            return player
        return None

    def walk(self, distance):
        """Move along the path; the enemy is removed once it passes the last waypoint."""
        while distance > 0 and self.next_waypoint < len(self.path):
            target_x, target_y = self.path[self.next_waypoint]
            dx, dy = target_x - self.x, target_y - self.y
            remaining = math.hypot(dx, dy)
            if dx:
                self.facing_right = dx > 0
            if remaining <= distance:
                self.x, self.y = target_x, target_y
                self.next_waypoint += 1
                distance -= remaining
            else:
                self.x += dx / remaining * distance
                self.y += dy / remaining * distance
                distance = 0
        if self.next_waypoint >= len(self.path):
            self.removed = True

    def distance_to_exit(self):
        """Map pixels left to walk along the route to its end (the exit)."""
        if self.next_waypoint >= len(self.path):
            return 0
        x, y = self.path[self.next_waypoint]
        distance = math.hypot(x - self.x, y - self.y)
        for (x0, y0), (x1, y1) in zip(self.path[self.next_waypoint:], self.path[self.next_waypoint + 1:]):
            distance += math.hypot(x1 - x0, y1 - y0)
        return distance

    def draw(self, screen, view):
        loop = self.state in ("walk", "idle")
        index = self.sheet.frame_index(self.state, self.animation_time, loop=loop)
        self.sheet.draw(screen, view, (self.x, self.y), self.state, index, self.facing_right)


class EnemySpawner:
    """Sends enemies alone or in groups: a group of group_size(enrage) (1 to 5) enemies on one
    random path, one every GROUP_SPACING seconds, and the next group size * spawn_interval(enrage)
    seconds later. Each is a
    bow demon with ranged_spawn_chance(enrage), otherwise a random melee type, with the enrage
    level's stats at the moment it enters."""

    def __init__(self, sheets, paths, rng=None):
        self.sheets = sheets
        self.paths = paths
        self.rng = rng or random.Random()
        self.time_until_group = 0.0  # the first group comes right away
        self.group_path = None
        self.group_left = 0  # enemies of the current group still to enter
        self.time_until_member = 0.0

    def update(self, dt, enemies, enrage=0):
        self.time_until_group -= dt
        if self.time_until_group <= 0:
            size = group_size(enrage, self.rng)
            self.time_until_group += size * spawn_interval(enrage)
            self.group_path = self.rng.choice(self.paths)
            self.group_left = size
            self.time_until_member = 0.0
        if self.group_left:
            self.time_until_member -= dt
            if self.time_until_member <= 0:
                self.time_until_member += GROUP_SPACING
                self.group_left -= 1
                enemies.append(self.make_enemy(self.group_path, enrage))

    def make_enemy(self, path, enrage):
        road = [name for name in sorted(self.sheets) if not self.sheets[name].wild]
        ranged = [name for name in road if self.sheets[name].ranged]
        melee = [name for name in road if not self.sheets[name].ranged]
        names = ranged if ranged and self.rng.random() < ranged_spawn_chance(enrage) else melee
        return Enemy(self.sheets[self.rng.choice(names)], path, enrage)
