def main():
    # Pick the nearest blue object and put it down 6 cm to the left of where it was.
    home()
    objs = find("blue")
    if not objs:
        say("I cannot see a blue object.")
        return
    o = objs[0]
    if pick(o.x, o.y):
        place(o.x, o.y + 0.06)
    else:
        say("I could not pick it up.")
    home()
