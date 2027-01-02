"""The wild orc: it comes in from outside the map (not on the roads), runs to a food table or
windmill along a path it finds through the free tiles, and hacks at it until it is destroyed.
If the soldier comes near or hits it on the way or while it attacks, it goes for him instead
and chases him until one of them dies. Once its building is down it runs off the map, only
fighting back while the soldier keeps hitting it at close range. Its stats are the enrage-0
ones, whatever the enrage level.
"""

import heapq
import math

import pygame

import sound
from building import BUILDING_TYPES
from enemy import ENEMY_ATTACK_PAUSE, ENEMY_ATTACK_RANGE, ENEMY_HIT_REACH, ENEMY_SPEED, Enemy
from level import TILE_SIZE

ORC_SPEED_FACTOR = 1.5  # it runs: 48 map px/s, still slower than the soldier (64)
ORC_NOTICE_RANGE = 96  # map px (2 grid cells): the soldier this close draws it away from its building
ORC_REPATH_TIME = 1.0  # seconds between new paths while it heads for a building or off the map
ORC_CHASE_REPATH_TIME = 0.25  # ...and while it chases the soldier, who keeps moving
ORC_SPAWN_TIME = (30.0, 50.0)  # random seconds between orc raids while a building stands
ORC_EDGE_OFFSET = 24  # map px outside the map edge where an orc appears and where it leaves
ORC_LOS_STEP = 4  # map px between the points checked when straightening a path


def orc_cap(buildings):
    """How many orcs may be on the map at once: 1 for 1-2 food tables or windmills, 2 for 3-4,
    3 for 5-6 and so on."""
    return (buildings + 1) // 2


# Pathfinding over the 16 px tiles. A tile is blocked if it overlaps one of the blockers (decor
# and pond colliders, tower and building footprints). The blocked set of the last blocker list
# is kept, since every orc plans with the same one.
_blocked_cache = {"key": None, "blocked": None}


def blocked_tiles(map_rect, blockers):
    key = (tuple(map_rect), tuple(tuple(rect) for rect in blockers))
    if _blocked_cache["key"] != key:
        columns, rows = map_rect.width // TILE_SIZE, map_rect.height // TILE_SIZE
        blocked = set()
        for row in range(rows):
            for column in range(columns):
                tile = pygame.Rect(column * TILE_SIZE, row * TILE_SIZE, TILE_SIZE, TILE_SIZE)
                if tile.collidelist(blockers) != -1:
                    blocked.add((column, row))
        _blocked_cache["key"], _blocked_cache["blocked"] = key, blocked
    return _blocked_cache["blocked"]


