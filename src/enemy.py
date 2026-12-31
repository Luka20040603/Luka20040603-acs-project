"""Enemies that walk along a level's lanes, and the spawner that sends them in."""

import math
import os
import random

from animation import SpriteSheet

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
    },
    "demon": {
        "folder": os.path.join("Demon_A", "Demon_A with shadows"),
        "prefix": "Demon_A",
        "anchor": (50.5, 58),  # x: the middle of its ground shadow (the scythe makes the sprite lopsided)
        "fps": {"walk": 10, "idle": 8, "attack": 12, "hurt": 12, "death": 8},
        "hit_frame": 4,
    },
}
# Animation name -> file suffix.
ENEMY_ANIMATION_FILES = {"walk": "Walk", "idle": "Idle", "attack": "Attack01", "hurt": "Hurt", "death": "Death"}

ENEMY_SPEED = 32  # map pixels per second (2 tiles per second)
ENEMY_ATTACK_RANGE = 27  # map pixels between feet; the enemy stops and attacks the player this close
ENEMY_HEALTH = 100  # 4 hits of 25 (sword, arrow or tower bolt)
ENEMY_DAMAGE = 25  # player health lost per enemy hit (a quarter of the player's health)
ENEMY_HIT_REACH = ENEMY_ATTACK_RANGE + 12  # the hit still lands if the player stepped back a bit
# After each attack the enemy stands idle this long before it can attack (or walk) again,
# so the soldier can recover from his hurt animation and land his next sword hit.
ENEMY_ATTACK_PAUSE = 0.75

ENEMY_SPAWN_INTERVAL = 5.0  # seconds between spawns


def load_enemy_sheets():
    """Return a SpriteSheet for every enemy type, keyed by type name."""
    sheets = {}
    for name, enemy_type in ENEMY_TYPES.items():
        animations = {
            animation: (f"{enemy_type['prefix']}_{suffix}.png", enemy_type["fps"][animation])
            for animation, suffix in ENEMY_ANIMATION_FILES.items()
        }
        directory = os.path.join(ENEMIES_DIR, enemy_type["folder"])
        sheets[name] = SpriteSheet(directory, animations, enemy_type["anchor"])
        sheets[name].hit_frame = enemy_type["hit_frame"]
    return sheets


class Enemy:
    """A monster following a list of waypoints (map pixels), feet on the path.

    Its `body_y` (a bit above the feet) is where arrows aim.
    """

    def __init__(self, sheet, path):
        self.sheet = sheet
        self.path = path
        self.x, self.y = path[0]
        self.next_waypoint = 1
        self.facing_right = True
        self.state = "walk"  # walk, attack, idle (pause after an attack), hurt or death
        self.animation_time = 0.0
        self.health = ENEMY_HEALTH
        self.one_shot = False  # One Shot Kill cheat: any hit kills (set by Game.update_level)
        self.removed = False  # set when it has left the map or finished dying
        self.died = False  # removed because its death animation finished (not by leaving the map)
        self.attack_hit_done = False  # the current attack has reached its hit frame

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

    def take_hit(self, damage, interrupts_attack=False):
        """Lose health; play hurt, or death once health runs out.

        Sword hits (`interrupts_attack=True`) always play the hurt animation. Other
        hits (arrows) don't interrupt an attack that is already in progress.
        """
        if not self.targetable:
            return
        self.health -= self.health if self.one_shot else damage
        if self.health <= 0:
            self.set_state("death")
        elif interrupts_attack or self.state != "attack":
            self.set_state("hurt")

    def recovery_time(self):
        """Seconds for this enemy to play its hurt animation and then one full attack."""
        return self.sheet.duration("hurt") + self.sheet.duration("attack")

    def update(self, dt, player):
        self.animation_time += dt
        animation_done = self.animation_time >= self.sheet.duration(self.state)

        if self.state == "death":
            if animation_done:
                self.removed = True
                self.died = True
            return
        if self.state == "attack" and not self.attack_hit_done:
            if int(self.animation_time * self.sheet.fps["attack"]) >= self.sheet.hit_frame:
                self.attack_hit_done = True
                if math.hypot(player.x - self.x, player.y - self.y) <= ENEMY_HIT_REACH:
                    player.take_hit(ENEMY_DAMAGE)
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
        self.walk(ENEMY_SPEED * dt)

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
    """Sends a new enemy in every ENEMY_SPAWN_INTERVAL seconds: a random type on a random path."""

    def __init__(self, sheets, paths, rng=None):
        self.sheets = sheets
        self.paths = paths
        self.rng = rng or random.Random()
        self.time_until_spawn = 0.0  # the first enemy comes right away

    def update(self, dt, enemies):
        self.time_until_spawn -= dt
        if self.time_until_spawn <= 0:
            self.time_until_spawn += ENEMY_SPAWN_INTERVAL
            sheet = self.sheets[self.rng.choice(sorted(self.sheets))]
            enemies.append(Enemy(sheet, self.rng.choice(self.paths)))
