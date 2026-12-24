"""Point clouds that turn in space and flow from one shape into the next."""

import math

import numpy as np

SPIN = math.radians(26)
FLOW = 1.9


def spread(points, count, rng):
    return points[rng.choice(len(points), count, replace=len(points) < count)]


def heart(count, rng):
    t = rng.uniform(0, 2 * math.pi, count * 6)
    x = 16 * np.sin(t) ** 3
    y = 13 * np.cos(t) - 5 * np.cos(2 * t) - 2 * np.cos(3 * t) - np.cos(4 * t)
    bend = rng.uniform(-1, 1, len(t))
    bend = np.sign(bend) * np.round(np.abs(bend) * 6) / 6
    size = np.cos(bend * math.pi / 2 * .97) ** .75
    cloud = np.stack([x * size / 16, -(y * size + 2.5 * size) / 16, np.sin(bend * math.pi / 2) * .52], 1)
    pace = np.hypot(48 * np.sin(t) ** 2 * np.cos(t), -13 * np.sin(t) + 10 * np.sin(2 * t) + 6 * np.sin(3 * t) + 4 * np.sin(4 * t))
    weight = pace * size + .3
    return cloud[rng.choice(len(cloud), count, replace=False, p=weight / weight.sum())] * [1, 1.02, 1]


def helix(count, rng):
    strand = int(count * .34)
    t = np.linspace(-1, 1, strand)
    turn = t * math.pi * 2.1
    one = np.stack([.42 * np.cos(turn), t * 1.18, .42 * np.sin(turn)], 1)
    two = one * [-1, 1, -1]
    rungs = 17
    left = count - 2 * strand
    y = np.repeat(np.linspace(-1, 1, rungs), math.ceil(left / rungs))[:left]
    along = np.tile(np.linspace(-.92, .92, math.ceil(left / rungs)), rungs)[:left]
    bars = np.stack([.42 * np.cos(y * math.pi * 2.1) * along, y * 1.18, .42 * np.sin(y * math.pi * 2.1) * along], 1)
    cloud = np.concatenate([one, two, bars]) + rng.normal(0, .012, (count, 3))
    return cloud * [1, .85, 1]


def brain(count, rng):
    way = rng.normal(size=(400_000, 3))
    way /= np.linalg.norm(way, axis=1)[:, None]
    x, y, z = way.T
    fold = (np.sin(7 * x + 3.1 * np.sin(4 * y + 1)) + np.sin(8 * y + 2.7 * np.sin(5 * x + 2 * z))
            + np.sin(6 * z + 2.5 * np.sin(5 * y - 2)))
    keep = (np.abs(fold) < .16) & (y < .42) & (np.abs(z) > .07)
    top = way[keep] * [1.12, .84, .80]
    top[:, 1] -= .1 + .10 * top[:, 0] ** 2 * np.sign(-top[:, 1])
    small = way[(np.abs(np.sin(17 * y)) < .22)][:60_000] * [.36, .25, .44] + [.66, .46, 0]
    t = rng.uniform(0, 1, 8000)
    a = rng.uniform(0, 2 * math.pi, 8000)
    stem = np.stack([.34 + .12 * t + .1 * np.cos(a), .36 + .62 * t, .1 * np.sin(a)], 1)
    parts = [spread(top, int(count * .80), rng), spread(small, int(count * .13), rng)]
    return np.concatenate([*parts, spread(stem, count - sum(map(len, parts)), rng)]) - [0, .08, 0]


def rocket(count, rng):
    def ring(size, y, radius):
        a = rng.uniform(0, 2 * math.pi, size)
        return np.stack([radius * np.cos(a), np.broadcast_to(y, size), radius * np.sin(a)], 1)

    body, nose, fins, bands = int(count * .30), int(count * .19), int(count * .16), int(count * .15)
    hull = ring(body, rng.uniform(-.55, .62, body), .25)
    t = rng.uniform(0, 1, nose) ** .8
    tip = ring(nose, -.55 - .62 * (1 - t), .25 * np.sqrt(np.clip(1 - (1 - t) ** 1.9, 0, 1)))
    belts = ring(bands, rng.choice([-.55, -.12, .3, .62], bands), .25)
    u, v = rng.uniform(0, 1, fins), rng.uniform(0, 1, fins)
    side = rng.integers(0, 4, fins) * math.pi / 2
    reach = .25 + .27 * u
    low = .30 + .34 * u + v * (.44 - .20 * u)
    fin = np.stack([reach * np.cos(side), low, reach * np.sin(side)], 1)
    fire = count - body - nose - fins - bands
    f = rng.uniform(0, 1, fire) ** 1.3
    flame = ring(fire, .68 + .62 * f, 1) * [1, 1, 1]
    flame[:, [0, 2]] *= (.2 * (1 - f) ** .7 * rng.uniform(.2, 1, fire))[:, None]
    cloud = np.concatenate([hull, tip, belts, fin, flame])
    return (cloud - [0, .1, 0]) * 1.04


