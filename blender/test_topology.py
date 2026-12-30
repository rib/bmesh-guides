import copy
import json
from math import cos, dist, hypot, pi, sin, sqrt
from pathlib import Path
import unittest

from radial_topology import Topology, display_positions, pair_states, panel_heading, validate_panel, validate_section


DATA = json.loads((Path(__file__).parent / "fixtures.json").read_text())
FIXTURES = DATA["figures"]


def pair(identity):
    return next(item for item in FIXTURES + DATA["samples"] if item["id"] == identity)


class LinkedDetailTests(unittest.TestCase):
    def views(self, fixture):
        from radial_topology import linked_views

        empty = {"vertices": {}, "edges": [], "faces": []}
        self.assertEqual(Topology(fixture).snapshot(), Topology(empty).snapshot())
        return linked_views(fixture)

    def test_angles(self):
        from math import atan, degrees, tan

        fixture = pair("sliver-angles")
        views = self.views(fixture)
        marks = views["overview"]
        delta = pi / 45
        self.assertLess(dist(marks["B_0"].source[0], (-.005/tan(delta/2), .005)), 1e-8)
        self.assertLess(dist(marks["B_1"].source[0], (.005/sin(delta), 0)), 1e-8)
        alpha = degrees(atan(1 / (1/sin(delta) + 1/tan(delta/2))))
        for name, anchor, rays, angle in [("delta", "v", ("E", "branch"), 4),
                                          ("phi", "v", ("E", "arm"), 2),
                                          ("alpha", "B_1", ("base", "chord"), alpha)]:
            view = views[name]
            arc = view[name]
            self.assertEqual(arc.ids, (anchor, *rays))
            self.assertAlmostEqual(arc.degrees, angle, delta=1e-6)
            self.assertGreaterEqual(len(arc.points) - 1, angle - 1e-6)
            x, y = view[anchor].points[0]
            for index, point in enumerate(arc.points):
                theta = pi - angle*pi/180*index/(len(arc.points)-1)
                self.assertLess(dist(point, (x + 5.35*cos(theta), y + 5.35*sin(theta))), 1e-8)
        self.assertAlmostEqual(180-views["phi"]["phi"].degrees, 178, delta=1e-6)
        self.assertEqual(views["alpha"]["alpha"].label, "alpha = 1.33°")

    def test_resample(self):
        fixture = pair("arc-resample")
        views = self.views(fixture)
        start = (-.36871, .24371, .42679)
        end = (.16161, -.08839, .69823)
        middle = (-.03661, -.08839, .89645)
        profile = [tuple((m-a)*cos(t*pi/8) + (m-b)*sin(t*pi/8) + a+b-m
                         for a, b, m in zip(start, end, middle)) for t in range(4, -1, -1)]
        names = ["B_1", "Q_1", "Q_2", "Q_3", "B_3"]
        xy = [views["overview"][name].source[0] for name in names]
        for i in range(5):
            for j in range(i):
                self.assertAlmostEqual(dist(xy[i], xy[j]), dist(profile[i], profile[j]), delta=1e-8)
        self.assertEqual(xy[2], (0, 0))
        self.assertGreater(xy[3][0], 0)
        self.assertEqual(xy[3][1], 0)
        fraction = dist(start, profile[2]) / (dist(start, profile[2])+dist(end, profile[2]))
        lengths = [dist(a, b) for a, b in zip(profile, profile[1:])]
        offset = fraction * sum(lengths) - sum(lengths[:2])
        sample = views["sample"]["s_1"].source[0]
        self.assertLess(dist(sample, (offset, 0)), 1e-8)
        self.assertAlmostEqual(offset/lengths[2], .0506, delta=.0002)
        self.assertAlmostEqual(offset, .00803, delta=.00004)
        self.assertEqual(views["sample"]["Q23"].ids, ("Q_2", "Q_3"))
        self.assertGreater(views["sample"]["Q23"].source[1][0], offset)

    def test_view_transforms(self):
        for identity in ("arc-resample", "sliver-angles"):
            fixture = copy.deepcopy(pair(identity))
            settings = fixture["presentation"]
            detail = settings["detail"]
            original = self.views(fixture)
            for item in detail["points"]:
                if "xy" in item:
                    item["xy"] = [coord + 17 for coord in item["xy"]]
            translated = self.views(fixture)
            for i, view in enumerate(detail["views"]):
                for name, mark in translated[view["id"]].items():
                    for a, b in zip(mark.points, original[view["id"]][name].points, strict=True):
                        self.assertLess(dist(a, b), 1e-8)
                if i:
                    view["scale"] *= 1.01
            views = self.views(fixture)
            for index, view in enumerate(detail["views"]):
                panel = views[view["id"]]
                anchor = panel[view["anchor"]].source[0]
                height = settings["ortho_scale"]/len(views)
                x, y = view["origin"]
                y += settings["ortho_scale"]/2 - (index+.5)*height
                for mark in panel.values():
                    if mark.degrees is None:
                        for xy, uv in zip(mark.source, mark.points, strict=True):
                            recovered = (anchor[0]+(uv[0]-x)/view["scale"], anchor[1]+(uv[1]-y)/view["scale"])
                            self.assertLess(dist(recovered, xy), 1e-8)

    def test_source_change(self):
        fixture = copy.deepcopy(pair("sliver-angles"))
        before = self.views(fixture)
        fixture["presentation"]["detail"]["points"][-1]["xy"][1] *= 1.5
        after = self.views(fixture)
        for panel in ("overview", "delta"):
            self.assertNotEqual(before[panel]["branch"].points, after[panel]["branch"].points)
        self.assertGreater(after["delta"]["delta"].degrees, 5.9)
        fixture = copy.deepcopy(pair("arc-resample"))
        fixture["presentation"]["detail"]["points"][3]["xy"] = [.1, -.02]
        marks = self.views(fixture)["sample"]
        x, y = marks["s_1"].source[0]
        self.assertAlmostEqual(x, .00506222, delta=1e-8)
        self.assertAlmostEqual(x, -5*y)
        self.assertLess(marks["Q23"].points[-1][1], marks["s_1"].points[0][1])

    def test_invalid(self):
        from radial_topology import linked_views

        for bad in invalid_details():
            with self.subTest(sample=bad["id"]), self.assertRaises(ValueError):
                linked_views(bad)


def invalid_details():
    fixture = copy.deepcopy(pair("sliver-angles"))
    settings = fixture["presentation"]
    detail = settings["detail"]
    panel = detail["views"][1]
    for target, field, values in (
        (fixture, "vertices", [{"v": [1, 2, 0]}]), (fixture, "detail", [{}]),
        (settings, "view", [[1, 1, 1], [0, False, 1]]), (settings, "model_scale", [1]),
        (settings, "layout", ["measured_section"]), (settings, "resolution", [[800, 400]]),
        (detail, "views", [[], [{}]]), (panel, "scale", [28, -1, True, [2, 1], float("inf"), 1e308]),
        (panel, "origin", [[0, None], [float("nan"), 0]]), (panel, "anchor", ["B_0", "absent"]),
        (panel, "id", ["overview", None]), (panel["paths"][0], "id", ["branch", "unknown", "chord"]),
        (panel["paths"][0], "crop", [[1, 0], [.1, .4], [0, 1.2], [0, False]]),
        (panel["angle"], "radius", [-1, True, 7]), (panel["angle"], "rays", [["branch", "branch"], ["E", "base"]]),
        (detail["segments"][0], "ends", [["v", "v"], ["v", "absent"], ["upper", "v"]]),
        (detail["points"][0], "id", ["B_1", "E"]), (detail["points"][0], "xy", [[False, 0], [1e308, 0]]),
        (detail["points"][-1], "xy", [[-.1, 0], [.1, 0]]),
        (detail["views"][0], "marks", [detail["views"][0]["marks"][1:]]),
    ):
        for value in values:
            previous = target.copy()
            target[field] = value
            yield fixture
            target.clear()
            target.update(previous)
    fixture = copy.deepcopy(pair("arc-resample"))
    detail = fixture["presentation"]["detail"]
    for fraction in (True, -.1, 1.1, float("nan"), .9):
        detail["points"][-1]["fraction"] = fraction
        yield fixture


