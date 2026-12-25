"""Shared timeline for the Kashi trip reel (video + music). 100 BPM, times in beats."""
BPM = 100
BEAT = 60 / BPM
BEATS = 36
DUR = BEATS * BEAT          # 21.6 s
DROPS = [4, 22]             # beats
BREAK = (18, 22)
OUTRO = 32

# (start, end, source, motion, transition)
#  source: ("img", key, focus_box) | ("vid", key, start_s, speed) | ("trip",)
#  motion: z=(from,to) zoom, c=((x,y),(x,y)) centre 0..1, rot=degrees to level the horizon
C = ((.5, .5), (.5, .5))
SHOTS = [
    (0, 4, ("img", "shiva"), dict(z=(1.12, 1.55), c=((.45, .28), (.42, .36))), "cut"),
    (4, 6, ("vid", "road", 0.1, 1.0), dict(z=(1.25, 1.05), ramp=1), "hit"),
    (6, 8, ("vid", "road", 3.2, 1.25), dict(z=(1.05, 1.15)), "whipL"),
    (8, 9, ("img", "gold"), dict(z=(1.35, 1.5), c=((.3, .12), (.3, .08))), "zoom"),
    (9, 10, ("img", "pillars"), dict(z=(1.12, 1.05), c=((.5, .1), (.5, .2))), "whipR"),
    (10, 12, ("img", "durga"), dict(z=(1.45, 1.1), c=((.45, .38), (.5, .42)), ramp=1), "hit"),
    (12, 13, ("img", "flag"), dict(z=(1.04, 1.12), c=((.5, .1), (.5, .0))), "whipL"),
    (13, 14, ("img", "white"), dict(z=(1.3, 1.45), c=((.45, .1), (.45, .1))), "zoom"),
    (14, 15, ("img", "lane"), dict(z=(1.05, 1.14), c=((.5, .7), (.5, .6))), "cut"),
    (15, 16, ("img", "drapes"), dict(z=(1.14, 1.05), c=((.5, .6), (.5, .7))), "whipR"),
    (16, 17, ("img", "damru"), dict(z=(1.08, 1.16), c=((.7, .45), (.7, .55))), "cut"),
    (17, 18, ("img", "damru"), dict(z=(1.8, 1.95), c=((.68, .66), (.72, .66))), "zoom"),
    (18, 22, ("vid", "pond", 10.6, .5), dict(z=(1.24, 1.34), rot=6.0), "dissolve"),
    (22, 24, ("trip",), dict(), "hit"),
    (24, 25, ("vid", "night", 1.0, 1.6), dict(z=(1.15, 1.3), c=((.6, .1), (.6, .1))), "whipL"),
    (25, 26, ("img", "bell"), dict(z=(1.7, 1.9), c=((.62, .30), (.60, .30))), "zoom"),
    (26, 28, ("vid", "gods", 1.2, 1.2), dict(z=(1.05, 1.12)), "hit"),
    (28, 29, ("vid", "gods", 12.6, 1.0), dict(z=(1.05, 1.15)), "whipR"),
    (29, 30, ("img", "courtyard"), dict(z=(1.25, 1.05), c=((.58, .3), (.58, .5))), "zoom"),
    (30, 32, ("img", "shivling"), dict(z=(1.75, 1.35), c=((.62, .34), (.62, .32)), ramp=1), "hit"),
    # ends on exactly the framing the reel opens with -> seamless loop
    (32, 36, ("img", "shiva"), dict(z=(1.75, 1.12), c=((.42, .37), (.45, .28))), "dissolve"),
]
