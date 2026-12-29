import copy
import json
from pathlib import Path
import unittest

from radial_topology import Topology


FIXTURES = json.loads((Path(__file__).parent / "fixtures.json").read_text())["figures"]


class TopologyTests(unittest.TestCase):
    def test_radial_entry_follows_last_append(self):
        topology = Topology(FIXTURES[0])
        self.assertEqual(topology.cycle("radial", "e0"), ["L8", "L0", "L4"])
        self.assertEqual(topology.radial_entries["e0"], "L8")
        self.assertEqual(topology.loops["L0"].vertex, "A")
        self.assertEqual(topology.loops["L4"].vertex, "B")
        self.assertEqual(topology.loops["L8"].vertex, "A")

    def test_radial_book_uses_the_overview_orientation(self):
        book = next(item for item in FIXTURES if item["id"] == "edge-radial")
        overview = next(item for item in FIXTURES if item["id"] == "cycles-context")
        layout = book["presentation"]
        panel = next(item for item in overview["presentation"]["panels"] if item["domain"] == "radial")
        self.assertEqual(layout["cycle"], {"domain": panel["domain"], "base": panel["base"]})
        self.assertEqual(layout["view"], panel["model_view"])
        self.assertEqual(layout["camera_roll"], panel["model_roll"])
        self.assertEqual(layout["model_rotation"], panel["model_rotation"])
        self.assertEqual(layout["face_opacity"], overview["presentation"]["face_opacity"])
        topology = Topology(book)
        base = layout["cycle"]["base"]
        self.assertEqual(topology.edges[base], ("A", "B"))
        uses = [topology.loops[member] for member in topology.cycle("radial", base)]
        self.assertEqual([(loop.face, loop.vertex, topology.loops[loop.next].vertex) for loop in uses],
                         [("F2", "A", "B"), ("F0", "A", "B"), ("F1", "B", "A")])

    def test_disk_is_attachment_order_and_has_endpoint_slots(self):
        topology = Topology(FIXTURES[1])
        self.assertEqual(topology.cycle("disk", "V"), ["e0", "e1", "e2", "e3"])
        self.assertEqual(topology.disk_entries["V"], "e0")
        self.assertEqual(topology.cycle("disk", "B"), ["e1"])
        self.assertIsNone(topology.radial_entries["e0"])
        self.assertEqual(topology.cycle("radial", "e0"), [])

    def test_wire_disk_chart_matches_the_spokes_at_v(self):
        fixture = next(item for item in FIXTURES if item["id"] == "vertex-disk")
        settings = fixture["presentation"]
        self.assertEqual(settings["layout"], "stacked")
        self.assertEqual(settings["cycle"], {"domain": "disk", "base": "V"})
        topology = Topology(fixture)
        members = topology.cycle("disk", "V")
        self.assertEqual([topology.edges[edge] for edge in members], [("V", end) for end in "ABCD"])
        self.assertEqual(set(settings["edge_labels"]), set(members))
        self.assertEqual(set(settings["vertex_labels"]), set(topology.vertices))
        self.assertTrue(all(not topology.cycle("radial", edge) for edge in members))

    def test_face_head_and_directed_outgoing_edge(self):
        topology = Topology(FIXTURES[2])
        self.assertEqual(topology.face_entries["F0"], "L0")
        self.assertEqual(topology.cycle("loop", "F0"), ["L0", "L1", "L2", "L3"])
        self.assertEqual(topology.loops["L0"].next, "L1")
        self.assertEqual(topology.loops["L0"].prev, "L3")
        for loop in topology.loops.values():
            endpoints = {loop.vertex, topology.loops[loop.next].vertex}
            self.assertEqual(endpoints, set(topology.edges[loop.edge]))

    def test_polygon_walk_uses_the_same_l_in_reverse(self):
        fixture = next(item for item in FIXTURES if item["id"] == "polygon-l-walk")
        settings = fixture["presentation"]
        self.assertEqual(settings["layout"], "polygon_walk")
        self.assertNotIn("panels", settings)
        topology = Topology(fixture)
        indices = [topology.loops[member].vertex for member in topology.cycle("loop", "F0")]
        self.assertEqual(indices, list("012345"))
        self.assertEqual([topology.vertices[index] for index in indices],
                         [[0, 0, 0], [2, 0, 0], [2, 1, 0], [1, 1, 0], [1, 2, 0], [0, 2, 0]])
        walk = indices[::-1]
        left_turns = []
        for previous, vertex, following in zip(walk[-1:] + walk[:-1], walk, walk[1:] + walk[:1]):
            (ax, ay, _), (bx, by, _), (cx, cy, _) = (topology.vertices[v] for v in (previous, vertex, following))
            turn = (bx - ax) * (cy - by) - (by - ay) * (cx - bx)
            self.assertNotEqual(turn, 0)
            if turn > 0:
                left_turns.append(vertex)
        self.assertEqual(left_turns, ["3"])
        self.assertEqual(settings["reflex_vertex"], left_turns[0])

    def test_stacked_quad_matches_the_labelled_corners(self):
        fixture = next(item for item in FIXTURES if item["id"] == "face-loop")
        topology = Topology(fixture)
        settings = fixture["presentation"]
        self.assertEqual(settings["layout"], "stacked")
        self.assertEqual(settings["cycle"], {"domain": "loop", "base": "F0"})
        self.assertEqual(settings["face_labels"], ["F0"])
        members = topology.cycle("loop", "F0")
        self.assertEqual(settings["loop_labels"], members)
        for index, member in enumerate(members):
            loop = topology.loops[member]
            self.assertEqual((loop.face, loop.vertex, loop.edge), ("F0", f"v{index}", f"e{index}"))
            self.assertIn(loop.vertex, settings["vertex_labels"])
            self.assertIn(loop.edge, settings["edge_labels"])

    def test_wire_boundary_manifold_nonmanifold_radial_sizes(self):
        for count in range(4):
            fixture = copy.deepcopy(FIXTURES[0])
            fixture["faces"] = fixture["faces"][:count]
            topology = Topology(fixture)
            self.assertEqual(len(topology.cycle("radial", "e0")), count)
            self.assertEqual(topology.radial_entries["e0"], [None, "L0", "L4", "L8"][count])

    def test_isolated_vertex_has_no_disk_anchor(self):
        fixture = copy.deepcopy(FIXTURES[1])
        fixture["vertices"]["isolated"] = [3, 3, 3]
        topology = Topology(fixture)
        self.assertEqual(topology.cycle("disk", "isolated"), [])
        self.assertIsNone(topology.disk_entries["isolated"])

    def test_changing_geometry_does_not_change_cycle_order(self):
        fixture = copy.deepcopy(FIXTURES[0])
        fixture["vertices"]["C0"] = [1.7, 100, 200]
        self.assertEqual(Topology(fixture).cycle("radial", "e0"), ["L8", "L0", "L4"])

    def test_face_creation_order_changes_radial_entry(self):
        fixture = copy.deepcopy(FIXTURES[0])
        fixture["faces"] = list(reversed(fixture["faces"]))
        self.assertEqual(Topology(fixture).cycle("radial", "e0"), ["L0", "L8", "L4"])

    def test_inconsistent_face_edges_are_rejected(self):
        fixture = copy.deepcopy(FIXTURES[2])
        fixture["faces"][0]["edges"][0] = "e2"
        with self.assertRaisesRegex(ValueError, "endpoint mismatch"):
            Topology(fixture)

    def test_duplicate_ids_are_rejected(self):
        fixture = copy.deepcopy(FIXTURES[0])
        fixture["faces"][1]["loops"][0] = "L0"
        with self.assertRaisesRegex(ValueError, "Duplicate loop"):
            Topology(fixture)

    def test_portrait_overview_panels(self):
        fixture = next(item for item in FIXTURES if item["id"] == "cycles-context")
        presentation = fixture["presentation"]
        width, height = presentation["resolution"]
        self.assertLessEqual(width, height)
        self.assertEqual([(panel["id"], panel["domain"], panel["base"]) for panel in presentation["panels"]],
                         [("disk", "disk", "A"), ("radial", "radial", "e0"), ("face", "loop", "F0")])

    def test_context_views_share_topology_and_link_order(self):
        fixture = next(item for item in FIXTURES if item["id"] == "cycles-context")
        topology = Topology(fixture)
        self.assertEqual(topology.snapshot(), Topology(FIXTURES[0]).snapshot())
        self.assertEqual(topology.cycle("disk", "A"), ["e0", "e3", "e4", "e9"])
        self.assertEqual(topology.cycle("radial", "e0"), ["L8", "L0", "L4"])
        self.assertEqual(topology.cycle("loop", "F0"), ["L0", "L1", "L2", "L3"])
        for panel in fixture["presentation"]["panels"]:
            if panel["domain"] == "loop":
                self.assertEqual(set(panel["loop_labels"]), set(topology.cycle("loop", panel["base"])))


if __name__ == "__main__":
    unittest.main()
