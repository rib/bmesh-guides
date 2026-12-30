"""Explicit illustration topology; no dependency on Blender or mesh-kernel code."""

from dataclasses import dataclass
from itertools import combinations
from math import atan2, ceil, cos, degrees, dist, hypot, isfinite, sin, tau


@dataclass(frozen=True)
class Loop:
    id: str
    vertex: str
    edge: str
    face: str
    next: str
    prev: str


def extension_dashes(length):
    # Both ends of a measured extension must meet their anchors.
    count = max(2, round(length / 0.18))
    units = 3 * count - 1
    return [(3 * index / units, (3 * index + 2) / units) for index in range(count)]


def finite_number(value):
    try:
        return type(value) in (float, int) and isfinite(value)
    except OverflowError:
        return False


def finite_pair(value):
    return isinstance(value, list) and len(value) == 2 and all(map(finite_number, value))


def section_point(point, vertices, edges, positions):
    sources = point.keys() - {"id", "label", "offset", "mark"}
    if len(sources) != 1:
        raise ValueError(f"Supply one source for {point['id']}")
    source = sources.pop()
    spec = point[source]

    def anchor(name):
        if not isinstance(name, str) or name not in positions:
            raise ValueError(f"Expected an earlier point: {name}")
        return positions[name]

    def direction(start, end):
        dx, dy = end[0] - start[0], end[1] - start[1]
        length = hypot(dx, dy)
        if not length or not isfinite(length):
            raise ValueError("Expected a finite nonzero direction")
        return dx, dy, length

    def edge(name):
        if not isinstance(name, str) or not edges or name not in edges:
            raise ValueError(f"Unknown section edge: {name}")
        first, last = edges[name]
        return tuple(vertices[first][:2]), tuple(vertices[last][:2])

    def line(item):
        if isinstance(item, list) and len(item) == 2:
            start, end = map(anchor, item)
            dx, dy, _ = direction(start, end)
        elif isinstance(item, dict) and item.keys() in ({"edge"}, {"edge", "left"}, {"edge", "through"}):
            start, end = edge(item["edge"])
            dx, dy, length = direction(start, end)
            if "through" in item:
                start = anchor(item["through"])
            elif "left" in item:
                if not finite_number(item["left"]):
                    raise ValueError("Expected a signed offset")
                start = start[0] - dy / length * item["left"], start[1] + dx / length * item["left"]
        else:
            raise ValueError(f"Invalid supporting line: {item}")
        return start, dx, dy

    if source == "xy" and finite_pair(spec):
        return tuple(spec)
    if source == "vertex" and isinstance(spec, str) and spec in vertices:
        return tuple(vertices[spec][:2])
    if source == "meet" and isinstance(spec, list) and len(spec) == 2:
        (start, dx, dy), (other, ux, uy) = map(line, spec)
        determinant = dx * uy - dy * ux
        if not determinant or not isfinite(determinant):
            raise ValueError("Lines need a unique finite intersection")
        fraction = ((other[0] - start[0]) * uy - (other[1] - start[1]) * ux) / determinant
        return start[0] + fraction * dx, start[1] + fraction * dy
    if not isinstance(spec, dict):
        raise ValueError(f"Invalid {source} source for {point['id']}")
    if source == "slide" and spec.keys() == {"edge", "from", "distance"}:
        start, end = edge(spec["edge"])
        first, last = edges[spec["edge"]]
        if spec["from"] == last:
            start, end = end, start
        elif spec["from"] != first:
            raise ValueError("A slide must start at an endpoint")
        dx, dy, length = direction(start, end)
        distance = spec["distance"]
        if not finite_number(distance) or not 0 <= distance <= length:
            raise ValueError("Slide outside the edge")
        if distance == length:
            return end
        return start[0] + dx * (distance / length), start[1] + dy * (distance / length)
    if source == "foot" and spec.keys() in ({"point", "edge"}, {"point", "edge", "clamp"}):
        x, y = anchor(spec["point"])
        start, end = edge(spec["edge"])
        dx, dy, length = direction(start, end)
        clamp = spec.get("clamp", False)
        if type(clamp) is not bool:
            raise ValueError("Expected a boolean clamp")
        distance = (x - start[0]) * (dx / length) + (y - start[1]) * (dy / length)
        if not isfinite(distance):
            raise ValueError("Invalid projection")
        if clamp and not 0 < distance < length:
            return start if distance <= 0 else end
        return start[0] + distance * (dx / length), start[1] + distance * (dy / length)
    if source == "shift" and spec.keys() == {"point", "by"} and finite_pair(spec["by"]):
        x, y = anchor(spec["point"])
        return x + spec["by"][0], y + spec["by"][1]
    raise ValueError(f"Invalid {source} source for {point['id']}")


