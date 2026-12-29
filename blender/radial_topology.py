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


def pair_states(fixture):
    settings = fixture["presentation"]
    if "panels" in settings or settings["resolution"][0] > settings["resolution"][1]:
        raise ValueError("A pair needs one square or portrait frame")
    states = {key: Topology(fixture["states"][key]) for key in ("before", "after")}
    for key, state in states.items():
        panel = settings[key]
        if {"view", "model_scale", "model_offset", "resolution", "ortho_scale"} & panel.keys():
            raise ValueError(f"Use shared framing for {key}")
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