class SpatialTests(unittest.TestCase):
    def readings(self, name):
        import radial_topology

        fixture = copy.deepcopy(pair(name))
        states = pair_states(fixture)
        result = []
        for key, state in states.items():
            items = fixture["presentation"][key].pop("spatial", [])
            result.append(radial_topology.spatial_model(items, state.vertices) if items else {})
        for key, state in pair_states(fixture).items():
            self.assertEqual(state.snapshot(), states[key].snapshot())
        return result

    def test_petal_drops(self):
        for model, foot, wedge, sweep in zip(self.readings("petal-drops"),
                [(-.3390, -.2836, .0889), (-.3504, -.2945, .0088)], [95.277, 84.723], [142.440, 50.232]):
            self.assertLess(dist(model["foot"].points[0], foot), .0001)
            self.assertAlmostEqual(model["wedge"].degrees, wedge, delta=.01)
            self.assertAlmostEqual(model["drop_angle"].degrees, sweep, delta=.01)
            self.assertEqual(round(model["drop_angle"].degrees - model["wedge"].degrees, 1),
                             47.2 if sweep > wedge else -34.5)

    def test_planar_sweeps(self):
        narrow, wide = self.readings("planar-sweeps")
        for mark, angle in [(narrow["turn"], 90), (wide["turn"], 270), (narrow["limit"], 180), (wide["limit"], 0)]:
            self.assertAlmostEqual(mark.degrees, angle, delta=1e-8)
            self.assertEqual(len(mark.points), angle // 5 + 1)
            for i, point in enumerate(mark.points):
                theta = (i * 5 + (90 if angle == 270 else 0)) * pi / 180
                radius = .8 if angle in (90, 270) else .47
                self.assertLess(dist(point, (radius*cos(theta), radius*sin(theta), 0)), 1e-8)

    def test_skew_feet(self):
        for index, model in enumerate(self.readings("skew-feet")):
            a, b = (model[key].points[0] for key in ("selected", "other"))
            self.assertAlmostEqual(dist(a, b), .0892, delta=.0001)
            if index:
                a, b = b, a
            sign = -1 if index else 1
            self.assertLess(dist(a, (-.1676101*sign, -.1859813, 1.1859814)), 1e-6)
            self.assertLess(dist(b, (-.1878154*sign, -.2364944, 1.115263)), 1e-6)
            for foot, anchor, direction in ((a, "R", [sign, 1, -1]), (b, "B3" if index else "A1", [0, 1.4, -1])):
                origin = model[anchor].points[0]
                t = origin[2] - foot[2]
                self.assertLess(dist(foot, [x + t*d for x, d in zip(origin, direction)]), 1e-8)
                self.assertAlmostEqual(sum((x-y)*d for x, y, d in zip(a, b, direction)), 0, delta=1e-8)

    def test_pentagon_drop(self):
        model, _ = self.readings("pentagon-drop")
        before, after = pair_states(pair("pentagon-drop")).values()
        for state in (before, after):
            self.assertEqual(state.face_entries, {"f": "La"})
            for k, v in enumerate("abcde"):
                member = state.loops["L"+v]
                edge = v + "bcdea"[k]
                self.assertEqual(state.edges[edge], tuple(edge))
                self.assertEqual((member.vertex, member.edge, member.next), (v, edge, "L"+edge[1]))
                self.assertEqual(state.cycle("radial", edge), [member.id])
                self.assertEqual(set(state.cycle("disk", v)), {edge, "eabcd"[k]+v})
        weights = [2*sqrt(3), 1+sqrt(3), 3, 3, 1+sqrt(3)]
        coords = [before.vertices[name] for name in "abcde"]
        for i, weight in enumerate(weights):
            self.assertAlmostEqual(dist(coords[i-1], coords[i]) + dist(coords[i], coords[(i+1)%5]), weight)
        centre = [sum(x*w for x, w in zip(col, weights))/sum(weights) for col in zip(*coords)]
        self.assertLess(dist(model["centre"].points[0], centre), 1e-8)
        self.assertLess(dist(model["foot"].points[0], after.vertices["a"]), 1e-8)
        for name, (x, y, z) in after.vertices.items():
            old_x, old_y, old_z = before.vertices[name]
            self.assertEqual(x, old_x)
            self.assertAlmostEqual(y-centre[1], 3*(z-centre[2]), delta=1e-8)
            self.assertAlmostEqual(z-old_z, -3*(y-old_y), delta=1e-8)

    def test_plane_transform_and_view(self):
        from radial_topology import spatial_model
        fixture = copy.deepcopy(pair("petal-drops"))
        settings = fixture["presentation"]
        settings["view"] = [3, -4, 2]
        settings["before"]["spatial"][4]["normal"] = [1, 1, 7]
        changed = pair_states(fixture)["before"]
        model = spatial_model(settings["before"]["spatial"], changed.vertices)
        old = self.readings("petal-drops")[0]
        self.assertAlmostEqual(old["drop_angle"].degrees, model["drop_angle"].degrees, delta=1e-8)
        self.assertLess(dist(old["foot"].points[0], model["foot"].points[0]), 1e-8)
        points = settings["before"]["spatial"][:5]
        points[1]["xyz"] = [x+3 for x in points[1]["xyz"]]
        new = spatial_model(points, {"v": [3, 3, 3]})
        self.assertLess(dist(new["foot"].points[0], [x+3 for x in model["foot"].points[0]]), 1e-8)

    def test_wire_crop(self):
        fixture = copy.deepcopy(pair("petal-drops"))
        for key, state in fixture["states"].items():
            points = fixture["presentation"][key]["spatial"]
            shared = points[3 if key == "before" else 2]
            state["vertices"]["w"] = shared.pop("xyz")
            shared["vertex"] = "w"
            state["edges"] = [{"id": "spoke", "vertices": ["v", "w"]}]
        for state in pair_states(fixture).values():
            self.assertEqual(state.disks, {"v": ["spoke"], "w": ["spoke"]})
            self.assertEqual(state.radials, {"spoke": []})

    def test_scaled_parallel_lines(self):
        for anchor in ([2, 0, 0], [0, 0, 0]):
            fixture = copy.deepcopy(pair("skew-feet"))
            records = fixture["presentation"]["before"]["spatial"]
            records[0]["xyz"] = [0, 0, 0]
            records[1]["xyz"] = anchor
            records[2]["skew"] = [["R", [1, 2, 3]], ["A1", [5, 10, 15]]]
            fixture["presentation"]["before"]["spatial"] = records[:3]
            with self.subTest(anchor=anchor), self.assertRaises(ValueError):
                pair_states(fixture)

    def test_invalid_spatial_records(self):
        for item in [
                {}, {"xyz": [1, 2, True]}, {"xyz": [1, 2, float("inf")]}, {"xyz": [1, 2, 3], "vertex": "v"},
                {"vertex": "unknown"}, {"drop": ["v", "P"], "normal": [0, 0, 0]},
                {"sweep": ["v", "v", "P"], "normal": [0, 0, 1], "radius": 1, "offset": [0, 0]},
                {"sweep": ["v", "first", "last"], "normal": [0, 0, 1], "radius": 0, "offset": [0, 0]},
                {"segment": ["v", "later"], "role": "line"},
                *[{"skew": [["v", [1, 0, 0]], [other, direction]], "other": "other"}
                  for other, direction in [("P", [0, 0, 0]), ("P", [-2, 0, 0]), ("v", [1, 0, 0])]]]:
            fixture = copy.deepcopy(pair("petal-drops"))
            fixture["presentation"]["before"]["spatial"].append(dict(id="bad", **item))
            with self.subTest(item=item), self.assertRaises(ValueError):
                pair_states(fixture)
        fixture = copy.deepcopy(pair("planar-sweeps"))
        fixture["presentation"]["before"]["spatial"][-1]["normal"] = [1, 0, 0]
        with self.assertRaises(ValueError):
            pair_states(fixture)


class FaceMeasurementTests(unittest.TestCase):
    def close(self, actual, expected):
        self.assertLess(dist(actual, expected), 1e-8, (actual, expected))

    def panels(self, name, walks):
        fixture = pair(name)
        bare = copy.deepcopy(fixture)
        settings = fixture["presentation"]
        if "states" in fixture:
            states = pair_states(fixture)
            for key in states:
                bare["presentation"][key].pop("section", None)
            unmarked = pair_states(bare)
        else:
            states = {None: Topology(fixture)}
            del bare["presentation"]["section"]
            unmarked = {None: Topology(bare)}
        positions = []
        for (key, state), walk in zip(states.items(), walks, strict=True):
            panel = settings | settings[key] if key else settings
            points = validate_section(panel, state.vertices, state.edges) if "section" in panel else {}
            positions.append(points)
            self.assertEqual(state.snapshot(), unmarked[key].snapshot())
            if walk:
                self.assertEqual(set(state.vertices), set(walk))
                self.assertEqual(set(state.faces), {"f"})
                cycle = state.cycle("loop", "f")
                self.assertEqual(state.face_entries["f"], cycle[0])
                self.assertEqual(len(state.edges), len(walk))
                for i, (vertex, member) in enumerate(zip(walk, cycle, strict=True)):
                    loop = state.loops[member]
                    self.assertEqual((loop.face, loop.vertex, loop.next, loop.prev),
                                     ("f", vertex, cycle[(i+1) % len(walk)], cycle[i-1]))
                    self.assertEqual(set(state.edges[loop.edge]), {vertex, walk[(i+1) % len(walk)]})
                    self.assertEqual(state.cycle("radial", loop.edge), [member])
            else:
                self.assertFalse(state.faces or state.loops)
                self.assertTrue(all(not uses for uses in state.radials.values()))
            for vertex in state.vertices:
                incident = [edge for edge, ends in state.edges.items() if vertex in ends]
                self.assertEqual(state.cycle("disk", vertex), incident)
                self.assertEqual(state.disk_entries[vertex], incident[0])
        return positions

    def test_face_chords(self):
        top, bottom = self.panels("face-chords", ["0123", "0123"])
        for state in pair_states(pair("face-chords")).values():
            self.assertEqual(state.vertices, {"0": [0, 0, 0], "1": [2, 0, 0], "2": [2, 1.5, 0], "3": [0, 1.5, 0]})
        for points, width, world_x in [(top, .4, .6), (bottom, .24, .76)]:
            self.close(points["left"], (0, .3))
            self.close(points["right"], (2, .3))
            self.close(points["bottom"], (width, 0))
            self.close(points["top"], (width, 1.5))
            u, v = points["crossing"]
            self.close((1-u, v-.75, -.5), (world_x, -.45, -.5))

    def test_corner_reaches(self):
        top, bottom = self.panels("corner-reaches", ["0123", "0123"])
        for state in pair_states(pair("corner-reaches")).values():
            self.assertEqual(state.vertices, {"0": [2, 0, 0], "1": [0, 0, 0], "2": [0, 1.5, 0], "3": [2, 1.5, 0]})
        for points, distance in [(top, .375), (bottom, .75)]:
            self.close(points["bottom"], (distance, 0))
            self.close(points["top"], (distance, 1.5))
            for end, meet, base, y in [("v", "near", 0, distance), ("w", "far", 1.5, 1.5-distance)]:
                self.close(points[meet], (distance, y))
                self.close(points["foot_"+end], (0, y))
                self.close(points["limit_"+end], (-.23, base))
                self.close(points["tick_"+end], (-.23, y))
                self.assertAlmostEqual(dist(points["limit_"+end], points["tick_"+end]), distance, delta=1e-8)
        for name in ("near", "far"):
            self.close(bottom[name], (.75, .75))

    def test_parallel_seeds(self):
        points, = self.panels("parallel-seeds", [None])
        mesh = Topology(pair("parallel-seeds"))
        self.assertEqual(mesh.edges, {"in": ("v", "A"), "out": ("v", "C")})
        self.assertEqual(mesh.vertices, {"v": [0, 0, 0], "A": [2, 0, 0], "C": [0, 2, 0]})
        self.close(points["B"], (.6, .6))
        self.close(points["first"], (0, .6))
        self.close(points["second"], (.6, 0))

    def test_planar_meet(self):
        points, = self.panels("planar-meet", [None])
        mesh = Topology(pair("planar-meet"))
        self.assertEqual(mesh.edges, {"E": ("v", "w")})
        self.assertEqual(mesh.vertices, {"v": [0, 0, 0], "w": [0, 1, 0]})
        for name, x in [("left", -.2), ("mid", 0), ("right", .2)]:
            self.close(points[name], (x, .3))

    def test_guard_heights(self):
        top, bottom = self.panels("guard-heights", ["0374", "0451"])
        for state in pair_states(pair("guard-heights")).values():
            self.assertEqual(state.edges["04"], ("0", "4"))
            self.assertEqual(state.vertices["0"], [0, -.25, 0])
            self.assertEqual(state.vertices["4"], [0, .25, 0])
        for points, height, result in [(top, .05, .05), (bottom, .35, .25)]:
            self.close(points["hit"], (0, height))
            self.close(points["right"], (2, height))
            self.close(points["snap"], (0, result))

    def test_half_quad(self):
        top, bottom = self.panels("half-quad", ["0123", ["0", "s0", "s1", "3"]])
        self.assertEqual(bottom, {})
        after = pair_states(pair("half-quad"))["after"]
        self.assertEqual(after.edges["cut"], ("s0", "s1"))
        for y in (0, 1):
            self.close(top[f"p{y}"], (.5, y))
            self.close(after.vertices[f"s{y}"], (.5, y, 0))

    def test_slanted_edge(self):
        fixture = copy.deepcopy(pair("planar-meet"))
        section = fixture["presentation"]
        section["section"] = {"points": [
            {"id": "slide", "slide": {"edge": "E", "from": "w", "distance": 2.5}},
            {"id": "offset", "shift": {"point": "slide", "by": [-.8, .6]}},
            {"id": "foot", "foot": {"point": "offset", "edge": "E"}},
            {"id": "meet", "meet": [{"edge": "E", "left": 1}, ["slide", "offset"]]}]}
        for end in [(3, 4), (6, 8)]:
            fixture["vertices"]["w"] = [*end, 0]
            state = Topology(fixture)
            points = validate_section(section, state.vertices, state.edges)
            for key in ("slide", "foot"):
                self.close(points[key], (end[0]-1.5, end[1]-2))
            self.close(points["meet"], (end[0]-2.3, end[1]-1.4))

    def test_supporting_line_beyond_segment(self):
        fixture = pair("planar-meet")
        state = Topology(fixture)
        for height, endpoint in [(-.25, 0), (1.5, 1)]:
            settings = fixture["presentation"] | {"section": {"points": [
                {"id": "point", "xy": [.5, height]},
                {"id": "free", "foot": {"point": "point", "edge": "E"}},
                {"id": "snap", "foot": {"point": "point", "edge": "E", "clamp": True}}]}}
            points = validate_section(settings, state.vertices, state.edges)
            self.close(points["free"], (0, height))
            self.close(points["snap"], (0, endpoint))

    def test_invalid_construction(self):
        edge = {"edge": "g"}
        slide = {**edge, "from": "0", "distance": .4}
        cases = [{"slide": slide | {"distance": distance}} for distance in (-1, 2.1, True, float("inf"))]
        cases.extend([
            {}, {"slide": slide, "vertex": "0"}, {"slide": None},
            {"slide": slide | {"edge": "unknown"}}, {"slide": slide | {"from": "3"}},
            {"foot": {"point": "left", "edge": "g", "clamp": 1}},
            {"shift": {"point": "left", "by": [False, 1]}},
            {"shift": {"point": "left", "by": [float("nan"), 1]}},
            {"meet": [edge]}, {"meet": [edge, edge]}, {"meet": [edge, {"edge": "b_h"}]},
            {"meet": [edge, {"edge": "h", "left": 0, "through": "right"}]},
            {"meet": [edge, {"edge": "h", "left": False}]},
            {"meet": [edge, {"edge": "h", "through": "crossing"}]},
            {"meet": [edge, ["left", "unknown"]]}, {"meet": [edge, ["left", "left"]]},
        ])
        for source in cases:
            fixture = copy.deepcopy(pair("face-chords"))
            fixture["presentation"]["before"]["section"]["points"][-1] = {"id": "crossing", **source}
            with self.subTest(source=source), self.assertRaises(ValueError):
                pair_states(fixture)
        fixture = copy.deepcopy(pair("face-chords"))
        fixture["presentation"]["before"]["section"]["points"] += [
            {"id": "large", "xy": [1e308, 0]},
            {"id": "overflow", "shift": {"point": "large", "by": [1e308, 0]}}]
        with self.assertRaises(ValueError):
            pair_states(fixture)
        fixture = copy.deepcopy(pair("planar-meet"))
        fixture["vertices"]["w"] = [0, 0, 0]
        state = Topology(fixture)
        with self.assertRaises(ValueError):
            validate_section(fixture["presentation"], state.vertices, state.edges)


class FaceNameTests(unittest.TestCase):
    def test_surviving_cap(self):
        fixture = copy.deepcopy(pair("connect-verts-hexagon"))
        states = pair_states(fixture)
        before, after = states.values()
        self.assertEqual(before.vertices, after.vertices)
        self.assertEqual(before.faces, {"f": tuple("L" + v for v in "012345")})
        self.assertEqual(after.faces, {"f": ("L0", "L1", "D20"), "c2": ("D42", "L2", "L3"),
                                       "T": ("D02", "D24", "D40"), "c3": ("L5", "D04", "L4")})
        for index, vertex in enumerate("012345"):
            edge = "e" + vertex + "123450"[index]
            for state in (before, after):
                loop = state.loops["L" + vertex]
                self.assertEqual((loop.vertex, loop.edge), (vertex, edge))
                self.assertEqual(state.cycle("radial", edge), [loop.id])
        self.assertEqual(after.edges, before.edges | {"e02": ("0", "2"), "e24": ("2", "4"), "e04": ("0", "4")})
        for chord in ("02", "24", "04"):
            members = after.cycle("radial", "e" + chord)
            self.assertEqual(members, ["D" + chord, "D" + chord[::-1]])
            self.assertEqual([after.loops[member].vertex for member in members], list(chord))

        settings = fixture["presentation"]
        self.assertEqual(settings.pop("face_names"), {"f": "f"})
        self.assertNotIn("face_names", settings["before"])
        self.assertEqual(settings["after"].pop("face_names"), {"f": "c1"})
        for key, state in pair_states(fixture).items():
            self.assertCountEqual(settings[key]["face_labels"], state.faces)
            self.assertEqual(state.snapshot(), states[key].snapshot())


class CornerValueTests(unittest.TestCase):
    def values(self, identity):
        fixture = copy.deepcopy(pair(identity))
        states = pair_states(fixture)
        readings = {}
        for key, state in states.items():
            panel = fixture["presentation"][key]
            self.assertCountEqual(panel["highlight_loops"], state.loops)
            for member, record in panel.pop("corner_values").items():
                loop = state.loops[member]
                readings[key, member] = (loop.face, loop.vertex, loop.edge, record["text"])
        for key, state in pair_states(fixture).items():
            self.assertEqual(state.snapshot(), states[key].snapshot())
        return states, readings

    def test_pivot(self):
        states, values = self.values("corner-pivot")
        expected = {}
        for key, state in states.items():
            self.assertEqual(state.cycle("loop", "f_a"), "A0 A1 A2 A3".split())
            self.assertEqual(state.cycle("loop", "f_b"), "B1 B0 B2 B3".split())
            self.assertEqual(state.radials["e"], ["A0", "B1"])
            self.assertEqual(pair("corner-pivot")["presentation"][key]["highlight_edges"], ["e"])
            expected[key, "A0"] = ("f_a", "v0", "e", "[a]")
            expected[key, "A1"] = ("f_a", "v1", "ea1", "[a]")
            expected[key, "B1"] = ("f_b", "v1", "e", "[a]")
            expected[key, "B0"] = ("f_b", "v0", "eb1", "[a]")
        self.assertNotIn("f_c", states["before"].faces)
        after = states["after"]
        self.assertEqual(after.cycle("loop", "f_c"), "C1 C2 C3 C4".split())
        self.assertEqual({after.loops[loop].vertex for loop in after.faces["f_c"]}
                         & states["before"].vertices.keys(), {"v1"})
        expected["after", "C1"] = ("f_c", "v1", "ec1", "[b]")
        self.assertEqual(values, expected)

    def test_winding(self):
        states, values = self.values("reverse-colors-winding")
        expected = {}
        for key, order, letters in (("before", "0321", "ABCD"), ("after", "0123", "DCBA")):
            self.assertEqual(states[key].cycle("loop", "F"), ["L" + index for index in order])
            for index, text in enumerate(letters):
                edge = (index - 1) % 4 if key == "before" else index
                expected[key, f"L{index}"] = ("F", f"v{index}", f"e{edge}", text)
        self.assertEqual(values, expected)

    def test_partial_selection(self):
        fixture = copy.deepcopy(pair("corner-pivot"))
        settings = fixture["presentation"]
        before, after = pair_states(fixture).values()
        settings["before"]["corner_values"] = {}
        panel = settings["after"]
        panel["corner_values"] = {"B0": {"text": "A B", "offset": [0.3, -0.5]}}
        panel["vertex_names"] = {"v0": "M"}
        panel["loop_labels"] = ["B1"]
        self.assertEqual(pair_states(fixture)["after"].snapshot(), after.snapshot())
        del settings["before"]["corner_values"]
        self.assertEqual(pair_states(fixture)["before"].snapshot(), before.snapshot())

    def test_missing_loop(self):
        fixture = copy.deepcopy(pair("reverse-colors-winding"))
        values = fixture["presentation"]["before"]["corner_values"]
        values["missing"] = values.pop("L0")
        with self.assertRaises(ValueError):
            pair_states(fixture)

    def test_invalid_records(self):
        fixture = copy.deepcopy(pair("corner-pivot"))
        panel = fixture["presentation"]["before"]
        record = panel["corner_values"]["A0"]
        for records in ([], None, {"A0": None}, {"A0": {}}, {"A0": {"text": "A"}},
                        {"A0": {"offset": [1, 0]}}, {"A0": record | {"face": "f_b"}}):
            panel["corner_values"] = records
            with self.assertRaises(ValueError):
                pair_states(fixture)
        for field, invalid in (("text", [None, 0, "", " A", "A ", "A\nB"]),
                               ("offset", [[], None, [0], [0, 0], [1, 2, 3], [True, 1], ["1", 0],
                                           [0, float("nan")], [float("inf"), 0]])):
            for value in invalid:
                panel["corner_values"] = {"A0": record | {field: value}}
                with self.assertRaises(ValueError):
                    pair_states(fixture)
        panel["corner_values"] = {"A0": record}
        panel["highlight_loops"].remove("A0")
        with self.assertRaises(ValueError):
            pair_states(fixture)
        outline = copy.deepcopy(pair("fold-perimeter"))
        outline["presentation"]["after"]["corner_values"] = {"A0": record}
        with self.assertRaises(ValueError):
            pair_states(outline)

    def test_placement(self):
        fixture = copy.deepcopy(pair("corner-pivot"))
        for owner in (fixture, fixture["presentation"], fixture["states"], *fixture["states"].values()):
            owner["corner_values"] = {}
            with self.assertRaises(ValueError):
                pair_states(fixture)
            del owner["corner_values"]
        single = pair("crossed-strip")
        with self.assertRaises(ValueError):
            validate_panel(single["presentation"] | {"corner_values": {}}, Topology(single), "single")


class VertexNameTests(unittest.TestCase):
    def test_collapse_chain(self):
        fixture = copy.deepcopy(pair("collapse-chain"))
        before, after = pair_states(fixture).values()
        self.assertEqual(before.vertices, {f"v{i}": [x, 0, 0] for i, x in enumerate((0, 1, 3, 7))})
        self.assertEqual(list(before.edges.items()), [
            ("e0", ("v0", "v1")), ("e1", ("v1", "v2")), ("e2", ("v2", "v3"))])
        self.assertEqual(before.disks, {"v0": ["e0"], "v1": ["e0", "e1"], "v2": ["e1", "e2"], "v3": ["e2"]})
        self.assertEqual(before.radials, {"e0": [], "e1": [], "e2": []})
        survivor = before.edges["e2"][0]
        centre = sum(before.vertices[v][0] for edge in before.edges.values() for v in edge) / 6
        self.assertEqual(after.vertices, {survivor: [centre, 0, 0]})
        self.assertEqual(after.edges, {})
        self.assertEqual(after.disks, {survivor: []})
        self.assertIsNone(after.disk_entries[survivor])
        settings = fixture["presentation"]
        self.assertEqual(settings["moved_vertices"], [survivor])
        self.assertEqual(settings["after"]["vertex_labels"], [survivor])
        self.assertEqual(settings["after"].pop("vertex_names"), {survivor: "v_m"})
        plain = pair_states(fixture)
        self.assertEqual(before.snapshot(), plain["before"].snapshot())
        self.assertEqual(after.snapshot(), plain["after"].snapshot())

    def test_panel_vertex_names(self):
        from radial_topology import vertex_name
        fixture = copy.deepcopy(pair("transform-quad"))
        upper, lower = (fixture["presentation"][key] for key in ("before", "after"))
        for panel in (upper, lower):
            self.assertEqual(vertex_name(panel, "0"), "0")
        upper["vertex_names"] = {}
        self.assertEqual(vertex_name(upper, "0"), "0")
        lower["vertex_names"] = {"0": "c'"}
        pair_states(fixture)
        self.assertEqual(vertex_name(lower, "0"), "c'")
        self.assertEqual(vertex_name(lower, "2"), "2")
        upper["vertex_names"] = {"0": "o", "1": "o", "2": "B 2"}
        upper["vertex_labels"] = ["0", "2"]
        pair_states(fixture)
        self.assertEqual([vertex_name(upper, v) for v in upper["vertex_labels"]], ["o", "B 2"])
        self.assertEqual(vertex_name(lower, "0"), "c'")
        del lower["vertex_names"]
        pair_states(fixture)
        self.assertEqual(vertex_name(lower, "0"), "0")

    def test_invalid_vertex_names(self):
        fixture = copy.deepcopy(pair("collapse-chain"))
        lower = fixture["presentation"]["after"]
        for names in ({"v0": "gone"}, None, [], "v2", {"v2": 1}, {"v2": ""}, {"v2": " "},
                      {"v2": " a"}, {"v2": "a "}, {"v2": "a\nb"}, {"v2": "v\x00m"}):
            lower["vertex_names"] = names
            with self.subTest(names=names), self.assertRaises(ValueError):
                pair_states(fixture)
        lower["vertex_names"] = {"v2": "v_m"}
        for labels in (["v_m"], ["v2", "v2"]):
            lower["vertex_labels"] = labels
            with self.assertRaises(ValueError):
                pair_states(fixture)

    def test_vertex_name_placement(self):
        fixture = copy.deepcopy(pair("collapse-chain"))
        for owner in (fixture, fixture["presentation"], *fixture["states"].values()):
            owner["vertex_names"] = {}
            with self.assertRaises(ValueError):
                pair_states(fixture)
            del owner["vertex_names"]
        single = pair("crossed-strip")
        with self.assertRaises(ValueError):
            validate_panel(single["presentation"] | {"vertex_names": {}}, Topology(single), "single")


class OutlineTests(unittest.TestCase):
    def check_mesh(self, model, vertices, edges, walks):
        state = Topology(model)
        self.assertEqual(state.vertices, vertices)
        self.assertEqual(state.edges, {a + b: (a, b) for a, b in edges})
        self.assertEqual(set(state.faces), set(walks))
        uses = {edge: [] for edge in state.edges}
        for face, (corners, members) in walks.items():
            self.assertEqual(state.face_entries[face], members[0])
            self.assertEqual(state.cycle("loop", face), members)
            for i, member in enumerate(members):
                loop = state.loops[member]
                start, finish = corners[i], corners[(i + 1) % len(corners)]
                edge = start + finish if start + finish in uses else finish + start
                self.assertEqual((loop.face, loop.vertex, loop.edge), (face, start, edge))
                self.assertEqual((loop.prev, loop.next), (members[i - 1], members[(i + 1) % len(members)]))
                uses[edge].append(member)
        self.assertEqual(state.radials, uses)
        for edge, members in uses.items():
            self.assertEqual(state.cycle("radial", edge), members[-1:] + members[:-1])
        if "presentation" in model:
            bare = {key: model[key] for key in ("vertices", "edges", "faces")}
            self.assertEqual(state.snapshot(), Topology(bare).snapshot())
            validate_panel(model["presentation"], state, "single")
        return state

    def test_crossed_strip(self):
        vertices = {"cA": [1, 0, 0], "cB": [1, 1, 0], "sB": [1.2, 1, 0], "sA": [.8, 0, 0]}
        corners = list(vertices)
        edges = list(zip(corners, corners[1:] + corners[:1]))
        self.check_mesh(pair("crossed-strip"), vertices, edges, {"strip": (corners, ["L0", "L1", "L2", "L3"])})
        for start, end in edges[::2]:
            self.assertEqual([(a + b) / 2 for a, b in zip(vertices[start], vertices[end])], [1, .5, 0])
        self.assertAlmostEqual(sum(vertices[a][0] * vertices[b][1] - vertices[a][1] * vertices[b][0]
                                   for a, b in edges), 0)

    def test_reflex_pentagon(self):
        vertices = dict(zip("12345", [[-.36801, .64257, .43587], [-.1948, .71349, .43471],
                                       [.1948, .71349, .43471], [.36801, .64257, .43587], [0, -.24495, 1.24495]]))
        edges = ["12", "23", "34", "45", "51"]
        self.check_mesh(pair("reflex-pentagon"), vertices, edges, {"patch": ("12345", ["P" + v for v in vertices])})
        for first, second in edges:
            x, y, _ = vertices[first]
            dx, dy, _ = vertices[second]
            for other in vertices.keys() - {first, second}:
                a, b, _ = vertices[other]
                self.assertLess((dx - x) * (b - y) - (dy - y) * (a - x), 0)

    def test_fold_perimeter(self):
        fixture = pair("fold-perimeter")
        states = pair_states(fixture)
        vertices = dict(zip("012345", [[0, 0, 0], [1, 0, 0], [1, 1, 0], [0, 1, 0], [1, 0, 1], [1, 1, 1]]))
        rim = ["01", "14", "45", "52", "23", "30"]
        for key, edges, walks in [
                ("before", rim + ["12"], {"A": ("0123", ["A0", "A1", "A2", "A3"]),
                                          "B": ("1452", ["B1", "B4", "B5", "B2"])}),
                ("after", rim, {"merged": ("014523", ["A0", "B1", "B4", "B5", "A2", "A3"])})]:
            bare = self.check_mesh(fixture["states"][key], vertices, edges, walks)
            self.assertEqual(bare.snapshot(), states[key].snapshot())

    def test_fan_b(self):
        fixture = copy.deepcopy(pair("fan-b"))
        vertices = dict(zip("castu", [[0, 0, 0], [1, 0, 0], [1.5, -1, 0], [.5, -1.2, 1], [.5, -1.2, -1]]))
        state = self.check_mesh(fixture, vertices, ["ca", "as", "st", "tc", "cu", "us"],
                                {"T": ("cast", ["Tc", "Ta", "Ts", "Tt"]), "U": ("acus", ["Ua", "Uc", "Uu", "Us"])})
        self.assertEqual(state.radials["ca"], ["Tc", "Ua"])
        self.assertEqual(state.radials["as"], ["Ta", "Us"])
        panel = fixture["presentation"]
        del panel["outline_faces"]["U"]
        panel["highlight_loops"] = list(state.faces["T"])
        validate_panel(panel, state, "single")

    def test_unknown_outline(self):
        fixture = copy.deepcopy(pair("fold-perimeter"))
        outlines = fixture["presentation"]["after"]["outline_faces"]
        outlines["missing"] = outlines.pop("merged")
        with self.assertRaises(ValueError):
            pair_states(fixture)

    def test_invalid_outline(self):
        fixture = pair("crossed-strip")
        state = Topology(fixture)
        panel = fixture["presentation"]
        records = panel["outline_faces"]["strip"]
        for wrong in (None, [], {}, {"strip": []}, {"strip": {"L0": records["L0"]}},
                      {"strip": records | {"extra": records["L1"]}}):
            with self.subTest(outlines=wrong), self.assertRaises(ValueError):
                validate_panel(panel | {"outline_faces": wrong}, state, "single")
        for wrong in (None, [], {}, {"unknown": 1, **records["L0"]},
                      *[{"offset": offset, "tip": .3} for offset in
                        ([0, 0], [0], None, [0, False], [float("inf"), 1], [-1, .1], [-1.5, .1])],
                      *[{"offset": [-.1, .1], "tip": tip} for tip in
                        (0, 1, -.1, 1.1, "tip", True, float("nan"))]):
            outlines = {"strip": records | {"L0": wrong}}
            with self.subTest(record=wrong), self.assertRaises(ValueError):
                validate_panel(panel | {"outline_faces": outlines}, state, "single")
        for change in ({"highlight_loops": ["L0"]}, {"view": [0, 1, 0]}, {"view": [0, 0, 0]},
                       {"resolution": [300, 200]}, {"heading": "First"}, {"model_scale": -1}):
            with self.subTest(change=change), self.assertRaises(ValueError):
                validate_panel(panel | change, state, "single")
        with self.assertRaises(ValueError):
            validate_panel({k: v for k, v in panel.items() if k != "outline_faces"}, state, "single")

    def test_outline_placement(self):
        fixture = copy.deepcopy(pair("fold-perimeter"))
        fixture["presentation"]["moved_vertices"] = ["0"]
        fixture["states"]["after"]["vertices"]["0"][2] += .1
        pair_states(fixture)
        for target in (fixture, fixture["states"]["after"], fixture["presentation"], fixture["presentation"]["before"]):
            target["outline_faces"] = {}
            with self.assertRaises(ValueError):
                pair_states(fixture)
            del target["outline_faces"]
        for target in (fixture["presentation"], fixture["presentation"]["before"], fixture["presentation"]["after"]):
            for field in ("camera_roll", "model_view", "model_roll", "model_rotation", "section", "display_groups"):
                target[field] = {}
                with self.subTest(field=field), self.assertRaises(ValueError):
                    pair_states(fixture)
                del target[field]


class MotionTests(unittest.TestCase):
    def test_icosphere_projection(self):
        fixture = pair("icosphere-projection")
        states = pair_states(fixture)
        self.assertEqual(fixture["presentation"]["moved_vertices"], ["M", "N", "P"])
        ring = 2 / sqrt(5)
        corners = {"A": (0, 0, 1), "B": (ring * cos(pi / 5), -ring * sin(pi / 5), 1 / sqrt(5)),
                   "C": (ring * cos(pi / 5), ring * sin(pi / 5), 1 / sqrt(5))}
        rim = ("AM", "MB", "BN", "NC", "CP", "PA")
        inside = ("MN", "NP", "PM")
        for key, state in states.items():
            self.assertEqual(set(state.vertices), set("ABCMNP"))
            self.assertCountEqual(fixture["presentation"][key]["vertex_labels"], "ABCMNP")
            expected = corners.copy()
            for vertex, start, end in ("MAB", "NBC", "PCA"):
                midpoint = [(a + b) / 2 for a, b in zip(corners[start], corners[end])]
                length = hypot(*midpoint) if key == "after" else 1
                expected[vertex] = [component / length for component in midpoint]
            for vertex, position in expected.items():
                self.assertLess(dist(state.vertices[vertex], position), 1e-6)
            self.assertEqual(state.edges, {edge: tuple(edge) for edge in rim + inside})
            for edge in rim + inside:
                self.assertEqual(len(state.radials[edge]), 1 if edge in rim else 2)
            self.assertEqual(len(state.loops), 12)
            walks = ["".join(state.loops[loop].vertex for loop in face) for face in state.faces.values()]
            self.assertCountEqual(walks, ["AMP", "BNM", "CPN", "MNP"])
        before, after = (state.snapshot() for state in states.values())
        self.assertEqual(before | {"vertices": after["vertices"]}, after)

    def test_motion_declarations(self):
        fixture = copy.deepcopy(pair("radial-collapse"))
        settings = fixture["presentation"]
        plain = pair_states(fixture)
        settings["moved_vertices"] = []
        self.assertEqual(pair_states(fixture)["after"].snapshot(), plain["after"].snapshot())
        fixture["states"]["after"]["vertices"]["M"][2] = 0.001
        settings["moved_vertices"] = ["M"]
        before, after = pair_states(fixture).values()
        self.assertEqual(before.vertices["M"][2], 0)
        self.assertEqual(after.vertices["M"][2], 0.001)
        self.assertEqual(before.edges["wire"], ("B", "R"))
        self.assertEqual(after.edges["wire"], ("M", "R"))
        fixture = copy.deepcopy(pair("edgenet-prepare-pairings"))
        fixture["presentation"]["moved_vertices"] = list("dcba")
        original = fixture["states"]["before"]["vertices"]
        fixture["states"]["after"]["vertices"] = {v: original[w] for v, w in zip("abcd", "bcda")}
        self.assertEqual(pair_states(fixture)["after"].vertices["a"], original["b"])

    def test_motion_section_anchor(self):
        fixture = copy.deepcopy(pair("find-doubles-open-seed"))
        settings = fixture["presentation"]
        settings["moved_vertices"] = ["1"]
        fixture["states"]["after"]["vertices"]["1"] = [0.8, -0.1, 0]
        lower = pair_states(fixture)["after"]
        panel = settings | settings["after"]
        points = validate_section(panel, lower.vertices)
        self.assertEqual(points[panel["section"]["circles"][0]["centre"]], (0.8, -0.1))

    def test_invalid_motion(self):
        fixture = copy.deepcopy(pair("radial-collapse"))
        for invalid in (["R"], ["B"], ["missing"], None, {}, "R", [3], [[]], [""], ["  "]):
            fixture["presentation"]["moved_vertices"] = invalid
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                pair_states(fixture)
        fixture = copy.deepcopy(pair("radial-edge-split"))
        fixture["presentation"]["moved_vertices"] = ["M"]
        with self.assertRaises(ValueError):
            pair_states(fixture)
        for panel in ("before", "after"):
            fixture = copy.deepcopy(pair("radial-collapse"))
            fixture["presentation"][panel]["moved_vertices"] = []
            with self.assertRaises(ValueError):
                pair_states(fixture)
        fixture = copy.deepcopy(pair("icosphere-projection"))
        for invalid in ([], ["M", "N"], ["M", "N", "P", "P"], ["A", "M", "N", "P"]):
            fixture["presentation"]["moved_vertices"] = invalid
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                pair_states(fixture)

    def test_motion_frame(self):
        for key in (None, "before", "after"):
            for field in ("model_view", "model_rotation", "model_roll", "camera_roll"):
                settings = copy.deepcopy(pair("icosphere-projection")["presentation"])
                (settings[key] if key else settings)[field] = 0
                with self.subTest(panel=key, field=field), self.assertRaises(ValueError):
                    pair_states(pair("icosphere-projection") | {"presentation": settings})
        fixture = copy.deepcopy(pair("shell-pair"))
        fixture["presentation"]["moved_vertices"] = ["plus"]
        fixture["states"]["after"]["vertices"]["plus"][2] += 0.5
        pair_states(fixture)
        fixture["presentation"]["after"]["display_groups"][0]["members"][0]["offset"][0] -= 0.1
        with self.assertRaisesRegex(ValueError, "changed display offset"):
            pair_states(fixture)


class DisplayTests(unittest.TestCase):
    def read(self, identity):
        example = pair(identity)
        plain = copy.deepcopy(example)
        for key in plain["states"]:
            plain["presentation"][key].pop("display_groups")
        states = pair_states(example)
        for key, state in pair_states(plain).items():
            self.assertEqual(state.snapshot(), states[key].snapshot())
        return states.values()

    def positions(self, fixture, key):
        panel = fixture["presentation"][key]
        vertices = fixture["states"][key]["vertices"]
        return display_positions(fixture["presentation"] | panel, vertices)[1]

    def boundary(self, state, face, walk, displayed):
        expected = walk.split()
        member = state.face_entries[face]
        for v, w in zip(expected, expected[1:] + expected[:1]):
            loop = state.loops[member]
            self.assertEqual((loop.vertex, loop.face), (v, face))
            self.assertEqual(set(state.edges[loop.edge]), {v, w})
            member = loop.next
        self.assertEqual(member, state.face_entries[face])
        self.assertEqual(len(expected), len(state.faces[face]))

        def area(points):
            return abs(sum(points[v][0] * points[w][1] - points[w][0] * points[v][1]
                           for v, w in zip(expected, expected[1:] + expected[:1]))) / 2
        self.assertEqual(area(state.vertices), 0)
        self.assertGreater(area(displayed), 0)

    def test_rows(self):
        name = "offset-rows-second"
        before, after = self.read(name)
        positions = self.positions(pair(name), "before")
        self.assertEqual(positions, self.positions(pair(name), "after"))
        for state in (before, after):
            self.boundary(state, "f", "a0' a0 a1 a1'", positions)
            for vertex in ("a0", "a1", "b0", "b1"):
                self.assertEqual(state.vertices[vertex], state.vertices[vertex + "'"])
                self.assertNotEqual(positions[vertex], positions[vertex + "'"])
            self.assertEqual(state.edges["a"], ("a0", "a1"))
            self.assertEqual(state.edges["rail-a"], ("a0'", "a1'"))
            self.assertEqual(state.edges["b"], ("b0", "b1"))
        self.assertEqual([before.loops[l].vertex for l in before.faces["g"]],
                         ["a0'", "a1'", "b1'", "b1", "b0", "b0'"])
        self.assertNotIn("rail-b", before.edges)
        self.boundary(after, "g", "b1' b1 b0 b0'", positions)
        self.assertEqual([after.loops[l].vertex for l in after.faces["h"]], ["b0'", "a0'", "a1'", "b1'"])
        self.assertEqual(after.edges["rail-b"], ("b0'", "b1'"))
        self.assertEqual(pair(name)["presentation"]["after"]["highlight_edges"], ["rail-b"])

    def test_cuts(self):
        before, after = self.read("offset-cuts")
        for key, state, count in (("before", before, 3), ("after", after, 4)):
            self.assertEqual(len(state.vertices), count)
            self.assertEqual(len({tuple(p) for p in state.vertices.values()}), 1)
            positions = self.positions(pair("offset-cuts"), key)
            self.assertEqual(len(set(positions.values())), count)
            self.assertAlmostEqual(positions["v"][0], .8 / 5 ** .5)
            self.assertAlmostEqual(positions["u"][1] - positions["v"][1], 1.5)
            self.assertAlmostEqual(positions["d"][1] - positions["v"][1], -1.5)
        self.assertEqual(after.edges["ur"], ("u", "r"))
        self.assertEqual(after.edges["rd"], ("r", "d"))
        self.boundary(after, "upper", "v u r", positions)
        self.boundary(after, "lower", "v r d", positions)

    def test_flat_triangle(self):
        before, after = self.read("flat-triangle")
        positions = self.positions(pair("flat-triangle"), "before")
        self.boundary(before, "triR", "v2 v8 v5", positions)
        self.assertEqual(before.edges["column"], ("v2", "v8"))
        self.assertNotIn("column", before.disks["v5"])
        self.assertEqual(before.vertices, {"v2": [2, 0, 0], "v8": [2, 2, 0], "v5": [2, 1, 0]})
        self.assertLess(positions["v5"][0], 2)
        self.assertEqual(self.positions(pair("flat-triangle"), "after")["v5"], positions["v5"])
        self.assertEqual(set(after.vertices), {"v5", "v8"})
        self.assertFalse(after.faces)

    def test_shell(self):
        for key, state in zip(("before", "after"), self.read("shell-pair")):
            self.assertEqual(state.vertices, {"plus": [0, 0, .5], "minus": [0, 0, -.5]})
            self.assertFalse(state.edges)
            self.assertEqual(self.positions(pair("shell-pair"), key), {"plus": (-.9, 0), "minus": (.9, 0)})
            group, = pair("shell-pair")["presentation"][key]["display_groups"]
            self.assertEqual(group["label"], "h0")

    def test_rail(self):
        row = ["r0", "r1", "r2", "r3"]
        corners = row + [v + "'" for v in reversed(row)]
        ids = list("ABCDEFGH")
        vertices = {v: [int(v[1]), 0, 0] for v in corners}
        state = {"vertices": vertices, "edges": [
            {"id": e, "vertices": [v, w]} for e, v, w in zip(ids, corners, corners[1:] + corners[:1])],
            "faces": [{"id": "strip", "vertices": corners, "loops": corners, "edges": ids}]}
        groups = [{"id": v, "members": [{"vertex": v, "offset": [0, 0]},
                                          {"vertex": v + "'", "offset": [0, -1]}]} for v in row]
        fixture = copy.deepcopy(pair("offset-rows-second"))
        for key in fixture["states"]:
            fixture["states"][key] = state
            fixture["presentation"][key] = dict.fromkeys(
                ("vertex_labels", "edge_labels", "face_labels", "loop_labels", "highlight_loops"), [])
            fixture["presentation"][key]["display_groups"] = groups
        for key, mesh in pair_states(fixture).items():
            self.assertEqual(mesh.snapshot(), Topology(state).snapshot())
            positions = self.positions(fixture, key)
            for v in row:
                self.assertEqual(mesh.vertices[v], mesh.vertices[v + "'"])
                self.assertEqual(positions[v], (int(v[1]), 0))
                self.assertEqual(positions[v + "'"], (int(v[1]), -1))
            self.boundary(mesh, "strip", " ".join(corners), positions)

    def test_invalid_members(self):
        for name in ("offset-rows-second", "offset-cuts", "flat-triangle", "shell-pair"):
            for field, value in (("vertex", "unknown"), ("offset", [1]), ("offset", [0, float("nan")]),
                                 ("offset", [False, 1]), ("offset", None), ("bend", [0, 0])):
                with self.subTest(name=name, field=field, value=value):
                    fixture = copy.deepcopy(pair(name))
                    fixture["presentation"]["before"]["display_groups"][0]["members"][-1][field] = value
                    with self.assertRaises(ValueError):
                        pair_states(fixture)

    def test_invalid_groups(self):
        for change in (
            lambda groups: groups.append(dict(groups[0], id="other")),
            lambda groups: groups[0].pop("id"),
            lambda groups: groups[0].update(id=groups[1]["id"]),
            lambda groups: groups[0].update(members=[]),
            lambda groups: groups[0]["members"][1].pop("vertex"),
            lambda groups: groups[0].update(members=groups[0]["members"][:1]),
            lambda groups: groups[0].update(label=" ", label_offset=[0, .4]),
            lambda groups: groups[0].update(label="x", label_offset=[1, float("inf")]),
            lambda groups: groups[0]["members"][1].update(offset=[0, 0]),
            lambda groups: groups[0]["members"][1].update(bend=[0, -1.08]),
            lambda groups: groups[0]["members"][1].update(offset=[.2, -1]),
            lambda groups: groups[0]["members"][1].update(offset=[3.5, 0]),
            lambda groups: groups[0]["members"].append(groups[1]["members"].pop()),
        ):
            fixture = copy.deepcopy(pair("offset-rows-second"))
            change(fixture["presentation"]["before"]["display_groups"])
            with self.subTest(change=change), self.assertRaises(ValueError):
                pair_states(fixture)

    def test_shared_frame(self):
        fixture = copy.deepcopy(pair("flat-triangle"))
        settings = fixture["presentation"]
        settings["after"].pop("display_groups")
        with self.assertRaisesRegex(ValueError, "Shared vertex changed display offset"):
            pair_states(fixture)
        for key, value in (("section", {}), ("model_rotation", {}), ("camera_roll", 45)):
            fixture = copy.deepcopy(pair("flat-triangle"))
            fixture["presentation"]["after"][key] = value
            with self.assertRaises(ValueError):
                pair_states(fixture)

    def test_projection_checks(self):
        for offset in ([.9, 0], [.899, 0], [.05, 0]):
            fixture = copy.deepcopy(pair("shell-pair"))
            for key in fixture["states"]:
                fixture["presentation"][key]["display_groups"][0]["members"][0]["offset"] = offset
            with self.assertRaises(ValueError):
                pair_states(fixture)
        for key in ("before", "after"):
            fixture["states"][key]["vertices"]["plus"][0] = 1
            fixture["presentation"][key]["display_groups"][0]["members"][0]["offset"] = [-.9, 0]
        with self.assertRaises(ValueError):
            pair_states(fixture)


class TopologyTests(unittest.TestCase):
    def test_panel_headings(self):
        for upper, lower, expected in (
            (None, None, ("Before", "After")),
            ("First cuts", None, ("First cuts", "After")),
            (None, "Reverse UVs", ("Before", "Reverse UVs")),
            ("1 × 1", "UVs  (2)", ("1 × 1", "UVs  (2)")),
        ):
            with self.subTest(upper=upper, lower=lower):
                fixture = copy.deepcopy(pair("offset-cuts"))
                settings = fixture["presentation"]
                if upper is not None:
                    settings["before"]["heading"] = upper
                if lower is not None:
                    settings["after"]["heading"] = lower
                original = copy.deepcopy(settings)
                pair_states(fixture)
                self.assertEqual(tuple(panel_heading(settings[key], key) for key in ("before", "after")), expected)
                self.assertEqual(settings, original)

    def test_invalid_panel_heading(self):
        for key in ("before", "after"):
            for value in (None, False, 1, [], {}, "", " ", " A", "A ", "A\tB", "A\nB", "A\rB", "A\0B", "A\x7fB"):
                with self.subTest(key=key, value=value):
                    fixture = copy.deepcopy(pair("edgenet-prepare-pairings"))
                    fixture["presentation"][key]["heading"] = value
                    with self.assertRaisesRegex(ValueError, "heading"):
                        pair_states(fixture)
        fixture = copy.deepcopy(pair("radial-loop-reverse"))
        fixture["presentation"]["heading"] = "Shared"
        with self.assertRaises(ValueError):
            pair_states(fixture)
        section = pair("bevel-pipe-clamp")
        with self.assertRaisesRegex(ValueError, "heading"):
            validate_section(section["presentation"] | {"heading": "Single"}, section["vertices"])

    def test_edgenet_prepare_pairings(self):
        fixture = pair("edgenet-prepare-pairings")
        plain = copy.deepcopy(fixture)
        for key in ("before", "after"):
            del plain["presentation"][key]["heading"]
        defaults = pair_states(plain)
        states = pair_states(fixture)
        for key, heading, bridges in (("before", "Clean ring", ["ac", "bd"]), ("after", "Bowtie", ["ad", "bc"])):
            panel = fixture["presentation"][key]
            self.assertEqual(panel_heading(panel, key), heading)
            self.assertEqual(panel["highlight_edges"], bridges)
            self.assertCountEqual(panel["vertex_labels"], "abcd")
            state = states[key]
            self.assertEqual(state.vertices, {"a": [0, 9, 0], "b": [11, 9, 0], "c": [0, 0, 0], "d": [11, 0, 0]})
            self.assertEqual(state.edges, {edge: tuple(edge) for edge in ["ab", "cd", *bridges]})
            self.assertEqual(state.faces, {})
            self.assertEqual(state.radials, {edge: [] for edge in state.edges})
            self.assertEqual(state.snapshot(), defaults[key].snapshot())

    def test_section_invalid(self):
        fixture = copy.deepcopy(pair("find-doubles-open-seed"))
        fixture["presentation"]["before"]["section"]["circles"][0]["radius"] = 0
        with self.assertRaisesRegex(ValueError, "radius"):
            pair_states(fixture)

    def test_section_clamp(self):
        fixture = pair("bevel-pipe-clamp")
        topology = Topology(fixture)
        settings = fixture["presentation"]
        points = validate_section(settings, topology.vertices)
        self.assertEqual(set(points), {"base", "lower", "upper"})
        for name, transverse in (("base", -0.333), ("lower", -0.200), ("upper", 0.200)):
            self.assertAlmostEqual(points[name][1], -0.0667, places=4)
            self.assertAlmostEqual(points[name][0], transverse, places=3)
        section = settings["section"]
        self.assertEqual({item["id"]: item["mark"] for item in section["points"]},
                         {"lower": "ring", "upper": "ring", "base": "cross"})
        paths = {item["role"]: item["points"] for item in section["paths"]}
        self.assertEqual(paths, {"extension": ["base", "lower"], "span": ["lower", "upper"]})
        first, last = (points[name][0] for name in paths["span"])
        base = points["base"][0]
        self.assertLess(base, first)
        self.assertLess(first, last)
        for endpoints in ((first, last), (last, first)):
            low, high = sorted(endpoints)
            self.assertEqual(min(max(base, low), high), topology.vertices["result"][0])
        self.assertEqual(tuple(topology.vertices["result"][:2]), points["lower"])
        self.assertEqual(topology.disk_entries, {"result": None})
        self.assertFalse(topology.edges or topology.faces or topology.loops)
        bare = Topology({"vertices": fixture["vertices"], "edges": [], "faces": []})
        self.assertEqual(topology.snapshot(), bare.snapshot())

    def test_section_circles(self):
        fixture = pair("find-doubles-open-seed")
        settings = fixture["presentation"]
        without = copy.deepcopy(fixture)
        for key in ("before", "after"):
            del without["presentation"][key]["section"]
        plain = pair_states(without)
        states = pair_states(fixture)
        self.assertEqual(states["before"].snapshot(), states["after"].snapshot())
        for key, seed, squared in (("before", "0", 1.17), ("after", "1", 0.90)):
            panel = settings[key]
            self.assertEqual(panel_heading(panel, key), "Seed " + seed)
            state = states[key]
            self.assertEqual(state.snapshot(), plain[key].snapshot())
            self.assertEqual(state.edges, {"02": ("0", "2"), "12": ("1", "2")})
            self.assertEqual(state.disks, {"0": ["02"], "1": ["12"], "2": ["02", "12"]})
            self.assertEqual(state.radials, {"02": [], "12": []})
            points = validate_section(settings | panel, state.vertices)
            circle, = panel["section"]["circles"]
            self.assertEqual(circle["radius"], 1)
            centre = points[circle["centre"]]
            self.assertEqual(centre, tuple(state.vertices[seed][:2]))
            self.assertAlmostEqual(sum((x - y)**2 for x, y in zip(centre, state.vertices["2"])), squared)
            self.assertNotIn("model_scale", panel)

    def test_section_construction(self):
        topology = Topology({"vertices": {}, "edges": [], "faces": []})
        empty = topology.snapshot()
        section = {
            "points": [{"id": "a", "xy": [0, 0]}, {"id": "b", "xy": [2, 0]},
                       {"id": "below", "xy": [1.6, -0.05]}, {"id": "above", "xy": [1.6, 0.05]},
                       {"id": "foot", "xy": [1.6, 0], "mark": "cross", "label": "F", "offset": [0, 0.4]}],
            "paths": [{"id": "axis", "role": "span", "points": ["a", "b"]},
                      {"id": "tick", "role": "guide", "points": ["below", "above"]}],
        }
        settings = pair("bevel-pipe-clamp")["presentation"] | {
            "section": section, "model_scale": 2, "model_offset": [-2, 0],
        }
        points = validate_section(settings, topology.vertices)
        self.assertEqual(points["foot"], (1.6, 0))
        self.assertEqual(section["paths"][0]["points"], ["a", "b"])
        self.assertEqual(topology.snapshot(), empty)

    def test_section_rejects_invalid_marks(self):
        fixture = pair("bevel-pipe-clamp")
        for target, changes in (("base", {"xy": [float("inf"), 0]}), ("base", {"offset": [0]}),
                                ("base", {"mark": "vertex"}), ("base", {"vertex": "result"}),
                                ("lower", {"vertex": "absent"}), ("lower", {"id": "base"}),
                                ("chord", {"points": ["base", "absent"]}),
                                ("chord", {"points": ["upper", "upper"]}),
                                ("chord", {"id": "base"}), ("chord", {"role": "edge"})):
            with self.subTest(target=target, changes=changes), self.assertRaises(ValueError):
                settings = copy.deepcopy(fixture["presentation"])
                section = settings["section"]
                next(item for item in section["points"] + section["paths"] if item["id"] == target).update(changes)
                validate_section(settings, fixture["vertices"])
        for field, value in (("view", [0, 1, 0]), ("camera_roll", 90), ("model_view", [0, 0, 1]),
                             ("model_scale", -1), ("model_scale", float("nan")), ("resolution", [1500, 900]),
                             ("model_offset", [0, float("inf")]), ("ortho_scale", 0)):
            with self.subTest(field=field, value=value), self.assertRaises(ValueError):
                validate_section(fixture["presentation"] | {field: value}, fixture["vertices"])
        for field, value in (("radius", -1), ("radius", float("nan")), ("centre", "unknown")):
            with self.subTest(field=field, value=value), self.assertRaises(ValueError):
                fixture = copy.deepcopy(pair("find-doubles-open-seed"))
                fixture["presentation"]["after"]["section"]["circles"][0][field] = value
                pair_states(fixture)
        for field, value in (("model_scale", 2), ("model_rotation", {})):
            with self.subTest(field=field), self.assertRaises(ValueError):
                fixture = copy.deepcopy(pair("find-doubles-open-seed"))
                fixture["presentation"]["before"][field] = value
                pair_states(fixture)

    def test_pair_loop_reverse(self):
        fixture = pair("radial-loop-reverse")
        after = Topology(fixture["states"]["after"])
        self.assertEqual(after.radial_entries["e12"], "B")
        self.assertEqual(list(after.faces), ["F1", "F0"])
        before = pair_states(fixture)["before"]
        edges = {"e30": ("v3", "v0"), "e01": ("v0", "v1"), "e12": ("v1", "v2"),
                 "e23": ("v2", "v3"), "e14": ("v1", "v4"), "e45": ("v4", "v5"), "e52": ("v5", "v2")}
        face1 = ("L4 L5 L6 B", "v1 v4 v5 v2", "e14 e45 e52 e12")
        self.assert_state(before, edges, {"F0": ("L0 A A' L3", "v0 v1 v2 v3", "e01 e12 e23 e30"), "F1": face1})
        self.assert_state(after, edges, {"F0": ("L0 L3 A' A", "v0 v3 v2 v1", "e30 e23 e12 e01"), "F1": face1})
        self.assertEqual(fixture["presentation"]["face_names"], {"F0": "face 0", "F1": "face 1"})
        for key, state, other in (("before", before, "A"), ("after", after, "A'")):
            self.assertEqual(state.cycle("radial", "e12"), ["B", other])
            self.assert_marks(fixture, key, "v0 v1 v2 v3 v4 v5", "F0 F1", f"{other} B")
            panel = fixture["presentation"][key]
            self.assertCountEqual(panel["loop_labels"], [other, "B"])
            self.assertEqual(panel["entry_edge"], "e12")

    def assert_state(self, state, edges, boundaries):
        self.assertEqual(state.edges, edges)
        self.assertEqual(set(state.vertices), {v for ends in edges.values() for v in ends})
        self.assertEqual(set(state.faces), set(boundaries))
        expected = {}
        for face, (ids, vertices, outgoing) in boundaries.items():
            order = ids.split()
            self.assertEqual(state.cycle("loop", face), order)
            self.assertEqual(state.face_entries[face], order[0])
            for member, vertex, edge, successor in zip(order, vertices.split(), outgoing.split(),
                                                        order[1:] + order[:1], strict=True):
                expected[member] = (face, vertex, edge, successor)
        self.assertEqual({key: (loop.face, loop.vertex, loop.edge, loop.next) for key, loop in state.loops.items()},
                         expected)

    def assert_marks(self, fixture, key, vertices, faces, uses, edges=""):
        settings = fixture["presentation"]
        self.assertEqual(settings["layout"], "before_after")
        self.assertLessEqual(*settings["resolution"])
        panel = settings[key]
        self.assertCountEqual(panel["vertex_labels"], vertices.split())
        self.assertCountEqual(panel["edge_labels"], edges.split())
        self.assertCountEqual(panel["face_labels"], faces.split())
        self.assertCountEqual(panel["highlight_loops"], uses.split())

    def test_pair_edge_split(self):
        fixture = pair("radial-edge-split")
        before, after = pair_states(fixture).values()
        perimeter = {"DA": ("D", "A"), "BC": ("B", "C"), "CD": ("C", "D"),
                     "GB": ("G", "B"), "AE": ("A", "E"), "EG": ("E", "G")}
        self.assert_state(before, dict(perimeter, edge=("A", "B")), {
            "F_top": ("tA tB tC tD", "A B C D", "edge BC CD DA"),
            "F_bot": ("bB bA bE bG", "B A E G", "edge AE EG GB")})
        self.assert_state(after, dict(perimeter, edge=("M", "B"), e_new=("A", "M")), {
            "F_top": ("tA tM tB tC tD", "A M B C D", "e_new edge BC CD DA"),
            "F_bot": ("bB bM bA bE bG", "B M A E G", "edge e_new AE EG GB")})
        self.assertEqual(before.cycle("radial", "edge"), ["bB", "tA"])
        self.assertEqual(after.cycle("radial", "edge"), ["tM", "bB"])
        self.assertEqual(after.cycle("radial", "e_new"), ["tA", "bM"])
        self.assertEqual(after.disk_entries["M"], "edge")
        self.assertLess(after.vertices["A"][0], after.vertices["M"][0])
        self.assertLess(after.vertices["M"][0], after.vertices["B"][0])
        self.assertLess(after.vertices["E"][1], after.vertices["A"][1])
        self.assertLess(after.vertices["A"][1], after.vertices["C"][1])
        self.assert_marks(fixture, "before", "A B", "F_top F_bot", "tA bB", "edge")
        self.assert_marks(fixture, "after", "A M B", "F_top F_bot", "tA tM bB bM", "edge e_new")

    def test_pair_face_split(self):
        fixture = pair("radial-face-split")
        before, after = pair_states(fixture).values()
        perimeter = {"e30": ("v3", "v0"), "e01": ("v0", "v1"), "e12": ("v1", "v2"), "e23": ("v2", "v3")}
        self.assert_state(before, perimeter, {"F": ("L0 L1 L2 L3", "v0 v1 v2 v3", "e01 e12 e23 e30")})
        self.assert_state(after, dict(perimeter, diagonal=("v0", "v2")), {
            "F": ("L0 L1 d2", "v0 v1 v2", "e01 e12 diagonal"),
            "f2": ("L3 d0 L2", "v3 v0 v2", "e30 diagonal e23")})
        self.assertEqual(after.cycle("radial", "diagonal"), ["d0", "d2"])
        self.assertLess(before.vertices["v0"][0], before.vertices["v2"][0])
        self.assertGreater(before.vertices["v0"][1], before.vertices["v2"][1])
        self.assert_marks(fixture, "before", "v0 v1 v2 v3", "F", "L0 L1 L2 L3")
        self.assert_marks(fixture, "after", "v0 v1 v2 v3", "F f2", "L0 L1 L2 L3 d2 d0")

    def test_pair_collapse(self):
        fixture = pair("radial-collapse")
        before, after = pair_states(fixture).values()
        kept = {"MT": ("M", "T"), "MU": ("M", "U")}
        self.assert_state(before, dict(kept, MB=("M", "B"), BT=("B", "T"), BU=("B", "U"), wire=("B", "R")), {
            "top": ("tM tB tT", "M B T", "MB BT MT"), "bottom": ("bM bB bU", "M B U", "MB BU MU")})
        self.assert_state(after, dict(kept, wire=("M", "R")), {})
        self.assert_marks(fixture, "before", "M B R T U", "", "")
        self.assert_marks(fixture, "after", "M R T U", "", "")
        for key in ("before", "after"):
            self.assertEqual(fixture["presentation"][key]["highlight_edges"], ["wire"])
        for state, edges in ((before, ["wire"]), (after, ["MT", "MU", "wire"])):
            for edge in edges:
                self.assertEqual(state.cycle("radial", edge), [])
                self.assertIsNone(state.radial_entries[edge])

    def test_explicit_entry_rotates_only_the_walk(self):
        fixture = FIXTURES[0]
        state = Topology(dict(fixture, radial_entries={"e0": "L4"}))
        self.assertEqual(state.cycle("radial", "e0"), ["L4", "L8", "L0"])
        self.assertEqual(state.snapshot()["radial_links"], Topology(fixture).snapshot()["radial_links"])

    def test_invalid_radial_entry_rejected(self):
        for fixture, edge, member in ((FIXTURES[0], "absent", "L0"), (FIXTURES[0], "e0", "L1"),
                                      (FIXTURES[1], "e0", None)):
            with self.assertRaisesRegex(ValueError, "Invalid radial entry"):
                Topology(dict(fixture, radial_entries={edge: member}))

    def test_pair_rejects_drift_and_marks_on_missing_elements(self):
        fixture = copy.deepcopy(pair("radial-collapse"))
        fixture["states"]["after"]["vertices"]["R"][0] += 1
        with self.assertRaisesRegex(ValueError, "Shared vertex moved"):
            pair_states(fixture)
        fixture = copy.deepcopy(pair("radial-collapse"))
        fixture["presentation"]["after"]["highlight_loops"] = ["tM"]
        with self.assertRaisesRegex(ValueError, "Invalid after highlight_loops"):
            pair_states(fixture)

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