def section_points(section, vertices, edges=None):
    if not isinstance(section, dict) or not section.get("points"):
        raise ValueError("A section needs named points")
    ids = set()
    for group in ("points", "paths", "circles"):
        items = section.get(group, [])
        if not isinstance(items, list) or any(not isinstance(item, dict) for item in items):
            raise ValueError(f"Invalid section {group}")
        for item in items:
            identity = item.get("id")
            if not isinstance(identity, str) or not identity or identity in ids:
                raise ValueError(f"Missing or duplicate measurement ID: {identity}")
            ids.add(identity)

    positions = {}
    for point in section["points"]:
        identity = point["id"]
        position = section_point(point, vertices, edges, positions)
        if not all(map(finite_number, position)):
            raise ValueError(f"Invalid section coordinates: {identity}")
        positions[identity] = position
        if point.get("mark") not in (None, "ring", "cross"):
            raise ValueError(f"Unknown comparison mark: {identity}")
        if "label" in point or "offset" in point:
            if not isinstance(point.get("label"), str) or not point["label"].strip() or not finite_pair(point.get("offset")):
                raise ValueError(f"Invalid section label: {identity}")
    for path in section.get("paths", []):
        refs = path.get("points", [])
        if path.get("role") not in ("span", "guide", "extension"):
            raise ValueError(f"Unknown path role: {path['id']}")
        if not isinstance(refs, list) or len(refs) < 2 or any(
                not isinstance(ref, str) or ref not in positions for ref in refs):
            raise ValueError(f"Invalid path points: {path['id']}")
        if any(positions[a] == positions[b] for a, b in zip(refs, refs[1:])):
            raise ValueError(f"Zero-length leg: {path['id']}")
    for circle in section.get("circles", []):
        if not isinstance(circle.get("centre"), str) or circle["centre"] not in positions:
            raise ValueError(f"Missing circle centre: {circle['id']}")
        if not finite_number(circle.get("radius")) or circle["radius"] <= 0:
            raise ValueError(f"Invalid circle radius: {circle['id']}")
    return positions


def validate_section(settings, vertices, edges=None):
    if "heading" in settings and settings.get("layout") != "before_after":
        raise ValueError("A single section cannot have a heading")
    view = settings.get("view")
    if view != [0, 0, 1] or not all(map(finite_number, view)) or settings.get("camera_roll", 0) or (
            {"model_view", "model_rotation", "model_roll", "panels"} & settings.keys()):
        raise ValueError("A measured section needs an unrotated +Z view")
    size = settings.get("resolution")
    if not finite_pair(size) or not all(type(n) is int for n in size) or not 0 < size[0] <= size[1]:
        raise ValueError("Invalid section dimensions")
    for key in ("ortho_scale", "model_scale", "label_size"):
        if not finite_number(settings.get(key)) or settings[key] <= 0:
            raise ValueError(f"Invalid section {key}")
    if not finite_pair(settings.get("model_offset")):
        raise ValueError("Invalid section offset")
    if any(len(position) != 3 or not all(map(finite_number, position)) or position[2] != 0
           for position in vertices.values()):
        raise ValueError("Section vertices must lie in the XY plane")
    return section_points(settings.get("section"), vertices, edges)


def panel_heading(panel, key):
    heading = panel.get("heading", key.title())
    if not isinstance(heading, str) or not heading or not heading.isprintable() or heading != heading.strip():
        raise ValueError(f"Invalid {key} heading: {heading!r}")
    return heading


def vertex_name(panel, vertex):
    return panel.get("vertex_names", {}).get(vertex, vertex)


def validate_corner_placement(fixture):
    settings = fixture["presentation"]
    states = fixture.get("states", {})
    owners = [fixture, settings, states, *states.values(), *settings.get("panels", [])]
    if settings.get("layout") != "before_after":
        owners.extend(settings.get(key, {}) for key in ("before", "after"))
    if any("corner_values" in owner for owner in owners):
        raise ValueError("Corner values belong to individual before_after panels")


def validate_corner_values(panel, state, key):
    values = panel["corner_values"]
    if key not in ("before", "after") or not isinstance(values, dict):
        raise ValueError(f"Invalid corner value map in {key}")
    for member, record in values.items():
        if member not in state.loops or member not in panel["highlight_loops"]:
            raise ValueError(f"Expected a highlighted loop in {key}: {member}")
        if state.loops[member].face in panel.get("outline_faces", {}):
            raise ValueError(f"Corner {member} needs a filled face")
        if not isinstance(record, dict) or record.keys() != {"text", "offset"}:
            raise ValueError(f"Expected text and offset for {member}")
        text, offset = record["text"], record["offset"]
        if not isinstance(text, str) or not text or not text.isprintable() or text != text.strip():
            raise ValueError(f"Invalid corner text for {member}")
        if not finite_pair(offset) or not any(offset):
            raise ValueError(f"Invalid corner offset for {member}")


def validate_panel(panel, state, key):
    if "corner_values" in panel:
        validate_corner_values(panel, state, key)
    if "vertex_names" in panel:
        names = panel["vertex_names"]
        if key not in ("before", "after") or not isinstance(names, dict) or not names.keys() <= state.vertices.keys():
            raise ValueError(f"Invalid vertex name map in {key}")
        for vertex, name in names.items():
            if not isinstance(name, str) or not name or not name.isprintable() or name != name.strip():
                raise ValueError(f"Invalid name for vertex {vertex} in {key}")
    for domain, elements in (("vertex", state.vertices), ("edge", state.edges),
                             ("face", state.faces), ("loop", state.loops)):
        plural = "vertices" if domain == "vertex" else domain + "s"
        labels = f"{domain}_labels"
        for option in (labels, f"highlight_{plural}"):
            ids = panel[option] if option == labels else panel.get(option, [])
            if len(set(ids)) != len(ids) or not set(ids) <= elements.keys():
                raise ValueError(f"Invalid {key} {option}: {ids}")
    if panel.get("layout") == "mesh_outline" or "outline_faces" in panel:
        validate_outlines(panel, state)
    selected = panel["highlight_loops"]
    if not set(panel["loop_labels"]).issubset(selected):
        raise ValueError(f"Unmarked loop label in {key}")
    if "entry_edge" in panel:
        if state.radial_entries.get(panel["entry_edge"]) not in selected:
            raise ValueError(f"Missing marked entry in {key}")
        if len(panel.get("entry_offset", [])) != 2 or not any(panel["entry_offset"]):
            raise ValueError(f"Missing entry label offset in {key}")


