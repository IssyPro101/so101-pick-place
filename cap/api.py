"""The only functions a generated program can call. The docstrings are shown to the model verbatim, so keep them exact.

Positions are metres in the robot base frame: x forward from the base, y to the left, z up.
"""
import time

from .arm import CapError

_ctx = {}
PUBLIC = ["home", "find", "pick", "place", "open_gripper", "close_gripper", "holding", "wait", "say"]


def bind(arm, vision, log=print):
    _ctx.update(arm=arm, vision=vision, log=log)


def home():
    """Fold the arm out of the camera's view. Call this before every find(), because the arm hides objects from the camera."""
    _ctx["arm"].home()


def find(colour):
    """Look at the table and return a list of objects of this colour (strings like "red"), nearest the robot first.
    Each object has .x and .y (metres). The list is empty if none are visible."""
    objs = _ctx["vision"].find(colour)
    _ctx["log"](f"find({colour!r}) -> {[(round(o.x, 3), round(o.y, 3)) for o in objs]}")
    return objs


def pick(x, y):
    """Open the gripper, descend onto the point (x, y) on the table, close, and lift. Returns True if something is held
    afterwards, False if the gripper closed on nothing. Raises an error if the point is out of reach."""
    a = _ctx["arm"]
    hover = a.z_grasp + 0.07
    a.open_gripper()
    a.move_xyz(x, y, hover)
    a.move_xyz(x, y, a.z_grasp, speed=20)
    a.close_gripper()
    a.move_xyz(x, y, hover)
    ok = a.holding()
    _ctx["log"](f"pick({x:.3f}, {y:.3f}) -> {'holding' if ok else 'missed'}")
    return ok


def place(x, y, height=0.03):
    """Carry what is held to the point (x, y), lower it, and release. `height` is how far above the table (metres) the
    object is let go: the default suits a flat target, use about 0.06 to drop into a bowl. Returns nothing."""
    a = _ctx["arm"]
    z = a.z_grasp + height
    a.move_xyz(x, y, z + 0.05)
    a.move_xyz(x, y, z, speed=20)
    a.open_gripper()
    a.move_xyz(x, y, z + 0.05)
    _ctx["log"](f"place({x:.3f}, {y:.3f}, height={height})")


def open_gripper():
    """Open the gripper."""
    _ctx["arm"].open_gripper()


def close_gripper():
    """Close the gripper."""
    _ctx["arm"].close_gripper()


def holding():
    """True if the gripper is closed around something."""
    return _ctx["arm"].holding()


def wait(seconds):
    """Pause for this many seconds (at most 10)."""
    time.sleep(min(float(seconds), 10.0))


def say(message):
    """Print a message to the operator. Use it to report what you found and what you did."""
    _ctx["log"](f"say: {message}")
