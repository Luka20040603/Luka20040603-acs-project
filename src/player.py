"""The player's soldier: WASD movement, animations and automatic sword and bow attacks."""

import math
import os

import pygame

from animation import SpriteSheet
from projectile import Arrow

SOLDIER_DIR = os.path.join(
    os.path.dirname(os.path.abspath(__file__)), "..", "assets", "Player", "Soldier", "Soldier with shadows"
)
FRAME_ANCHOR = (50, 58)  # the soldier's feet inside a 100 x 100 frame

# Animation name -> (file, frames per second).
ANIMATIONS = {
    "idle": ("Soldier_Idle.png", 8),
    "walk": ("Soldier_Walk.png", 12),
    "sword": ("Soldier_Attack01.png", 8),
    "bow": ("Soldier_Attack03.png", 12),
    "hurt": ("Soldier_Hurt.png", 12),
    "death": ("Soldier_Death.png", 8),
}

PLAYER_MAX_HEALTH = 6  # an enemy hit takes 1, so 6 hits end the game

PLAYER_SPEED = 64  # map pixels per second (4 tiles per second)
FEET_SIZE = (10, 5)  # collision box at the soldier's feet, in map pixels

# Sword: used on enemies within SWORD_RANGE (map pixels between feet).
SWORD_RANGE = 22
SWORD_DAMAGE = 5  # 3 hits kill an enemy with 15 health
SWORD_HIT_FRAME = 3  # frame of the swing where the hit lands
SWORD_REACH = SWORD_RANGE + 8  # the hit still lands if the target stepped back a bit
# Pause after a sword swing before the soldier can attack again. After a hit it lasts
# until the enemy has played its hurt animation and one full attack (plus a margin),
# so the enemy always gets its attack in between two swings.
SWORD_COOLDOWN = 0.5  # used when the swing missed
SWORD_COOLDOWN_MARGIN = 0.1

# Bow: used on enemies farther than the sword reaches but within BOW_RANGE (3 tiles).
BOW_RANGE = 48
BOW_RELEASE_FRAME = 7  # frame of the bow animation where the arrow leaves
BOW_ARROW_OFFSET = (7, -9)  # where the arrow starts relative to the feet (facing right)


