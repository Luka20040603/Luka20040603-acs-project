"""The player's soldier: WASD movement, animations and automatic sword and bow attacks."""

import math
import os

import pygame

from animation import SpriteSheet
from level import TILE_SIZE
from projectile import Arrow
import sound
from tower import GRID_CELL_TILES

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

# While he moves during a sword swing or bow shot, the legs come from the walk animation:
# combined frames take the walk frame's rows from LEGS_TOP down (legs and shadow) and draw the
# attack frame over them without its own legs and shadow. The attack's legs are the pixels where
# the standing legs are (the idle pose, also one pixel lower for the crouching frames) in a leg
# colour; everything else there (the slash, bow and arrow) stays in front of the walking legs.
# The attack's upper body is also moved up and down with the walk frame's bob (see walk_bob),
# so his head and body bounce as in the walk animation.
LEGS_TOP = 51  # first leg row in a 100 x 100 frame
WALK_BOB_MAX = 1  # the walk animation bobs the upper body by at most 1 image pixel
WALKING_ATTACKS = ("sword", "bow")


def walk_bob(sheet, legs_top):
    """Rows each walk frame's head is moved by, compared with the standing pose (- = up): the
    shift that makes the most head pixels of the standing frame match the walk frame."""
    native = sheet.native_frames
    standing = native["idle"][0]
    width = standing.get_width()
    head = [((x, y), tuple(standing.get_at((x, y)))) for x in range(width) for y in range(legs_top // 2) if standing.get_at((x, y)).a]

    def matches(frame, shift):
        return sum(
            1 for (x, y), color in head if 0 <= y + shift < frame.get_height() and tuple(frame.get_at((x, y + shift))) == color
        )

    shifts = range(-WALK_BOB_MAX, WALK_BOB_MAX + 1)
    return [max(shifts, key=lambda shift: (matches(frame, shift), -abs(shift))) for frame in native["walk"]]


def walking_attack_frames(sheet, attack):
    """Combined frames for `attack` while walking: index = attack frame * walk frames + walk frame."""
    native = sheet.native_frames
    standing = native["idle"][0]
    width, height = standing.get_size()
    legs_top = LEGS_TOP - (FRAME_ANCHOR[1] - sheet.native_anchor[1])  # in the cropped frames
    shadow_color = tuple(standing.get_at((width // 2, height - 1 - (height - 1 - legs_top) // 3)))
    shadow_colors = {shadow_color}
    leg_colors = set()
    for frame in native["idle"] + native["walk"]:
        for x in range(width):
            for y in range(legs_top, height):
                color = tuple(frame.get_at((x, y)))
                if color[3]:
                    leg_colors.add(color)
    legs = set()  # where the standing legs are, and one pixel lower
    for x in range(width):
        for y in range(legs_top, height):
            color = tuple(standing.get_at((x, y)))
            if color[3] and color not in shadow_colors:
                legs.update(((x, y), (x, y + 1)))
    bob = walk_bob(sheet, legs_top)
    frames = []
    for attack_frame in native[attack]:
        upper = attack_frame.copy()
        for x in range(width):
            for y in range(legs_top, height):
                color = tuple(upper.get_at((x, y)))
                if color[3] and (color in shadow_colors or ((x, y) in legs and color in leg_colors)):
                    upper.set_at((x, y), (0, 0, 0, 0))
        for walk_frame, shift in zip(native["walk"], bob):
            frame = pygame.Surface((width, height), pygame.SRCALPHA)
            # When the upper body moves up, the walk frame's row above the legs fills the gap.
            top = legs_top + min(shift, 0)
            frame.blit(walk_frame, (0, top), (0, top, width, height - top))
            frame.blit(upper, (0, shift))
            frames.append(frame)
    return frames


PLAYER_MAX_HEALTH = 100  # an enemy hit takes 20 before enrage, so 5 hits end the game

PLAYER_SPEED = 64  # map pixels per second (4 tiles per second)
FEET_SIZE = (15, 8)  # collision box at the soldier's feet, in map pixels

# Sword: used on enemies within SWORD_RANGE (map pixels between feet).
SWORD_RANGE = 33
SWORD_DAMAGE = 25  # 2 hits kill an enemy before enrage (ENEMY_HEALTH 50)
SWORD_HIT_FRAME = 3  # frame of the swing where the hit lands
WEAPON_PUT_AWAY_TIME = 3.0  # seconds without attacking after which his next attack draws the weapon again
SWORD_REACH = SWORD_RANGE + 12  # the hit still lands if the target stepped back a bit
# Pause after a sword swing before the soldier can attack again. After a hit it lasts
# until the enemy has played its hurt animation and one full attack (plus a margin),
# so the enemy always gets its attack in between two swings.
SWORD_COOLDOWN = 0.5  # used when the swing missed
SWORD_COOLDOWN_MARGIN = 0.1

# Bow: used when no enemy is in sword range, on enemies whose feet are in the soldier's grid
# cell or one of the 8 cells around it (like the towers' range); of those, the one nearest the
# exit (the least route left to walk) is shot.
BOW_RANGE_CELLS = 1
BOW_RELEASE_FRAME = 7  # frame of the bow animation where the arrow leaves
# The draw (the frames before the release) is slowed down to BOW_DRAW_TIME seconds; the release
# and follow-through keep the animation's fps. A whole shot takes 1.2 s (0.75 s at the original speed).
BOW_DRAW_TIME = 1.2 - 2 / 12
BOW_ARROW_OFFSET = (10.5, -13.5)  # where the arrow starts relative to the feet (facing right)


class Player:
    """The soldier, positioned by its feet in map pixels."""

    def __init__(self, position):
        self.x, self.y = position
        self.facing_right = True
        self.sheet = SpriteSheet(SOLDIER_DIR, ANIMATIONS, FRAME_ANCHOR, pad_top=WALK_BOB_MAX)
        bow_frames, bow_fps = self.sheet.frame_count("bow"), self.sheet.fps["bow"]
        for attack in WALKING_ATTACKS:
            self.sheet.native_frames[attack + "_walking"] = walking_attack_frames(self.sheet, attack)
        self.moving = False
        self.walk_time = 0.0  # clock of the legs' walk cycle while attacking on the move
        self.sheet.set_frame_times(
            "bow",
            [BOW_DRAW_TIME / BOW_RELEASE_FRAME] * BOW_RELEASE_FRAME + [1 / bow_fps] * (bow_frames - BOW_RELEASE_FRAME),
        )
        self.animation = "idle"
        self.animation_time = 0.0
        self.attacking = False
        self.attack_target = None
        self.attack_hit_done = False
        self.attack_cooldown = 0.0  # seconds until the next attack is allowed
        self.sword_hit_target = None  # the enemy this swing hit, if any
        self.drawn_weapon = None  # the weapon he has out ("sword" or "bow"), for the draw sounds
        self.idle_time = 0.0  # seconds since his last attack; after WEAPON_PUT_AWAY_TIME he draws again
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
        """Attack a target with "sword" or "bow" (ignored if an attack is already playing).

        He pulls the weapon out (its draw sound) when he switches weapon or hasn't attacked for
        WEAPON_PUT_AWAY_TIME, not on every attack of a fight."""
        if self.attacking:
            return
        if weapon != self.drawn_weapon or self.idle_time >= WEAPON_PUT_AWAY_TIME:
            sound.play_combat_sound("sword_draw" if weapon == "sword" else "bow_draw")
        self.drawn_weapon = weapon
        self.idle_time = 0.0
        self.attacking = True
        self.attack_target = target
        self.attack_hit_done = False
        self.facing_right = target.x >= self.x
        self.animation = weapon
        self.animation_time = 0.0

    def nearest_enemy_in_range(self, enemies, max_range):
        in_range = [e for e in enemies if e.targetable and self.distance_to(e) <= max_range]
        return min(in_range, key=self.distance_to, default=None)

    def bow_area(self):
        """Map-pixel square the bow reaches: the grid cell the soldier stands in and
        BOW_RANGE_CELLS cells around it."""
        cell_width, cell_height = GRID_CELL_TILES[0] * TILE_SIZE, GRID_CELL_TILES[1] * TILE_SIZE
        cell = pygame.Rect(int(self.x // cell_width) * cell_width, int(self.y // cell_height) * cell_height, cell_width, cell_height)
        return cell.inflate(2 * BOW_RANGE_CELLS * cell_width, 2 * BOW_RANGE_CELLS * cell_height)

    def bow_target(self, enemies):
        """The targetable enemy in the bow area nearest the exit along its route (edges count as
        inside, as for towers)."""
        area = self.bow_area()
        in_area = [
            enemy for enemy in enemies
            if enemy.targetable and area.left <= enemy.x <= area.right and area.top <= enemy.y <= area.bottom
        ]
        return min(in_area, key=lambda enemy: enemy.distance_to_exit(), default=None)

    def choose_attack(self, enemies):
        """Return (weapon, target): the sword if an enemy is close enough, else the bow, else None."""
        target = self.nearest_enemy_in_range(enemies, SWORD_RANGE)
        if target:
            return "sword", target
        target = self.bow_target(enemies)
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
                sound.play_combat_sound("sword_impact")
        else:
            offset_x, offset_y = BOW_ARROW_OFFSET
            start = (self.x + (offset_x if self.facing_right else -offset_x), self.y + offset_y)
            projectiles.append(Arrow(start, target))
            sound.play_combat_sound("bow_shot")

    @property
    def dead(self):
        return self.health <= 0

    # What the bow demons' arrows need from a target (see projectile.DemonArrow).
    @property
    def body_y(self):
        return self.y - 12

    @property
    def targetable(self):
        return not self.dead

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

    def update(self, dt, keys, obstacles, bounds, enemies, projectiles, hold=False):
        """Move with WASD, attack the nearest enemy in range, and advance the animation.

        While the hurt animation plays the soldier can't move or attack. With `hold` (the view
        is zoomed out) he stands still: no moving, and an attack in progress is dropped and no
        new one starts. New arrows are appended to `projectiles`.
        """
        if self.dead:
            self.animation_time += dt
            self.death_finished = self.animation_time >= self.sheet.duration("death")
            return
        if not self.attacking:
            self.idle_time += dt
        if self.hurt:
            self.animation_time += dt
            self.attack_cooldown = max(0.0, self.attack_cooldown - dt)
            if self.animation_time < self.sheet.duration("hurt"):
                return
            self.hurt = False

        if hold:
            self.attacking = False
            self.moving = False
            self.walk_time = 0.0
            self.attack_cooldown = max(0.0, self.attack_cooldown - dt)
            self.set_animation("idle")
            self.animation_time += dt
            return

        dx = keys[pygame.K_d] - keys[pygame.K_a]
        dy = keys[pygame.K_s] - keys[pygame.K_w]
        moving = dx != 0 or dy != 0
        self.moving = moving
        self.walk_time = self.walk_time + dt if moving else 0.0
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
            frame = self.sheet.frame_index(self.animation, self.animation_time, loop=False)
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

    def screen_image(self, view):
        """The current animation frame and the screen position of its top-left."""
        loop = self.animation not in ("hurt", "death")
        index = self.sheet.frame_index(self.animation, self.animation_time, loop=loop)
        if self.attacking and self.moving and self.animation in WALKING_ATTACKS:
            walk_frames = self.sheet.frame_count("walk")
            walk_index = self.sheet.frame_index("walk", self.walk_time)
            return self.sheet.placed_frame(
                view, (self.x, self.y), self.animation + "_walking", index * walk_frames + walk_index, self.facing_right
            )
        return self.sheet.placed_frame(view, (self.x, self.y), self.animation, index, self.facing_right)

    def draw(self, screen, view):
        frame, topleft = self.screen_image(view)
        screen.blit(frame, topleft)