def validate_frame(panel):
    view = panel.get("view")
    if not isinstance(view, list) or len(view) != 3 or not all(map(finite_number, view)) or not any(view):
        raise ValueError("Invalid display view")
    scale = panel.get("model_scale")
    frame = panel.get("ortho_scale")
    if (not finite_number(frame) or frame <= 0 or not finite_number(scale) or scale <= 0
            or not finite_number(panel.get("label_size")) or panel["label_size"] <= 0
            or not finite_pair(panel.get("model_offset"))):
        raise ValueError("Invalid display transform")


def project_vertices(panel, vertices):
    view, scale = panel["view"], panel["model_scale"]
    # Match the camera's up reference. Translation cancels in the separation tests.
    x, y, z = (v / hypot(*view) for v in view)
    axis = (z, 0, -x) if abs(z) > .99 else (-y, x, 0)
    right = tuple(v / hypot(*axis) for v in axis)
    a, b, c = right
    up = (y * c - z * b, z * a - x * c, x * b - y * a)
    return {v: tuple(scale * sum(i * j for i, j in zip(point, axis)) for axis in (right, up))
            for v, point in vertices.items()}


@dataclass(frozen=True)
class SpatialMark:
    points: tuple
    role: str = ""
    normal: tuple = ()
    degrees: float | None = None
    label: str = ""
    offset: tuple = ()


def dot(a, b):
    return sum(x * y for x, y in zip(a, b))


def cross(a, b):
    x, y, z = a
    u, v, w = b
    return y*w - z*v, z*u - x*w, x*v - y*u


def along(point, vector, factor):
    return tuple(x + factor * y for x, y in zip(point, vector))


def unit(vector):
    length = hypot(*vector)
    if not length or not isfinite(length):
        raise ValueError("Expected a nonzero finite direction")
    return tuple(value / length for value in vector)


def sweep_arc(centre, start, end, normal, radius):
    if not finite_number(radius) or radius <= 0:
        raise ValueError("Expected a positive sweep radius")
    first = along(start, centre, -1)
    last = along(end, centre, -1)
    axis = cross(first, last)
    if not all(map(isfinite, axis)) or not isfinite(dot(first, last)):
        raise ValueError("Nonfinite sweep")
    if not any(last):
        raise ValueError("A sweep needs a second ray")
    angle = atan2(hypot(*axis), dot(first, last))
    first = unit(first)
    if not angle:
        return (along(centre, first, radius),), 0.0
    if not any(axis):
        if abs(dot(first, normal)) > 1e-10:
            raise ValueError("Opposite rays need a perpendicular normal")
        axis = normal
    elif dot(axis, normal) < 0:
        axis = tuple(-x for x in axis)
        angle = tau - angle
    tangent = cross(unit(axis), first)
    reading = degrees(angle)
    count = ceil(reading / 5)
    points = tuple(along(along(centre, first, radius*cos(t)), tangent, radius*sin(t))
                   for t in (angle * i / count for i in range(count+1)))
    return points, reading


def skew_feet(first, second):
    a, u = first
    b, v = second
    # Independent normalization can round parallel directions apart.
    if not any(cross(u, v)):
        raise ValueError("Parallel lines have no unique nearest pair")
    u, v = unit(u), unit(v)
    axis = cross(u, v)
    divisor = dot(axis, axis)
    if not divisor or not isfinite(divisor):
        raise ValueError("Parallel lines have no unique nearest pair")
    separation = along(b, a, -1)
    return (along(a, u, dot(cross(separation, v), axis) / divisor),
            along(b, v, dot(cross(separation, u), axis) / divisor))


def spatial_model(items, vertices):
    """Resolve the construction in 3D before choosing any drawing plane."""
    marks = {}

    def vector(values):
        if not isinstance(values, (tuple, list)) or len(values) != 3 or not all(map(finite_number, values)):
            raise ValueError("Expected three finite coordinates")
        return tuple(values)

    def point(name):
        if (not isinstance(name, str) or name not in marks
                or marks[name].degrees is not None or len(marks[name].points) != 1):
            raise ValueError(f"Expected an earlier spatial point: {name}")
        return marks[name].points[0]

    def array(value, length):
        if not isinstance(value, list) or len(value) != length:
            raise ValueError(f"Expected {length} entries")
        return value

    def line(record):
        anchor, direction = array(record, 2)
        return point(anchor), vector(direction)

    def add(name, mark):
        if not isinstance(name, str) or not name.strip() or name in marks:
            raise ValueError(f"Missing or duplicate spatial ID: {name}")
        for position in mark.points:
            vector(position)
        marks[name] = mark

    for position in vertices.values():
        vector(position)
    if not isinstance(items, list) or not items:
        raise ValueError("Expected spatial measurements")
    for item in items:
        if not isinstance(item, dict):
            raise ValueError("Expected a spatial record")
        identity = item.get("id")
        keys = item.keys() - {"id", "label", "offset"}
        style = item.get("mark", "")
        label = item.get("label", "")
        normal = ()
        angle = None
        if "mark" in keys:
            if style not in ("ring", "cross", "square") or not keys & {"vertex", "xyz", "drop"}:
                raise ValueError("Expected a symbol on a spatial point")
            keys.remove("mark")
        if keys == {"vertex"} and isinstance(item["vertex"], str) and item["vertex"] in vertices:
            points = (vector(vertices[item["vertex"]]),)
        elif keys == {"xyz"}:
            points = (vector(item["xyz"]),)
        elif keys in ({"drop", "normal"}, {"drop", "normal", "height"}):
            source, origin = map(point, array(item["drop"], 2))
            normal = unit(vector(item["normal"]))
            foot = along(source, normal, -dot(along(source, origin, -1), normal))
            points = (foot,)
            if "height" in keys:
                if item["height"] is not True or "label" in item:
                    raise ValueError("Use height: true alone to label the drop")
                label = f"z = {foot[2]:.4f}"
        elif keys == {"skew", "other"}:
            first, second = skew_feet(*map(line, array(item["skew"], 2)))
            add(item["other"], SpatialMark((second,), "cross"))
            style, points = "ring", (first,)
        elif keys == {"sweep", "normal", "radius"}:
            if "label" in item:
                raise ValueError("Sweep labels use the computed angle")
            normal = unit(vector(item["normal"]))
            points, angle = sweep_arc(*map(point, array(item["sweep"], 3)), normal, item["radius"])
            style = "sweep"
            label = f"{angle:.1f}°"
        elif keys in ({"segment", "role"}, {"segment", "role", "length"}):
            start, end = map(point, array(item["segment"], 2))
            direction = unit(along(end, start, -1))
            style = item["role"]
            if style not in ("dash", "ray", "line", "span"):
                raise ValueError("Unknown spatial segment style")
            if "length" in keys:
                length = item["length"]
                if style != "ray" or not finite_number(length) or length <= 0:
                    raise ValueError("Expected a positive ray length")
                end = along(start, direction, length)
            points = (start, end)
        else:
            raise ValueError(f"Invalid spatial source: {identity}")
        if label or "label" in item or "offset" in item:
            if (not isinstance(label, str) or not label.strip() or not label.isprintable()
                    or not finite_pair(item.get("offset"))):
                raise ValueError(f"Invalid spatial label: {identity}")
        add(identity, SpatialMark(points, style, normal, angle, label, tuple(item.get("offset", ()))))
    return marks