class Player:
    """The soldier, positioned by its feet in map pixels."""

    def __init__(self, position):
        self.x, self.y = position
        self.facing_right = True
        self.sheet = SpriteSheet(SOLDIER_DIR, ANIMATIONS, FRAME_ANCHOR)
        self.animation = "idle"
        self.animation_time = 0.0
        self.attacking = False
        self.attack_target = None
        self.attack_hit_done = False
        self.attack_cooldown = 0.0  # seconds until the next attack is allowed
        self.sword_hit_target = None  # the enemy this swing hit, if any
        self.health = PLAYER_MAX_HEALTH
        self.hurt = False  # playing the hurt animation: no moving or attacking
        self.death_finished = False  # the death animation has played to the end

    @property
    def base_y(self):
        return self.y

    def set_scale(self, scale):
        self.sheet.set_scale(scale)

    def distance_to(self, other):
        return math.hypot(other.x - self.x, other.y - self.y)

    def feet_rect(self, x, y):
        width, height = FEET_SIZE
        return pygame.Rect(round(x - width / 2), round(y - height / 2), width, height)

    def can_stand_at(self, x, y, obstacles, bounds):
        rect = self.feet_rect(x, y)
        return bounds.contains(rect) and rect.collidelist(obstacles) == -1

    def set_animation(self, name):
        if name != self.animation:
            self.animation = name
            self.animation_time = 0.0

    def start_attack(self, weapon, target):
        """Attack a target with "sword" or "bow" (ignored if an attack is already playing)."""
        if self.attacking:
            return
        self.attacking = True
        self.attack_target = target
        self.attack_hit_done = False
        self.facing_right = target.x >= self.x
        self.animation = weapon
        self.animation_time = 0.0

    def nearest_enemy_in_range(self, enemies, max_range):
        in_range = [e for e in enemies if e.targetable and self.distance_to(e) <= max_range]
        return min(in_range, key=self.distance_to, default=None)

    def choose_attack(self, enemies):
        """Return (weapon, target): the sword if an enemy is close enough, else the bow, else None."""
        target = self.nearest_enemy_in_range(enemies, SWORD_RANGE)
        if target:
            return "sword", target
        target = self.nearest_enemy_in_range(enemies, BOW_RANGE)
        if target:
            return "bow", target
        return None, None

    def sword_cooldown(self):
        """Pause after the swing that just ended (see SWORD_COOLDOWN)."""
        target, self.sword_hit_target = self.sword_hit_target, None
        if target is None or not target.targetable:
            return SWORD_COOLDOWN
        hit_time = SWORD_HIT_FRAME / self.sheet.fps["sword"]
        time_since_hit = self.sheet.duration("sword") - hit_time
        return max(0.0, target.recovery_time() - time_since_hit) + SWORD_COOLDOWN_MARGIN

    def land_attack(self, projectiles):
        """The moment of impact: the sword hits, or the bow releases an arrow."""
        target = self.attack_target
        if not target.targetable:
            return
        if self.animation == "sword":
            if self.distance_to(target) <= SWORD_REACH:
                target.take_hit(SWORD_DAMAGE, interrupts_attack=True)
                self.sword_hit_target = target
        else:
            offset_x, offset_y = BOW_ARROW_OFFSET
            start = (self.x + (offset_x if self.facing_right else -offset_x), self.y + offset_y)
            projectiles.append(Arrow(start, target))

    @property
    def dead(self):
        return self.health <= 0

    def heal(self, amount):
        if not self.dead:
            self.health = min(PLAYER_MAX_HEALTH, self.health + amount)

    def take_hit(self, damage):
        """Lose health and play the hurt animation (or death at 0 health), which cancels
        the current attack."""
        if self.dead:
            return
        self.health = max(0, self.health - damage)
        if self.dead:
            self.attacking = False
            self.hurt = False
            self.animation = "death"
            self.animation_time = 0.0
            return
        if self.attacking:
            self.attacking = False
            if self.animation == "sword" and self.attack_hit_done:
                self.attack_cooldown = self.sword_cooldown()
        self.hurt = True
        self.animation = "hurt"
        self.animation_time = 0.0

    def update(self, dt, keys, obstacles, bounds, enemies, projectiles):
        """Move with WASD, attack the nearest enemy in range, and advance the animation.

        While the hurt animation plays the soldier can't move or attack.
        New arrows are appended to `projectiles`.
        """
        if self.dead:
            self.animation_time += dt
            self.death_finished = self.animation_time >= self.sheet.duration("death")
            return
        if self.hurt:
            self.animation_time += dt
            self.attack_cooldown = max(0.0, self.attack_cooldown - dt)
            if self.animation_time < self.sheet.duration("hurt"):
                return
            self.hurt = False

        dx = keys[pygame.K_d] - keys[pygame.K_a]
        dy = keys[pygame.K_s] - keys[pygame.K_w]
        moving = dx != 0 or dy != 0
        if moving:
            length = math.hypot(dx, dy)  # same speed diagonally
            step = PLAYER_SPEED * dt / length
            # Move one axis at a time so the soldier slides along obstacles.
            new_x = self.x + dx * step
            if self.can_stand_at(new_x, self.y, obstacles, bounds):
                self.x = new_x
            new_y = self.y + dy * step
            if self.can_stand_at(self.x, new_y, obstacles, bounds):
                self.y = new_y
            if dx and not self.attacking:  # keep facing the target during a swing
                self.facing_right = dx > 0

        self.animation_time += dt
        self.attack_cooldown = max(0.0, self.attack_cooldown - dt)
        # An enemy stepping into sword range cancels a bow shot; the sword is used instead.
        if self.attacking and self.animation == "bow" and self.nearest_enemy_in_range(enemies, SWORD_RANGE):
            self.attacking = False

        if self.attacking:
            frame = int(self.animation_time * self.sheet.fps[self.animation])
            impact_frame = SWORD_HIT_FRAME if self.animation == "sword" else BOW_RELEASE_FRAME
            if not self.attack_hit_done and frame >= impact_frame:
                self.attack_hit_done = True
                self.land_attack(projectiles)
            if self.animation_time >= self.sheet.duration(self.animation):
                self.attacking = False
                if self.animation == "sword":
                    self.attack_cooldown = self.sword_cooldown()

        if not self.attacking:
            weapon, target = self.choose_attack(enemies) if self.attack_cooldown == 0 else (None, None)
            if target:
                self.start_attack(weapon, target)
            else:
                self.set_animation("walk" if moving else "idle")

    def draw(self, screen, view):
        loop = self.animation not in ("hurt", "death")
        index = self.sheet.frame_index(self.animation, self.animation_time, loop=loop)
        self.sheet.draw(screen, view, (self.x, self.y), self.animation, index, self.facing_right)