def lock(count, rng):
    box, hoop = int(count * .62), int(count * .27)
    p = rng.uniform(-1, 1, (box, 3))
    edge = rng.integers(0, 3, box)
    side = np.where(rng.uniform(size=box) < .5, -1.0, 1.0)
    p[np.arange(box), edge] = side
    crisp = rng.uniform(size=box) < .45
    second = (edge + 1 + rng.integers(0, 2, box)) % 3
    p[crisp, second[crisp]] = np.sign(p[crisp, second[crisp]])
    case = p * [.66, .50, .27] + [0, .42, 0]
    a = rng.uniform(0, 2 * math.pi, hoop)
    s = rng.uniform(0, 1, hoop)
    arc = np.clip((s - .2) / .6, 0, 1) * math.pi
    drop = np.where(s < .2, .2 - s, np.where(s > .8, s - .8, 0)) * 1.4
    cx, cy = -.42 * np.cos(arc), -.38 - .42 * np.sin(arc) + drop
    out = .085 * np.cos(a)
    bow = np.stack([cx - out * np.cos(arc), cy - out * np.sin(arc), .085 * np.sin(a)], 1)
    rest = count - box - hoop
    r, a = np.sqrt(rng.uniform(0, 1, rest)) * .13, rng.uniform(0, 2 * math.pi, rest)
    hole = np.stack([r * np.cos(a), .34 + r * np.sin(a), np.full(rest, .29)], 1)
    slot = rng.uniform(size=rest) < .45
    hole[slot] = np.stack([rng.uniform(-.045, .045, slot.sum()), rng.uniform(.4, .68, slot.sum()), np.full(slot.sum(), .29)], 1)
    return np.concatenate([case, bow, hole])


SHAPES = {"heart": (heart, -.35, .5), "helix": (helix, 0, 1), "brain": (brain, -.35, .7),
          "rocket": (rocket, 0, 1), "lock": (lock, -.45, .45)}
LEAN = {"helix": math.radians(20), "rocket": math.radians(27)}


def clouds(count):
    """Every shape as the same number of points, ordered top to bottom so they pour into each other."""
    out = {}
    for i, (name, (make, *_)) in enumerate(SHAPES.items()):
        rng = np.random.default_rng(40 + i)
        cloud = make(count, rng)
        out[name] = cloud[np.argsort(cloud[:, 1] + rng.normal(0, .22, count))]
    return out


def smooth(t):
    t = np.clip(t, 0, 1)
    return t * t * t * (t * (6 * t - 15) + 10)


def pose(name, clock, scene):
    """Solid shapes swing in front of the viewer; round ones keep turning."""
    _, start, swing = SHAPES[name]
    if swing == 1:
        return SPIN * 1.35 * clock
    return start + swing * 2 * (clock / scene)


def turned(cloud, angle, lean=0):
    c, s = math.cos(angle), math.sin(angle)
    x, y, z = cloud.T
    x, z = x * c + z * s, -x * s + z * c
    return np.stack([x * math.cos(lean) - y * math.sin(lean), x * math.sin(lean) + y * math.cos(lean), z], 1)


def flight(count, loop):
    """Keyframe times in [0, 1] and, for each, every point's x, y (in units of the sculpture's radius)."""
    names = list(SHAPES)
    shapes, scene = clouds(count), loop / len(names)
    rng = np.random.default_rng(7)
    delay = np.linspace(0, .42, count) + rng.uniform(0, .10, count)
    swirl = rng.normal(0, 1, (count, 3)) * [.55, .30, .55]
    hold = scene - FLOW
    local = np.concatenate([np.linspace(0, hold, max(3, round(hold * 2.6)), endpoint=False), np.linspace(hold, scene, 11, endpoint=False)])
    times, frames = [], []
    for i, name in enumerate(names):
        after = names[(i + 1) % len(names)]
        for t in local:
            here = turned(shapes[name], pose(name, t, scene), LEAN.get(name, 0))
            if t > hold:
                part = smooth(((t - hold) / FLOW - delay) / .48)[:, None]
                there = turned(shapes[after], pose(after, t - scene, scene), LEAN.get(after, 0))
                here = here * (1 - part) + there * part + swirl * (np.sin(part * math.pi) ** 1.5)
            times.append((i * scene + t) / loop)
            frames.append(project(here))
    return np.array(times + [1.0]), np.array(frames + [frames[0]]), scene


def project(cloud, distance=4.2):
    depth = distance / (distance - cloud[:, 2])
    return cloud[:, :2] * depth[:, None]
