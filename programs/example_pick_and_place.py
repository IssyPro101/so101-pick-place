def main():
    # Pick the nearest red object and put it down next to the nearest green one.
    home()
    reds = find("red")
    greens = find("green")
    if not reds:
        say("I cannot see a red object.")
        return
    if not greens:
        say("I cannot see a green object to put it by.")
        return
    target = greens[0]
    for attempt in range(2):
        if pick(reds[0].x, reds[0].y):
            break
        say("Missed, looking again.")
        home()
        reds = find("red")
        if not reds:
            say("The red object has gone.")
            return
    else:
        say("I could not pick it up.")
        return
    place(target.x + 0.05, target.y)
    home()
    say("Done.")
