"""Explicit illustration topology; no dependency on Blender or mesh-kernel code."""

from dataclasses import dataclass
from math import isfinite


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
    return type(value) in (float, int) and isfinite(value)


def finite_pair(value):
    return isinstance(value, list) and len(value) == 2 and all(map(finite_number, value))


def section_points(section, vertices):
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
        if ("xy" in point) == ("vertex" in point):
            raise ValueError(f"Supply one source for {identity}")
        if "vertex" in point:
            vertex = point["vertex"]
            if not isinstance(vertex, str) or vertex not in vertices:
                raise ValueError(f"Unknown section vertex: {vertex}")
            positions[identity] = tuple(vertices[vertex][:2])
        else:
            if not finite_pair(point["xy"]):
                raise ValueError(f"Invalid section coordinates: {identity}")
            positions[identity] = tuple(point["xy"])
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


def validate_section(settings, vertices):
    if settings.get("view") != [0, 0, 1] or settings.get("camera_roll", 0) or (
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
    if any(position[2] != 0 for position in vertices.values()):
        raise ValueError("Section vertices must lie in the XY plane")
    return section_points(settings.get("section"), vertices)


def validate_panel(panel, state, key):
    for domain, elements in (("vertex", state.vertices), ("edge", state.edges),
                             ("face", state.faces), ("loop", state.loops)):
        plural = "vertices" if domain == "vertex" else domain + "s"
        labels = f"{domain}_labels"
        for option in (labels, f"highlight_{plural}"):
            ids = panel[option] if option == labels else panel.get(option, [])
            if len(set(ids)) != len(ids) or not set(ids) <= elements.keys():
                raise ValueError(f"Invalid {key} {option}: {ids}")
    selected = panel["highlight_loops"]
    if not set(panel["loop_labels"]).issubset(selected):
        raise ValueError(f"Unmarked loop label in {key}")
    if "entry_edge" in panel:
        if state.radial_entries.get(panel["entry_edge"]) not in selected:
            raise ValueError(f"Missing marked entry in {key}")
        if len(panel.get("entry_offset", [])) != 2 or not any(panel["entry_offset"]):
            raise ValueError(f"Missing entry label offset in {key}")


def pair_states(fixture):
    settings = fixture["presentation"]
    if "panels" in settings or settings["resolution"][0] > settings["resolution"][1]:
        raise ValueError("A pair needs one square or portrait frame")
    if "section" in settings:
        raise ValueError("Put measurements in the panel that owns them")
    measured = any("section" in settings[key] for key in ("before", "after"))
    states = {key: Topology(fixture["states"][key]) for key in ("before", "after")}
    for key, state in states.items():
        panel = settings[key]
        if {"view", "model_scale", "model_offset", "resolution", "ortho_scale"} & panel.keys():
            raise ValueError(f"Use shared framing for {key}")
        if measured and {"model_view", "model_rotation", "model_roll", "camera_roll"} & panel.keys():
            raise ValueError(f"Use the same measurement frame in {key}")
        if "section" in panel:
            validate_section(settings | panel, state.vertices)
        validate_panel(panel, state, key)
    for vertex in states["before"].vertices.keys() & states["after"].vertices.keys():
        if states["before"].vertices[vertex] != states["after"].vertices[vertex]:
            raise ValueError(f"Shared vertex moved: {vertex}")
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