@dataclass(frozen=True)
class SpatialStroke:
    role: str
    coordinates: tuple
    material: str
    width: float
    depth: float
    part: int = 0


def spatial_strokes(mark, points):
    """Put strokes and direction cues in the camera plane."""
    role = mark.role
    if role in ("line", "ray", "span", "dash"):
        start, end = points
        if role == "dash":
            delta = along(end, start, -1)
            for part, interval in enumerate(extension_dashes(dist(start, end))):
                xy = tuple(along(start, delta, t) for t in interval)
                yield SpatialStroke(role, xy, "ink", .017, 3.1, part)
        else:
            material, width = ("cycle", .033) if role == "span" else ("muted", .019)
            yield SpatialStroke(role, points, material, width, 3.1)
    elif role == "sweep" and mark.degrees:
        yield SpatialStroke(role, points, "cycle", .022, 3.25)
        end = points[-1]
        dx, dy = unit(along(end, points[-2], -1))
        base = along(end, (dx, dy), -.15)
        yield SpatialStroke("tip", (along(base, (-dy, dx), .08), end, along(base, (-dy, dx), -.08)),
                            "cycle", .025, 3.3)
    elif role == "cross":
        for part, dy in enumerate((.1, -.1)):
            xy = tuple(along(points[0], (.1, dy), i) for i in (-1, 1))
            yield SpatialStroke(role, xy, "ink", .024, 3.7, part)
    elif role == "ring":
        xy = tuple(along(points[0], (cos(i*tau/64), sin(i*tau/64)), .15) for i in range(65))
        yield SpatialStroke(role, xy, "ink", .024, 3.7)
    elif role == "square":
        xy = tuple(along(points[0], delta, .09) for delta in ((1, 1), (-1, 1), (-1, -1), (1, -1), (1, 1)))
        yield SpatialStroke(role, xy, "ink", .019, 3.7)


