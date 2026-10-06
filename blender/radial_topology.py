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
            return attached[-1:] + attached[:-1]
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
