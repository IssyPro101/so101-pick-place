"""The prompt that turns an instruction into a program. Built from api.py's docstrings so the two cannot drift apart."""
import inspect
import re

from . import api
from .config import ROOT
from .vision import colour_ranges

RULES = """\
You write a Python program that controls a robot arm (SO-101, one gripper, a fixed overhead camera). Reply with ONE
```python code block and nothing else.

The program must define `def main():`. It may only call the functions listed below, and `math`. No imports, no files,
no classes needed. Positions are metres in the robot's base frame: x forward from the base, y to the left, z up. The
arm can only reach about 0.10 to 0.30 m from its base.

Rules that keep the robot safe and the program correct:
- Call home() before every find(): the arm hides objects from the camera.
- Objects move when you pick them, so call find() again after each pick/place instead of reusing old positions.
- pick() returns True only if something is held. If it returns False, say so with say() and try again at most twice.
- If find() returns an empty list, say so with say() and stop; do not invent coordinates.
- Never loop without a bound (use `for` with a range, or a counter).
- Use say() to report what you found and did. Keep the program short and plain.
"""


def api_doc():
    out = []
    for n in api.PUBLIC:
        f = getattr(api, n)
        out.append(f"{n}{inspect.signature(f)}\n    " + inspect.getdoc(f).replace("\n", "\n    "))
    return "\n\n".join(out)


def example():
    return (ROOT / "programs" / "example_pick_and_place.py").read_text()


def system_prompt():
    return (f"{RULES}\nFunctions you can call:\n\n{api_doc()}\n\n"
            f"Colours find() understands: {', '.join(colour_ranges())}. Objects are only identified by colour.\n\n"
            f"Example of the style wanted:\n```python\n{example()}```\n")


def extract_code(reply):
    blocks = re.findall(r"```(?:python)?\n(.*?)```", reply, re.S)
    if not blocks:
        raise ValueError("the reply had no ```python code block")
    return blocks[0].strip() + "\n"
