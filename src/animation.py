"""Character sprite animations: loading strips, scaling to the level and drawing frames."""

import functools
import math
import os

import pygame

FRAME_SIZE = 100  # character animation strips are rows of 100 x 100 cells
# Every sprite on the map (characters, towers, decor, projectiles, drops, markers) is drawn this
# much bigger than the ground tiles: 1 sprite pixel = SPRITE_SCALE map pixels.
SPRITE_SCALE = 1.5
SCALE_CACHE_SIZE = 4  # scales remembered by @remember_scales (close-up and zoomed out, for two window sizes)


def remember_scales(set_scale):
    """Decorator for `set_scale(self, scale)` methods that build scaled images: the attributes a
    scale built are kept, so switching back to it (zooming in and out) is instant. The method
    must assign new objects (not change existing ones in place) and set `self.scale`."""

    @functools.wraps(set_scale)
    def wrapper(self, scale):
        if scale == self.scale:
            return
        cache = self.__dict__.setdefault("_scale_cache", {})
        if scale in cache:
            self.__dict__.update(cache[scale])
            return
        before = dict(self.__dict__)
        set_scale(self, scale)
        cache[scale] = {
            key: value
            for key, value in self.__dict__.items()
            if key != "_scale_cache" and (key not in before or before[key] is not value)
        }
        while len(cache) > SCALE_CACHE_SIZE:
            del cache[next(iter(cache))]

    return wrapper


class SpriteSheet:
    """All animations of one character, facing right in the source images.

    Frames are cropped to one shared box so `anchor` (the feet) is the same for
    every frame. Call `set_scale` with the level's scale before drawing.
    """

    def __init__(self, directory, animations, frame_anchor, pad_top=0):
        """`animations` maps name -> (file, frames per second). `pad_top` adds empty rows
        above the shared box (room for frames that are shifted up)."""
        self.fps = {name: fps for name, (_, fps) in animations.items()}

        strips = {}
        for name, (file_name, _) in animations.items():
            strip = pygame.image.load(os.path.join(directory, file_name)).convert_alpha()
            count = strip.get_width() // FRAME_SIZE
            strips[name] = [strip.subsurface((i * FRAME_SIZE, 0, FRAME_SIZE, FRAME_SIZE)) for i in range(count)]

        crop = None
        for frames in strips.values():
            for frame in frames:
                box = frame.get_bounding_rect()
                crop = box if crop is None else crop.union(box)
        crop = pygame.Rect(crop.x, crop.y - pad_top, crop.width, crop.height + pad_top)

        self.native_frames = {name: [f.subsurface(crop).copy() for f in strip] for name, strip in strips.items()}
        self.native_anchor = (frame_anchor[0] - crop.x, frame_anchor[1] - crop.y)
        self.width = crop.width
        self.scale = None
        self.frames = {}
        self.anchor = {}
        self.frame_times = {}  # name -> seconds per frame, for animations not played at a constant fps

    def set_frame_times(self, name, times):
        """Give each frame of an animation its own duration (seconds) instead of 1 / fps."""
        assert len(times) == self.frame_count(name)
        self.frame_times[name] = list(times)

    def frame_count(self, name):
        return len(self.native_frames[name])

    def duration(self, name):
        """Seconds one play-through of an animation takes."""
        if name in self.frame_times:
            return sum(self.frame_times[name])
        return self.frame_count(name) / self.fps[name]

    def frame_index(self, name, time, loop=True):
        count = self.frame_count(name)
        if name in self.frame_times:
            if loop:
                time %= self.duration(name)
            for index, frame_time in enumerate(self.frame_times[name]):
                if time < frame_time:
                    return index
                time -= frame_time
            return count - 1
        index = int(time * self.fps[name])
        return index % count if loop else min(index, count - 1)

    @remember_scales
    def set_scale(self, scale):
        """Scale every frame to the level's on-screen size (times SPRITE_SCALE), facing both ways."""
        if scale == self.scale:
            return
        self.scale = scale
        scale *= SPRITE_SCALE
        self.frames = {}
        for name, frames in self.native_frames.items():
            scaled = [
                pygame.transform.scale(f, (round(f.get_width() * scale), round(f.get_height() * scale)))
                for f in frames
            ]
            self.frames[(name, True)] = scaled
            self.frames[(name, False)] = [pygame.transform.flip(f, True, False) for f in scaled]

        anchor_x, anchor_y = self.native_anchor
        self.anchor = {True: (anchor_x * scale, anchor_y * scale), False: ((self.width - anchor_x) * scale, anchor_y * scale)}

    def placed_frame(self, view, position, name, index, facing_right):
        """One frame and the screen position of its top-left with its feet at `position` (map pixels)."""
        frame = self.frames[(name, facing_right)][index]
        screen_x, screen_y = view.to_screen(*position)
        anchor_x, anchor_y = self.anchor[facing_right]
        return frame, (round(screen_x - anchor_x), round(screen_y - anchor_y))

    def draw(self, screen, view, position, name, index, facing_right):
        """Draw one frame with its feet at `position` (map pixels)."""
        frame, topleft = self.placed_frame(view, position, name, index, facing_right)
        screen.blit(frame, topleft)


ROTATION_STEPS = 32  # rotated sprites (tower weapons, bolts, arrows) are rounded to this many directions


def angle_toward(dx, dy):
    """Counter-clockwise rotation (degrees) that turns an up-pointing sprite toward (dx, dy)."""
    return -math.degrees(math.atan2(dy, dx)) - 90


@functools.lru_cache(maxsize=1024)
def _rotated(image, step):
    return pygame.transform.rotate(image, step * 360 / ROTATION_STEPS)


def rotate_offset(dx, dy, angle):
    """An offset (map or screen pixels, y down) turned like `rotated` turns a sprite."""
    radians = math.radians(round(angle * ROTATION_STEPS / 360) * 360 / ROTATION_STEPS)
    cos, sin = math.cos(radians), math.sin(radians)
    return dx * cos + dy * sin, -dx * sin + dy * cos


def rotated(image, angle):
    """The image rotated about its centre, rounded to one of ROTATION_STEPS directions (cached)."""
    return _rotated(image, round(angle * ROTATION_STEPS / 360) % ROTATION_STEPS)