def spatial_drawing(panel, vertices):
    validate_frame(panel)
    unit(panel["view"])
    for name, mark in spatial_model(panel["spatial"], vertices).items():
        xy = project_vertices(panel, dict(enumerate(mark.points)))
        points = tuple(along(point, panel["model_offset"], 1) for point in xy.values())
        if any(not all(map(isfinite, position)) for position in points):
            raise ValueError(f"Nonfinite projected mark: {name}")
        if mark.role == "dash" and dist(*points) > 2 * panel["ortho_scale"]:
            raise ValueError(f"Dashed line outside the frame: {name}")
        if any(dist(a, b) < 1e-8 for a, b in zip(points, points[1:])):
            raise ValueError(f"Collapsed spatial stroke: {name}")
        anchor = points[len(points)//2]
        if mark.label and not all(map(isfinite, along(anchor, mark.offset, 1))):
            raise ValueError(f"Nonfinite spatial label: {name}")
        yield name, mark, anchor, spatial_strokes(mark, points)


@dataclass(frozen=True)
class DetailMark:
    role: str
    ids: tuple
    source: tuple
    points: tuple
    label: str = ""
    offset: tuple = ()
    degrees: float | None = None

    @property
    def anchor(self):
        return self.points[len(self.points)//2]


def detail_strokes(mark):
    if mark.role == "arc":
        yield SpatialStroke("arc", mark.points, "radial_next", .033, 3.5)
    elif mark.role == "span":
        yield SpatialStroke("span", mark.points, "cycle", .025, 3.22)
    else:
        yield from spatial_strokes(mark, mark.points)


def detail_records(items):
    records = {}
    if not isinstance(items, list) or not items:
        raise ValueError("Expected a nonempty list of detail records")
    for record in items:
        name = record.get("id") if isinstance(record, dict) else None
        if not isinstance(name, str) or not name.isprintable() or not name or name.strip() != name or name in records:
            raise ValueError(f"Invalid or repeated detail ID: {name}")
        records[name] = record
    return records


def detail_model(detail):
    points = detail_records(detail["points"])
    segments = detail_records(detail["segments"])
    if segments.keys() & points.keys():
        raise ValueError("A segment and a point cannot share an ID")
    xy = {}
    for name, item in points.items():
        if "xy" in item:
            if item.keys() != {"id", "xy"} or not finite_pair(item["xy"]):
                raise ValueError(f"Invalid position: {name}")
            xy[name] = tuple(item["xy"])
    used = set()
    for name, segment in segments.items():
        ends = segment["ends"]
        if (segment.keys() != {"id", "ends", "role"} or segment["role"] not in ("line", "extension", "span")
                or not isinstance(ends, list) or len(ends) != 2 or not all(end in xy for end in ends)):
            raise ValueError(f"Expected a segment between two known points: {name}")
        a, b = (xy[end] for end in ends)
        unit(along(b, a, -1))
        if frozenset((a, b)) in used:
            raise ValueError(f"Duplicate segment: {name}")
        used.add(frozenset((a, b)))
    for name in points.keys() - xy.keys():
        item = points[name]
        fraction = item["fraction"]
        if item.keys() != {"id", "along", "fraction"} or not finite_number(fraction) or not 0 < fraction < 1:
            raise ValueError(f"Invalid interpolation: {name}")
        a, b = (xy[end] for end in segments[item["along"]]["ends"])
        xy[name] = along(a, along(b, a, -1), fraction)
    return xy, segments, points


def detail_arc(view, marks, xy, origin):
    angle = view["angle"]
    radius, rays = angle["radius"], angle["rays"]
    if (angle.keys() != {"rays", "radius", "offset"} or not finite_pair(angle["offset"])
            or not isinstance(rays, list) or len(rays) != 2 or not finite_number(radius) or radius <= 0):
        raise ValueError("Expected a pair of rays and a positive angle radius")
    anchor = view["anchor"]
    directions = []
    for name in rays:
        ray = marks[name]
        if len(ray.ids) != 2 or ray.ids[0] != anchor or ray.source[0] != xy[anchor] or dist(*ray.points) < radius:
            raise ValueError("Both displayed rays must reach the arc from its centre")
        directions.append(along(xy[ray.ids[1]], xy[anchor], -1))
    first, last = directions
    determinant = first[0]*last[1] - first[1]*last[0]
    product = dot(first, last)
    if not determinant or not isfinite(determinant) or not isfinite(product):
        raise ValueError("Expected two noncollinear rays")
    turn = atan2(determinant, product)
    reading = degrees(abs(turn))
    # Avoid a different sample count when translating a whole-degree angle.
    count = ceil(reading + 1e-10)
    if not reading:
        raise ValueError("Unresolvable angle")
    start = atan2(first[1], first[0])
    arc = tuple(along(origin, (cos(t), sin(t)), radius) for t in (start + turn*i/count for i in range(count+1)))
    label = f'{view["id"]} = ' + f"{reading:.2f}".rstrip("0").rstrip(".") + "°"
    return DetailMark("arc", (anchor, *rays), (xy[anchor],), arc, label, tuple(angle["offset"]), reading)


def detail_panel(view, xy, segments, points, shift, overview):
    scale, anchor = view["scale"], view["anchor"]
    if (view.keys() - {"id", "origin", "anchor", "scale", "paths", "marks", "angle"}
            or not finite_pair(view["origin"]) or not finite_number(scale) or scale <= 0):
        raise ValueError("Expected an origin and a positive uniform scale")
    origin = along(view["origin"], (0, 1), shift)

    def project(point):
        return along(origin, along(point, xy[anchor], -1), scale)

    marks = {}
    visible = set()
    limits = {}
    paths = detail_records(view["paths"])
    for name, item in paths.items():
        segment = segments[name]
        ends = tuple(segment["ends"])
        crop = item.get("crop", [0, 1])
        if (not finite_pair(crop) or not 0 <= crop[0] < crop[1] <= 1 or (not overview and crop != [0, 1])
                or (overview and (name not in overview or ends[0] != anchor or crop[0] != 0))):
            raise ValueError(f"Invalid crop or missing overview path: {name}")
        label = item.get("label", "")
        fields = {"id", "crop"}
        if "label" in item:
            if (not isinstance(label, str) or not label or not label.isprintable() or label.strip() != label
                    or not finite_pair(item["offset"])):
                raise ValueError(f"Expected a label and an offset: {name}")
            fields.update(("label", "offset"))
        if item.keys() - fields:
            raise ValueError("Invalid path fields")
        a, b = (xy[end] for end in ends)
        source = tuple(along(a, along(b, a, -1), t) if t < 1 else b for t in crop)
        role = "dash" if segment["role"] == "extension" else segment["role"]
        marks[name] = DetailMark(role, ends, source, tuple(map(project, source)), label, tuple(item.get("offset", ())))
        limits[name] = crop[1]
        visible.add(ends[0])
        if crop[1] == 1:
            visible.add(ends[1])

    for name, item in detail_records(view["marks"]).items():
        if (item.keys() != {"id", "mark", "offset"} or not finite_pair(item["offset"])
                or item["mark"] not in ("ring", "cross")):
            raise ValueError(f"Expected a ring or cross and an offset: {name}")
        if name not in visible:
            point = points[name]
            if "along" not in point or point["fraction"] > limits.get(point["along"], 0):
                raise ValueError(f"Point outside the selected paths: {name}")
        marks[name] = DetailMark(item["mark"], (name,), (xy[name],), (project(xy[name]),), name, tuple(item["offset"]))
    if anchor not in marks or (overview and anchor not in overview):
        raise ValueError("Show the same origin point in the overview and detail")
    if "angle" in view:
        marks[view["id"]] = detail_arc(view, marks, xy, origin)
    return marks


def validate_detail_placement(fixture):
    settings = fixture["presentation"]
    states = fixture.get("states", {})
    owners = [fixture, settings, states, *states.values(), *settings.get("panels", []),
              settings.get("before", {}), settings.get("after", {})]
    if any("detail" in owner for owner in owners):
        raise ValueError("Detail records require the linked_detail presentation")


def linked_views(fixture):
    """Resolve cropped segments and angle measurements in one coordinate system."""
    try:
        settings = fixture["presentation"]
        if (fixture.keys() - {"id", "scene", "source", "vertices", "edges", "faces", "presentation", "render_filenames"}
                or fixture["vertices"] != {} or fixture["edges"] != [] or fixture["faces"] != []):
            raise ValueError("A linked detail uses an empty mesh")
        if settings.keys() != {"layout", "view", "resolution", "ortho_scale", "label_size", "detail"}:
            raise ValueError("Use one fixed linked detail camera")
        size, height = settings["resolution"], settings["ortho_scale"]
        if (settings["layout"] != "linked_detail" or settings["view"] != [0, 0, 1]
                or not all(map(finite_number, settings["view"])) or not finite_pair(size)
                or not all(type(n) is int for n in size) or not 4 <= size[0] <= size[1] <= 65536
                or not finite_number(height) or not .001 <= height <= 1e4
                or not finite_number(settings["label_size"]) or not 0 < settings["label_size"] <= height):
            raise ValueError("Expected a portrait or square XY construction")
        detail = settings["detail"]
        if detail.keys() != {"points", "segments", "views"}:
            raise ValueError("Expected one planar construction and its views")
        xy, segments, points = detail_model(detail)
        views = detail_records(detail["views"])
        if (len(views) < 2 or next(iter(views)) != "overview" or views.keys() & (xy.keys() | segments.keys())):
            raise ValueError("Expected an overview followed by named details")
        result = {}
        band = height/len(views)
        for index, (name, view) in enumerate(views.items()):
            shift = height/2 - (index+.5)*band
            marks = detail_panel(view, xy, segments, points, shift, result.get("overview"))
            if index and view["scale"] <= views["overview"]["scale"]:
                raise ValueError("A detail must enlarge the overview")
            for mark in marks.values():
                coords = mark.points
                if mark.label:
                    coords += (along(mark.anchor, mark.offset, 1),)
                if any(not (abs(x) <= height*size[0]/size[1]/2 and abs(y-shift) <= band/2) for x, y in coords):
                    raise ValueError(f"Out of frame or nonfinite: {mark.ids}")
                if any(dist(a, b) < 1e-8 for a, b in zip(mark.points, mark.points[1:])):
                    raise ValueError(f"Collapsed path: {mark.ids}")
            result[name] = marks
        return result
    except (KeyError, TypeError, AttributeError, OverflowError) as exc:
        raise ValueError(f"Invalid linked detail: {exc}") from exc


def validate_outlines(panel, state):
    layout = panel.get("layout")
    if layout not in ("before_after", "mesh_outline"):
        raise ValueError("Use outline_faces on a mesh_outline view or a before_after panel")
    if layout == "mesh_outline" and {"before", "after", "moved_vertices", "heading", "panels"} & panel.keys():
        raise ValueError("A single outline has no panel settings")
    if {"model_view", "model_rotation", "model_roll", "camera_roll", "display_groups", "section",
            "highlight_overlay"} & panel.keys():
        raise ValueError("Outlines need a fixed view and complete edges")
    size = panel.get("resolution")
    if not finite_pair(size) or not all(type(n) is int for n in size) or not 0 < size[0] <= size[1]:
        raise ValueError("Invalid outline dimensions")
    validate_frame(panel)
    outlines = panel.get("outline_faces")
    if not isinstance(outlines, dict) or not outlines or not outlines.keys() <= state.faces.keys():
        raise ValueError("Expected one or more known outline faces")
    projected = project_vertices(panel, state.vertices)
    for face, records in outlines.items():
        boundary = state.faces[face]
        if not isinstance(records, dict) or records.keys() != set(boundary):
            raise ValueError(f"Supply one inset per loop on {face}")
        if not records.keys() <= set(panel.get("highlight_loops", [])):
            raise ValueError(f"Highlight every loop on {face}")
        starts = {}
        for member, record in records.items():
            if not isinstance(record, dict) or record.keys() != {"offset", "tip"}:
                raise ValueError(f"Missing or extra inset field: {member}")
            offset, tip = record["offset"], record["tip"]
            if not finite_pair(offset) or not any(offset) or not finite_number(tip) or not 0 < tip < 1:
                raise ValueError(f"Invalid inset: {member}")
            vertex = state.loops[member].vertex
            start = tuple(a + b for a, b in zip(projected[vertex], offset))
            if any(dist(start, point) <= dist(start, projected[vertex]) for v, point in projected.items() if v != vertex):
                raise ValueError(f"Inset must be closest to {vertex}: {member}")
            starts[member] = start
        for member in boundary:
            loop = state.loops[member]
            source = projected[loop.vertex]
            target = projected[state.loops[loop.next].vertex]
            if dist(source, target) < 1e-8 or sum(
                    (b - a) * (d - c) for a, b, c, d in zip(source, target, starts[member], starts[loop.next])) <= 0:
                raise ValueError(f"Collapsed or reversed inset side: {member}")


def display_positions(panel, vertices):
    """Return offsets and projected positions before the shared panel translation."""
    groups = panel.get("display_groups")
    if not isinstance(groups, list) or not groups:
        raise ValueError("Expected display groups in the panel")
    validate_frame(panel)
    frame = panel["ortho_scale"]
    projected = project_vertices(panel, vertices)
    offsets = {}
    sources = {}
    for group in groups:
        identity = group.get("id") if isinstance(group, dict) else None
        if not isinstance(identity, str) or not identity.strip() or identity in sources:
            raise ValueError(f"Missing or duplicate display group: {identity}")
        if "label" in group or "label_offset" in group:
            if (not isinstance(group.get("label"), str) or not group["label"].strip()
                    or not finite_pair(group.get("label_offset"))):
                raise ValueError(f"Invalid display label: {identity}")
        members = group.get("members")
        if not isinstance(members, list) or not members:
            raise ValueError(f"Missing display members: {identity}")
        moved = False
        for member in members:
            v = member.get("vertex") if isinstance(member, dict) else None
            if not isinstance(v, str) or v not in vertices or v in offsets:
                raise ValueError(f"Missing or duplicate display vertex: {v}")
            if not finite_pair(member.get("offset")) or any(abs(d) > frame for d in member["offset"]):
                raise ValueError(f"Invalid display offset: {v}")
            delta = tuple(member["offset"])
            if "bend" in member:
                bend = member["bend"]
                if (not any(delta) or not finite_pair(bend) or any(abs(d) > frame for d in bend)
                        or hypot(*bend) <= .14 or dist(bend, delta) <= .08):
                    raise ValueError(f"Invalid correspondence bend: {v}")
            offsets[v] = delta
            moved = moved or any(delta)
            if dist(projected[v], sources.setdefault(identity, projected[v])) > 1e-5:
                raise ValueError(f"Different projected sources: {identity}")
        if not moved:
            raise ValueError(f"Stationary display group: {identity}")
    for first, second in combinations(sources.values(), 2):
        if dist(first, second) < .32:
            raise ValueError("Overlapping display sources")
    displayed = {v: tuple(i + j for i, j in zip(point, offsets.get(v, (0, 0))))
                 for v, point in projected.items()}
    for v, delta in offsets.items():
        if any(dist(displayed[v], point) < .16 for w, point in displayed.items() if w != v):
            raise ValueError(f"Overlapping displayed vertices at {v}")
        if any(delta) and any(dist(displayed[v], centre) < .24 for centre in sources.values()):
            raise ValueError(f"Displayed point touches a source: {v}")
    return offsets, displayed


def pair_states(fixture):
    validate_corner_placement(fixture)
    settings = fixture["presentation"]
    size = settings.get("resolution")
    if ("panels" in settings or not finite_pair(size) or not all(type(n) is int for n in size)
            or not 0 < size[0] <= size[1]):
        raise ValueError("A pair needs one square or portrait frame")
    if "heading" in settings:
        raise ValueError("Headings belong to individual panels")
    if "section" in settings:
        raise ValueError("Put measurements in the panel that owns them")
    if "display_groups" in settings:
        raise ValueError("Display groups belong to individual panels")
    if any("outline_faces" in item for item in (fixture, settings, *fixture["states"].values())):
        raise ValueError("Outlines belong to individual panels")
    if any("vertex_names" in item for item in (fixture, settings, *fixture["states"].values())):
        raise ValueError("Vertex names belong to individual panels")
    outlining = any("outline_faces" in settings[key] for key in ("before", "after"))
    displacing = any("display_groups" in settings[key] for key in ("before", "after"))
    offsets = {}
    measured = any("section" in settings[key] for key in ("before", "after"))
    rotations = {"model_view", "model_rotation", "model_roll", "camera_roll"}
    if any("spatial" in owner for owner in (fixture, settings, *fixture["states"].values())):
        raise ValueError("Spatial marks belong to individual panels")
    spatial = any("spatial" in settings[key] for key in ("before", "after"))
    if spatial and (settings.get("layout") != "before_after" or displacing or measured
                    or rotations & settings.keys()):
        raise ValueError("Spatial pairs need one fixed frame without display groups or sections")
    if outlining and (displacing or measured or rotations & settings.keys()):
        raise ValueError("Outline pairs need a fixed view without measurements or display groups")
    if displacing and (measured or rotations & settings.keys()):
        raise ValueError("Use display groups without measurements or rotation")
    declared = settings.get("moved_vertices", [])
    if (not isinstance(declared, list) or any(not isinstance(v, str) or not v.strip() for v in declared)
            or len(set(declared)) != len(declared)):
        raise ValueError("moved_vertices must be a list of unique nonblank vertex IDs")
    if declared:
        if rotations & settings.keys():
            raise ValueError("Moving vertices require a shared view without rotation")
        validate_frame(settings)
    states = {key: Topology(fixture["states"][key]) for key in ("before", "after")}
    for key, state in states.items():
        panel = settings[key]
        if {"view", "model_scale", "model_offset", "resolution", "ortho_scale"} & panel.keys():
            raise ValueError(f"Use shared framing for {key}")
        if "moved_vertices" in panel or "moved_vertices" in fixture["states"][key]:
            raise ValueError("Declare moved_vertices once in the shared presentation")
        if (spatial or measured or displacing or declared or outlining) and rotations & panel.keys():
            raise ValueError(f"Use the same frame in {key}")
        if "section" in panel:
            validate_section(settings | panel, state.vertices, state.edges)
        if "spatial" in panel:
            for _, _, _, strokes in spatial_drawing(settings | panel, state.vertices):
                for stroke in strokes:
                    if any(not all(map(isfinite, xy)) for xy in stroke.coordinates):
                        raise ValueError("Nonfinite spatial stroke")
        panel_heading(panel, key)
        validate_panel(settings | panel if "outline_faces" in panel else panel, state, key)
        offsets[key] = {}
        if "display_groups" in panel:
            offsets[key], _ = display_positions(settings | panel, state.vertices)
    before, after = states["before"].vertices, states["after"].vertices
    shared = before.keys() & after.keys()
    moved = {vertex for vertex in shared if before[vertex] != after[vertex]}
    if missing := moved.difference(declared):
        raise ValueError(f"Shared vertex moved: {min(missing)}")
    if extra := set(declared) - moved:
        raise ValueError(f"Expected a moving shared vertex: {min(extra)}")
    for vertex in shared:
        if offsets["before"].get(vertex, (0, 0)) != offsets["after"].get(vertex, (0, 0)):
            raise ValueError(f"Shared vertex changed display offset: {vertex}")
    return states


class Topology:
    def __init__(self, specification):
        self.vertices = dict(specification["vertices"])
        self.edges = {}
        self.faces = {}
        self.loops = {}
        self.disks = {vertex: [] for vertex in self.vertices}
        self.radials = {}
        for edge in specification["edges"]:
            identity = edge["id"]
            endpoints = tuple(edge["vertices"])
            if identity in self.edges or len(endpoints) != 2:
                raise ValueError(f"Invalid or duplicate edge: {identity}")
            if endpoints[0] == endpoints[1] or any(vertex not in self.vertices for vertex in endpoints):
                raise ValueError(f"Invalid endpoints: {identity}")
            self.edges[identity] = endpoints
            self.radials[identity] = []
            for vertex in endpoints:
                self.disks[vertex].append(identity)
        for face in specification["faces"]:
            identity = face["id"]
            vertices, edges, loops = face["vertices"], face["edges"], face["loops"]
            if identity in self.faces or len(vertices) < 3 or not (len(vertices) == len(edges) == len(loops)):
                raise ValueError(f"Invalid or duplicate face: {identity}")
            if len(set(loops)) != len(loops):
                raise ValueError(f"Duplicate face-loop identity: {identity}")
            self.faces[identity] = tuple(loops)
            for index, loop_id in enumerate(loops):
                if loop_id in self.loops:
                    raise ValueError(f"Duplicate loop: {loop_id}")
                endpoints = self.edges.get(edges[index])
                if endpoints is None or set(endpoints) != {vertices[index], vertices[(index + 1) % len(vertices)]}:
                    raise ValueError(f"Loop-edge endpoint mismatch: {loop_id}")
                self.loops[loop_id] = Loop(loop_id, vertices[index], edges[index], identity,
                                          loops[(index + 1) % len(loops)], loops[index - 1])
                self.radials[edges[index]].append(loop_id)
        self.disk_entries = {vertex: edges[0] if edges else None for vertex, edges in self.disks.items()}
        self.radial_entries = {edge: loops[-1] if loops else None for edge, loops in self.radials.items()}
        for edge, entry in specification.get("radial_entries", {}).items():
            if edge not in self.radials or entry not in self.radials[edge]:
                raise ValueError(f"Invalid radial entry for {edge}: {entry}")
            self.radial_entries[edge] = entry
        self.face_entries = {face: loops[0] for face, loops in self.faces.items()}
        self.validate()

    @staticmethod
    def links(cycle):
        return {identity: {"next": cycle[(index + 1) % len(cycle)], "prev": cycle[index - 1]}
                for index, identity in enumerate(cycle)}

    def cycle(self, domain, identity):
        if domain == "disk":
            return list(self.disks[identity])
        if domain == "loop":
            return list(self.faces[identity])
        if domain == "radial":
            attached = self.radials[identity]
            start = attached.index(self.radial_entries[identity]) if attached else 0
            return attached[start:] + attached[:start]
        raise ValueError(f"Unknown cycle domain: {domain}")

    def validate(self):
        for vertex, position in self.vertices.items():
            if len(position) != 3 or any(not isfinite(value) for value in position):
                raise ValueError(f"Invalid position: {vertex}")
        for vertex, edges in self.disks.items():
            if len(edges) != len(set(edges)) or any(vertex not in self.edges[edge] for edge in edges):
                raise ValueError(f"Invalid disk: {vertex}")
        radial_members = [loop for loops in self.radials.values() for loop in loops]
        if len(radial_members) != len(set(radial_members)) or set(radial_members) != set(self.loops):
            raise ValueError("Radial membership must cover every loop exactly once")
        for loop in self.loops.values():
            if self.loops[loop.next].prev != loop.id or self.loops[loop.prev].next != loop.id:
                raise ValueError(f"Inconsistent loop cycle: {loop.id}")
            if loop.edge not in self.disks[loop.vertex] or loop.id not in self.faces[loop.face]:
                raise ValueError(f"Invalid loop incidence: {loop.id}")
        for cycles in (self.disks, self.radials, self.faces):
            for members in cycles.values():
                links = self.links(members)
                for identity, neighbours in links.items():
                    if links[neighbours["next"]]["prev"] != identity:
                        raise ValueError(f"Broken reciprocal links: {identity}")

    def snapshot(self):
        return {
            "vertices": self.vertices,
            "edges": self.edges,
            "faces": self.faces,
            "loops": {identity: vars(loop) for identity, loop in self.loops.items()},
            "disk_links": {vertex: self.links(edges) for vertex, edges in self.disks.items()},
            "radial_links": {edge: self.links(loops) for edge, loops in self.radials.items()},
            "disk_entries": self.disk_entries,
            "radial_entries": self.radial_entries,
            "face_entries": self.face_entries,
        }