def tile_of(map_rect, point):
    """The tile holding a map point, clamped to the map (so a point off the map gives the edge tile)."""
    columns, rows = map_rect.width // TILE_SIZE, map_rect.height // TILE_SIZE
    column = min(columns - 1, max(0, int(point[0] // TILE_SIZE)))
    row = min(rows - 1, max(0, int(point[1] // TILE_SIZE)))
    return column, row


def tile_centre(tile):
    return ((tile[0] + 0.5) * TILE_SIZE, (tile[1] + 0.5) * TILE_SIZE)


def find_tile_path(map_rect, blocked, start, goals):
    """The shortest path of tiles (8 directions, no cutting past blocked corners) from the start
    tile to any of the goal tiles, or None. The start and goal tiles always count as free."""
    columns, rows = map_rect.width // TILE_SIZE, map_rect.height // TILE_SIZE
    goals = set(goals)
    if not goals:
        return None

    def free(tile):
        return 0 <= tile[0] < columns and 0 <= tile[1] < rows and (tile not in blocked or tile in goals or tile == start)

    def heuristic(tile):
        return min(math.hypot(tile[0] - goal[0], tile[1] - goal[1]) for goal in goals) if len(goals) < 8 else 0.0

    came_from = {start: None}
    cost = {start: 0.0}
    queue = [(heuristic(start), 0.0, start)]
    while queue:
        _, tile_cost, tile = heapq.heappop(queue)
        if tile in goals:
            path = []
            while tile is not None:
                path.append(tile)
                tile = came_from[tile]
            return path[::-1]
        if tile_cost > cost[tile]:
            continue
        column, row = tile
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                if not dx and not dy:
                    continue
                neighbour = (column + dx, row + dy)
                if not free(neighbour):
                    continue
                if dx and dy and not (free((column + dx, row)) and free((column, row + dy))):
                    continue  # don't cut past a blocked corner
                new_cost = tile_cost + (1.4142 if dx and dy else 1.0)
                if new_cost < cost.get(neighbour, math.inf):
                    cost[neighbour] = new_cost
                    came_from[neighbour] = tile
                    heapq.heappush(queue, (new_cost + heuristic(neighbour), new_cost, neighbour))
    return None


def clear_line(map_rect, blocked, start, end, allowed=()):
    """True if the straight line between two map points crosses no blocked tile (except `allowed`)."""
    distance = math.hypot(end[0] - start[0], end[1] - start[1])
    steps = max(1, int(distance // ORC_LOS_STEP))
    for step in range(steps + 1):
        x = start[0] + (end[0] - start[0]) * step / steps
        y = start[1] + (end[1] - start[1]) * step / steps
        tile = (int(x // TILE_SIZE), int(y // TILE_SIZE))
        if map_rect.collidepoint(x, y) and tile in blocked and tile not in allowed:
            return False
    return True


def find_path(map_rect, blockers, start, goals, end=None):
    """Waypoints (map pixels) from `start` to the nearest goal tile: the tile path straightened
    wherever a straight line is free, ending at `end` (if given) or the goal tile's centre. None
    if no goal can be reached."""
    blocked = blocked_tiles(map_rect, blockers)
    start_tile = tile_of(map_rect, start)
    tiles = find_tile_path(map_rect, blocked, start_tile, goals)
    if tiles is None:
        return None
    points = [start] + [tile_centre(tile) for tile in tiles[1:]]
    if end is not None:
        points.append(end)
    allowed = {start_tile, tiles[-1]}
    waypoints = [points[0]]
    index = 0
    while index < len(points) - 1:
        # The furthest point still in a straight, free line from here.
        furthest = index + 1
        for later in range(len(points) - 1, index + 1, -1):
            if clear_line(map_rect, blocked, points[index], points[later], allowed):
                furthest = later
                break
        waypoints.append(points[furthest])
        index = furthest
    return waypoints[1:]


def ring_tiles(rect):
    """The tiles just outside a rect (touching its sides or corners): where an orc stands to hit it."""
    left, top = rect.left // TILE_SIZE - 1, rect.top // TILE_SIZE - 1
    right, bottom = (rect.right - 1) // TILE_SIZE + 1, (rect.bottom - 1) // TILE_SIZE + 1
    return [(column, row) for column in range(left, right + 1) for row in range(top, bottom + 1)
            if column in (left, right) or row in (top, bottom)]


def edge_tiles(map_rect):
    columns, rows = map_rect.width // TILE_SIZE, map_rect.height // TILE_SIZE
    return [(column, row) for column in range(columns) for row in range(rows)
            if column in (0, columns - 1) or row in (0, rows - 1)]


def off_map_point(map_rect, tile):
    """A point ORC_EDGE_OFFSET outside the map edge beside an edge tile."""
    x, y = tile_centre(tile)
    distances = {"left": x, "right": map_rect.right - x, "top": y, "bottom": map_rect.bottom - y}
    side = min(distances, key=distances.get)
    if side == "left":
        return (map_rect.left - ORC_EDGE_OFFSET, y)
    if side == "right":
        return (map_rect.right + ORC_EDGE_OFFSET, y)
    if side == "top":
        return (x, map_rect.top - ORC_EDGE_OFFSET)
    return (x, map_rect.bottom + ORC_EDGE_OFFSET)


def distance_to_rect(x, y, rect):
    dx = max(rect.left - x, 0, x - rect.right)
    dy = max(rect.top - y, 0, y - rect.bottom)
    return math.hypot(dx, dy)


def is_building(tower):
    return tower.tower_type in BUILDING_TYPES.values()


class Orc(Enemy):
    """A wild orc (see the module docstring). Modes: "raid" (to its building and hacking at it),
    "chase" (the soldier, for good) and "flee" (off the map, fighting back only while hit)."""

    reaches_town = False  # leaving the map doesn't hurt the town

    def __init__(self, sheet, start, target, rng):
        super().__init__(sheet, [start, start], enrage=0)
        self.speed = ENEMY_SPEED * ORC_SPEED_FACTOR
        self.rng = rng
        self.mode = "raid"
        self.target = target  # the building it raids
        self.hit_building = False  # it has hit its current building (so when that falls, it leaves)
        self.defending = False  # fleeing, but the soldier hit it: it fights back while he is close
        self.attack_target = None  # what the current swing is aimed at
        self.waypoints = []
        self.repath_time = 0.0  # seconds until a new path is planned
        self.exit_point = None  # where it leaves the map when fleeing

    def distance_to_exit(self):
        return math.inf  # not on a road: the soldier's bow prefers the enemies heading for the town

    def take_hit(self, damage, interrupts_attack=False, from_player=False):
        # Every sword hit is the soldier's; his arrows say so.
        if from_player or interrupts_attack:
            if self.mode == "raid":
                self.mode = "chase"
                self.repath_time = 0.0
            elif self.mode == "flee":
                self.defending = True
        super().take_hit(damage, interrupts_attack)

    def update(self, dt, player, towers=(), projectiles=None, map_rect=None, blockers=()):
        self.animation_time += dt * (self.speed / ENEMY_SPEED if self.state == "walk" else 1)
        animation_done = self.animation_time >= self.sheet.duration(self.state)
        if self.state == "death":
            if animation_done:
                self.removed = True
                self.died = True
            return

        self.update_mode(player, towers)
        if self.state == "attack" and not self.attack_hit_done:
            if int(self.animation_time * self.sheet.fps["attack"]) >= self.sheet.hit_frame:
                self.attack_hit_done = True
                self.land_hit(player)
        if self.state in ("hurt", "attack") and not animation_done:
            return
        if self.state == "attack":
            self.set_state("idle")
        if self.state == "idle" and self.animation_time < ENEMY_ATTACK_PAUSE:
            return

        target = self.next_attack(player)
        if target is not None:
            self.attack_target = target
            self.facing_right = target.x >= self.x
            self.set_state("attack")
            return
        if self.mode == "chase" and player.dead:
            if self.state != "idle":
                self.set_state("idle")
            return
        self.repath_time -= dt
        if self.repath_time <= 0 or not self.waypoints:
            self.plan(player, towers, map_rect, blockers)
        if not self.waypoints:
            if self.state != "idle":
                self.set_state("idle")
            return
        if self.state != "walk":
            self.set_state("walk")
        self.follow(self.speed * dt)

    def update_mode(self, player, towers):
        """Switch to chasing a nearby soldier, or to a new building or fleeing when its own is gone."""
        if self.mode == "raid":
            if not player.dead and math.hypot(player.x - self.x, player.y - self.y) <= ORC_NOTICE_RANGE:
                self.mode = "chase"
                self.repath_time = 0.0
                return
            if self.target is None or self.target.removed or not self.target.targetable or self.target not in towers:
                buildings = [tower for tower in towers if is_building(tower) and tower.targetable]
                if self.hit_building or not buildings:
                    self.start_fleeing()
                else:
                    self.target = self.rng.choice(buildings)
                    self.repath_time = 0.0

    def start_fleeing(self):
        self.mode = "flee"
        self.target = None
        self.waypoints = []
        self.repath_time = 0.0

    def next_attack(self, player):
        """What to swing at now, if anything is in reach."""
        player_close = not player.dead and math.hypot(player.x - self.x, player.y - self.y) <= ENEMY_ATTACK_RANGE
        if self.mode == "chase":
            return player if player_close else None
        if self.mode == "flee":
            if self.defending and player_close:
                return player
            self.defending = False  # he stepped away: it runs on
            return None
        if distance_to_rect(self.x, self.y, self.target.footprint) <= ENEMY_ATTACK_RANGE:
            return self.target
        return None

    def land_hit(self, player):
        """The swing's hit frame: the soldier or the building takes the damage if still in reach."""
        target = self.attack_target
        if target is player:
            if not player.dead and math.hypot(player.x - self.x, player.y - self.y) <= ENEMY_HIT_REACH:
                player.take_hit(self.damage)
                sound.play_combat_sound(self.sheet.hit_sound)
        elif target is not None and target.targetable and self.mode == "raid":
            if distance_to_rect(self.x, self.y, target.footprint) <= ENEMY_HIT_REACH:
                target.take_hit(self.damage)
                self.hit_building = True
                sound.play_combat_sound(self.sheet.hit_sound, (self.x, self.y))

    def plan(self, player, towers, map_rect, blockers):
        """A new path: to its building, to the soldier, or off the map."""
        if map_rect is None:
            return
        self.repath_time = ORC_CHASE_REPATH_TIME if self.mode == "chase" else ORC_REPATH_TIME
        start = (self.x, self.y)
        if self.mode == "raid":
            path = find_path(map_rect, blockers, start, ring_tiles(self.target.footprint))
        elif self.mode == "chase":
            path = find_path(map_rect, blockers, start, [tile_of(map_rect, (player.x, player.y))], end=(player.x, player.y))
        else:
            path = find_path(map_rect, blockers, start, edge_tiles(map_rect))
            if path is not None:  # empty if it already stands on an edge tile
                self.exit_point = off_map_point(map_rect, tile_of(map_rect, path[-1] if path else start))
                path.append(self.exit_point)
        if path is None:
            path = []
        if not map_rect.collidepoint(self.x, self.y) and self.mode != "flee":
            # Still outside the map (just arrived): walk straight in to the first tile.
            path = path or [tile_centre(tile_of(map_rect, start))]
        self.waypoints = path

    def follow(self, distance):
        """Move along the waypoints; fleeing, it leaves the game at the last one (off the map)."""
        while distance > 0 and self.waypoints:
            target_x, target_y = self.waypoints[0]
            dx, dy = target_x - self.x, target_y - self.y
            remaining = math.hypot(dx, dy)
            if dx:
                self.facing_right = dx > 0
            if remaining <= distance:
                self.x, self.y = target_x, target_y
                self.waypoints.pop(0)
                distance -= remaining
                if self.mode == "flee" and not self.waypoints and (self.x, self.y) == self.exit_point:
                    self.removed = True  # gone: no coin, no harm to the town
                    return
            else:
                self.x += dx / remaining * distance
                self.y += dy / remaining * distance
                distance = 0


class OrcSpawner:
    """While food tables or windmills stand, every ORC_SPAWN_TIME (random) seconds a raid of
    1 up to orc_cap(buildings) minus the orcs already out comes in from outside the map, each
    at its own random spot and after a random building. Fewer orcs are likelier."""

    def __init__(self, sheet, rng):
        self.sheet = sheet
        self.rng = rng
        self.time_until_raid = rng.uniform(*ORC_SPAWN_TIME)

    def update(self, dt, enemies, towers, map_rect, blockers):
        buildings = [tower for tower in towers if is_building(tower) and tower.targetable]
        if not buildings:
            return
        self.time_until_raid -= dt
        if self.time_until_raid > 0:
            return
        self.time_until_raid = self.rng.uniform(*ORC_SPAWN_TIME)
        room = orc_cap(len(buildings)) - sum(1 for enemy in enemies if isinstance(enemy, Orc) and not enemy.removed)
        if room <= 0:
            return
        count = self.rng.choices(range(1, room + 1), weights=[0.5 ** n for n in range(room)])[0]
        blocked = blocked_tiles(map_rect, blockers)
        for _ in range(count):
            target = self.rng.choice(buildings)
            start = self.entry_point(map_rect, blocked, target)
            if start is not None:
                enemies.append(Orc(self.sheet, start, target, self.rng))

    def entry_point(self, map_rect, blocked, target):
        """A random spot just outside the map, beside a free edge tile from which the building can be reached."""
        goals = ring_tiles(target.footprint)
        tiles = [tile for tile in edge_tiles(map_rect) if tile not in blocked]
        self.rng.shuffle(tiles)
        for tile in tiles[:20]:
            if find_tile_path(map_rect, blocked, tile, goals) is not None:
                return off_map_point(map_rect, tile)
        return None
