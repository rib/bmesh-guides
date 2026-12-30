"""Check live managed scenes, or an exported illustration blend, against disk fixtures."""

import importlib.util
from itertools import combinations
import json
from math import atan2, cos, isfinite, sin, tau
from pathlib import Path
import sys

import bpy
from mathutils import Vector
from mathutils.geometry import normal


ROOT = Path(__file__).resolve().parent
specification = importlib.util.spec_from_file_location("radial_illustration_topology", ROOT / "radial_topology.py")
module = importlib.util.module_from_spec(specification)
sys.modules[specification.name] = module
specification.loader.exec_module(module)


def verify_radial_links(arrows, members, radial_links, base, directions):
    expected = {(member, direction): radial_links[member][direction]
                for member in members for direction in directions}
    assert len(arrows) == len(expected)
    assert {(arrow["rm_from"], arrow["rm_link_direction"]): arrow["rm_to"] for arrow in arrows} == expected
    assert all(arrow["rm_cycle_base"] == base for arrow in arrows)


def curve_points(obj):
    return [obj.matrix_world @ Vector(point.co[:3]) for point in obj.data.splines[0].points]


def verify_projected_radial(scene, base, loop_markers, arrows, centre, axis, entry, target_gap, panel_id="spatial"):
    objects = [obj for obj in scene.objects if obj.get("rm_panel") == panel_id]
    paths = {obj["rm_element_id"]: obj for obj in objects if obj.get("rm_domain") == "projected_radial_arc"}
    assert set(paths) == set(loop_markers)
    if not paths:
        return
    radius = next(iter(paths.values()))["rm_section_radius"]
    for path in paths.values():
        assert (Vector(path["rm_section_origin"]) - centre).length < 1e-5
        assert abs(Vector(path["rm_section_normal"]).dot(axis)) > 0.9999
        assert abs(path["rm_section_radius"] - radius) < 1e-5
        for point in curve_points(path):
            assert abs((point - centre).dot(axis)) < 1e-5
            assert abs((point - centre).length - radius) < 1e-5

    ticks = {obj["rm_element_id"]: obj for obj in objects if obj.get("rm_domain") == "projected_radial_tick"}
    assert set(ticks) == set(loop_markers)
    directions = {}
    for member, marker in loop_markers.items():
        offset = Vector(marker["rm_anchor_position"]) - centre
        assert abs(offset.dot(axis)) < 1e-5 and 0 < offset.length < radius
        directions[member] = offset.normalized()
        tick = ticks[member]
        first, last = [point - centre for point in curve_points(tick)]
        assert first.dot(offset) > 0 and first.length < radius < last.length
        assert first.cross(offset).length < 1e-5 and last.cross(offset).length < 1e-5
        assert tick.data.materials[0] == marker.data.materials[0]

    entry_dot = next(obj for obj in objects if obj.get("rm_domain") == "radial_entry_dot")
    leader = next(obj for obj in objects if "rm_entry_loop" in obj)
    assert entry_dot["rm_element_id"] == leader["rm_entry_edge"] == base
    assert leader["rm_entry_loop"] == entry
    start, end = curve_points(leader)
    assert (start - Vector(entry_dot["rm_anchor_position"])).length < 1e-5
    inverse = scene.camera.rotation_quaternion.inverted()
    tick_tip = curve_points(ticks[entry])[-1]
    gap = (inverse @ (tick_tip - end)).xy

    entry_head = scene.objects[leader["rm_entry_head"]]
    first_wing, tip, last_wing = curve_points(entry_head)
    assert (tip - end).length < 1e-5 and entry_head.data.materials[0] == leader.data.materials[0]
    head_offset = (first_wing + last_wing) / 2 - start
    travel = (end - start).normalized()
    assert head_offset.cross(travel).length < 1e-5
    assert 0 < head_offset.dot(travel) < (end - start).length
    screen_travel = (inverse @ travel).xy.normalized()
    assert abs(gap.cross(screen_travel)) < 1e-5, "Entry arrow must aim at the first loop's tick"
    stroke_clearance = sum(obj.data.bevel_depth * obj.matrix_world.to_scale().x for obj in (ticks[entry], entry_head))
    head_length = (end - start).length - head_offset.dot(travel)
    assert stroke_clearance < gap.dot(screen_travel) < head_length, "Entry arrow needs a small gap before its tick"

    for arrow in arrows:
        source = arrow["rm_from"]
        path = paths[source]
        assert arrow["rm_radial_arc"] == path.name
        points = [point - centre for point in curve_points(path)]
        first_wing, tip, last_wing = [point - centre for point in curve_points(arrow)]
        assert max(abs(position.dot(axis)) for position in (first_wing, tip, last_wing)) < 1e-5
        assert (points[-1] - tip).length < 1e-5, "Radial chevron must end its arc"
        head_base = (first_wing + last_wing) / 2
        assert min((point - head_base).length for point in points[:-1]) < 1e-5
        travel = (tip - head_base).normalized()
        sign = 1 if axis.cross(tip).dot(travel) > 0 else -1
        start = directions[source]
        target = directions[arrow["rm_to"]]
        assert (points[0] - start * radius).length < 1e-5
        sweep = (sign * atan2(axis.dot(start.cross(target)), start.dot(target))) % tau or tau
        turns = [sign * atan2(axis.dot(first.cross(last)), first.dot(last)) for first, last in zip(points, points[1:])]
        assert all(turn > 0 for turn in turns)
        gap = min(target_gap / radius, sweep * 0.20)
        assert abs(sweep - sum(turns) - gap) < 1e-4, "Radial arc must stop at the requested gap before its successor"


def verify_inset_winding(objects, members, snapshot, vertex_positions, panel, panel_id, inverse=None):
    member_set = set(members)
    glyphs = {obj["rm_element_id"]: obj for obj in objects
              if obj.get("rm_domain") == "spatial_loop_direction" and "rm_arrow_start" in obj}
    dots = {obj["rm_element_id"]: obj for obj in objects if obj.get("rm_domain") == "spatial_loop_corner"}
    assert set(glyphs) == set(dots) == member_set
    perimeters = {obj["rm_element_id"]: obj for obj in objects if obj.get("rm_domain") == "spatial_face_perimeter"}
    faces = {snapshot["loops"][member]["face"] for member in members}
    cycle = panel if "domain" in panel else panel.get("cycle", {})
    linked_sides = cycle.get("domain") == "loop" and panel.get("show_cycle_links", False)
    assert set(perimeters) == (set() if linked_sides else faces)
    chevrons = {obj["rm_element_id"]: obj for obj in objects if obj.get("rm_domain") == "spatial_perimeter_winding"}
    expected_chevrons = {member for face in faces for member in snapshot["faces"][face]} - member_set
    assert set(chevrons) == (set() if linked_sides else expected_chevrons)
    scale = panel.get("model_scale", 1) * panel.get("zoom", 1)
    default_inset = panel.get("spatial_perimeter_inset", 0.22)
    insets = panel.get("spatial_face_insets", {})
    sides = {}
    for face in faces:
        boundary = snapshot["faces"][face]
        vertices = [vertex_positions[(panel_id, snapshot["loops"][member]["vertex"])] for member in boundary]
        records = panel.get("outline_faces", {}).get(face)
        if records:
            depth = max((inverse @ point).z for point in vertex_positions.values()) + 0.25
        else:
            face_normal = normal(vertices)
            inset = insets.get(face, default_inset) * scale
        if linked_sides:
            points = [Vector(dots[member]["rm_anchor_position"]) for member in boundary + boundary[:1]]
        else:
            perimeter = perimeters[face]
            points = curve_points(perimeter)
            assert json.loads(perimeter["rm_boundary_loops"]) == boundary
            if records:
                verify_mark_stroke(perimeter, 0.009)
            else:
                assert abs(perimeter["rm_perimeter_inset"] - inset) < 1e-5
            assert len(points) == len(vertices) + 1 and (points[0] - points[-1]).length < 1e-5

        for index, member in enumerate(boundary):
            source, target = vertices[index], vertices[(index + 1) % len(vertices)]
            start, end = points[index:index + 2]
            if records:
                expected = inverse @ source
                expected.z = depth
                expected += Vector((*records[member]["offset"], 0))
                assert (inverse @ start - expected).length < 1e-5, f"Displaced outline: {member}"
                winding = (end - start).normalized()
                assert winding.dot(target - source) > 0
            else:
                winding = (target - source).normalized()
                assert (end - start).normalized().dot(winding) > 0.9999
                assert abs((start - source).dot(face_normal.cross(winding)) - inset) < 1e-5
                assert abs((start - source).dot(face_normal)) < 1e-5
            if member in glyphs:
                glyph = glyphs[member]
                dot = dots[member]
                loop = snapshot["loops"][member]
                assert glyph["rm_loop_face"] == face and glyph["rm_loop_edge"] == loop["edge"]
                assert glyph["rm_start_vertex"] == dot["rm_start_vertex"] == loop["vertex"]
                assert (Vector(glyph["rm_arrow_start"]) - start).length < 1e-5
                assert (Vector(dot["rm_anchor_position"]) - start).length < 1e-5
                assert dot.data.materials[0] == glyph.data.materials[0]
                tip = Vector(glyph["rm_arrow_end"]) - start
                if records:
                    assert (tip - (end - start) * records[member]["tip"]).length < 1e-5, member
                assert tip.cross(winding).length < 1e-5
                assert 0 < tip.dot(winding) < (end - start).length
                sides[member] = (start, end, glyph)
            else:
                arrow = chevrons[member]
                first, tip, last = curve_points(arrow)
                base = (first + last) / 2 - start
                tip -= start
                assert base.cross(winding).length < 1e-5 and tip.cross(winding).length < 1e-5
                assert 0 < base.dot(winding) < tip.dot(winding) < (end - start).length
                assert arrow.data.materials[0] == perimeter.data.materials[0]
    return sides




def overlaps_box(first, last, low, high):
    enter, leave = 0.0, 1.0
    for coordinate, delta, lower, upper in zip(first, last - first, low, high):
        if abs(delta) < 1e-8:
            if not lower <= coordinate <= upper:
                return False
            continue
        near, far = sorted(((lower - coordinate) / delta, (upper - coordinate) / delta))
        enter, leave = max(enter, near), min(leave, far)
        if enter > leave:
            return False
    return True


def projected_bounds(obj, inverse):
    points = [(inverse @ (obj.matrix_world @ Vector(corner))).xy for corner in obj.bound_box]
    return tuple(Vector(tuple(limit(point[axis] for point in points) for axis in range(2)))
                 for limit in (min, max))


def overview_label_clearance(scene, panel_id, inverse):
    objects = [obj for obj in scene.objects if obj.get("rm_panel") == panel_id]
    boxes = {obj: projected_bounds(obj, inverse) for obj in objects if obj.type == "FONT"}
    stroke_domains = {"edge", "spatial_face_perimeter", "spatial_loop_direction", "coordinate_direction",
                      "face_link_arc", "loop_projection_guide",
                      "projected_radial_arc", "projected_radial_tick", "disk_link_arc", "label_leader",
                      "entry_pointer", "entry_head", "measurement", "correspondence"}
    if any(label.get("rm_domain") == "corner_value" for label in boxes):
        stroke_domains.add("spatial_perimeter_winding")
        for obj in objects:
            if obj.type == "MESH" and obj.get("rm_domain") in ("vertex", "spatial_loop_corner", "spatial_loop_direction"):
                boxes[obj] = projected_bounds(obj, inverse)
    strokes = [(obj, [(inverse @ point).xy for point in curve_points(obj)])
               for obj in objects if obj.type == "CURVE" and obj.get("rm_domain") in stroke_domains]
    failures = []
    padding = scene.camera.data.ortho_scale / 1050
    measured = any(obj.get("rm_domain") in ("measurement", "correspondence") for obj in objects)
    for label, (low, high) in boxes.items():
        if label.type != "FONT":
            continue
        if measured:
            for dot in objects:
                if dot.get("rm_domain") == "vertex":
                    centre = (inverse @ bounds_centre(dot)).xy
                    if all(low[axis] - padding - dot.dimensions[axis] / 2 <= centre[axis]
                           <= high[axis] + padding + dot.dimensions[axis] / 2 for axis in range(2)):
                        failures.append(f"{panel_id}: {label.data.body} crowds {dot.name}")
        for stroke, points in strokes:
            clearance = padding + stroke.data.bevel_depth * stroke.matrix_world.to_scale().x
            margin = Vector((clearance, clearance))
            if any(overlaps_box(first, last, low - margin, high + margin) for first, last in zip(points, points[1:])):
                failures.append(f"{panel_id}: {label.data.body} crowds {stroke.name}")
        for other, (other_low, other_high) in boxes.items():
            if other == label or (other.type != "FONT" and label.get("rm_domain") != "corner_value"):
                continue
            if all(low[axis] - padding <= other_high[axis] and high[axis] + padding >= other_low[axis]
                   for axis in range(2)):
                name = other.data.body if other.type == "FONT" else other.name
                failures.append(f"{panel_id}: {label.data.body} crowds {name}")
    return failures


def verify_radial_stroke_clearance(objects, axis, inverse, padding):
    direction = (inverse @ axis).xy
    assert direction.length > 1e-6, "The radial view must show the shared edge's direction"
    direction.normalize()
    across = Vector((-direction.y, direction.x))
    strokes = [obj for obj in objects if obj.type == "CURVE" and obj.get("rm_domain") == "spatial_loop_direction"]
    for first, second in combinations(strokes, 2):
        first_points, second_points = ([(inverse @ point).xy for point in curve_points(obj)]
                                       for obj in (first, second))
        first_span, second_span = (sorted(point.dot(direction) for point in points)
                                   for points in (first_points, second_points))
        if max(first_span[0], second_span[0]) >= min(first_span[-1], second_span[-1]):
            continue
        gap = abs((first_points[0] - second_points[0]).dot(across))
        widths = sum(obj.data.bevel_depth * obj.matrix_world.to_scale().x for obj in (first, second))
        assert gap > widths + padding, f"Radial loop strokes overlap: {first.name}, {second.name}"


def verify_overview_label(label, panel, snapshot, vertices, inverse, face_names):
    domain = label["rm_domain"]
    element = label["rm_element_id"]
    panel_id = panel.get("id")
    anchor = Vector(label["rm_anchor_position"])
    offset = Vector(panel.get("label_offsets", {}).get(element, [0, 0.2])) * panel.get("zoom", 1)
    assert ((inverse @ (label.matrix_world.translation - anchor)).xy - offset).length < 1e-5
    if domain == "vertex_label":
        assert label.data.body == panel.get("vertex_names", {}).get(element, element), label.name
        assert (anchor - vertices[panel_id, element]).length < 1e-5
    elif domain == "edge_label":
        assert label.data.body == element
        first, last = (vertices[panel_id, vertex] for vertex in snapshot["edges"][element])
        direction = (inverse @ (last - first)).xy
        offset = (inverse @ (anchor - first)).xy
        fraction = offset.dot(direction) / direction.length_squared
        assert 0 < fraction < 1 and (offset - direction * fraction).length < 1e-5
    elif domain == "face_label":
        assert label.data.body == face_names[element]
        corners = [vertices[panel_id, snapshot["loops"][member]["vertex"]]
                   for member in snapshot["faces"][element]]
        weights = panel.get("face_label_weights", {}).get(element, [1] * len(corners))
        expected = sum((corner * weight for corner, weight in zip(corners, weights)), Vector()) / sum(weights)
        assert (anchor - expected).length < 1e-5



def segment_distance(first, last, other_first, other_last):
    direction = last - first
    other_direction = other_last - other_first
    determinant = direction.cross(other_direction)
    if abs(determinant) > 1e-8:
        delta = other_first - first
        if 0 <= delta.cross(other_direction) / determinant <= 1 and 0 <= delta.cross(direction) / determinant <= 1:
            return 0.0

    def distance_to_segment(point, start, end):
        span = end - start
        fraction = (point - start).dot(span) / span.length_squared if span.length_squared else 0.0
        return (point - start.lerp(end, min(1, max(0, fraction)))).length

    return min(distance_to_segment(first, other_first, other_last), distance_to_segment(last, other_first, other_last),
               distance_to_segment(other_first, first, last), distance_to_segment(other_last, first, last))


def verify_disk_path_clearance(groups, inverse, padding):
    for first, second in combinations(groups, 2):
        for a in first:
            for b in second:
                a_points, b_points = ([(inverse @ point).xy for point in curve_points(obj)] for obj in (a, b))
                widths = sum(obj.data.bevel_depth * obj.matrix_world.to_scale().x for obj in (a, b))
                gap = min(segment_distance(start, end, other_start, other_end)
                          for start, end in zip(a_points, a_points[1:])
                          for other_start, other_end in zip(b_points, b_points[1:]))
                assert gap > widths + padding, f"Disk strokes crowd each other: {a.name}, {b.name}"


def verify_face_next_links(scene, links, sides, inverse):
    for head in links:
        start, end, winding = sides[head["rm_from"]]
        target = sides[head["rm_to"]][0]
        assert (end - target).length < 1e-5
        direction = (end - start).normalized()
        path = scene.objects[head["rm_face_arc"]]
        points = curve_points(path)
        visible_winding_tip = Vector(winding["rm_arrow_end"])
        assert 0 < (points[0] - visible_winding_tip).dot(direction)
        assert all((point - start).cross(direction).length < 1e-5 for point in points)
        first, tip, last = curve_points(head)
        assert (tip - points[-1]).length < 1e-5
        assert (target - tip).dot(direction) > 0
        corners = [(inverse @ (point - target)).xy for point in (first, tip, last)]
        origin = Vector((0, 0))
        space = min(segment_distance(a, b, origin, origin) for a, b in zip(corners, corners[1:]))
        assert space > 0.054 + head.data.bevel_depth, "Face next head overlaps the next loop's start dot"


def verify_link_chart(scene, objects, members, links, inverse):
    nodes = {obj["rm_element_id"]: obj for obj in objects if obj.get("rm_domain") == "chart_node"}
    labels = {obj["rm_element_id"]: obj for obj in objects if obj.get("rm_domain") == "chart_label"}
    arrows = [obj for obj in objects if "rm_chart_direction" in obj]
    entries = [obj for obj in objects if "rm_chart_entry" in obj]
    assert set(nodes) == set(labels) == set(members)
    expected = {(member, direction, links[member][direction]) for member in members for direction in ("next", "prev")}
    assert len(arrows) == len(expected)
    assert {(obj["rm_chart_from"], obj["rm_chart_direction"], obj["rm_chart_to"]) for obj in arrows} == expected
    assert [obj["rm_chart_entry"] for obj in entries] == members[:1]
    if not members:
        return
    bounds = {}
    for member, box in nodes.items():
        corners = [(inverse @ (box.matrix_world @ point.co)).xy for point in box.data.vertices]
        low = Vector(tuple(min(corner[axis] for corner in corners) for axis in range(2)))
        high = Vector(tuple(max(corner[axis] for corner in corners) for axis in range(2)))
        bounds[member] = low, high
        spatial = next((obj for obj in objects if obj.get("rm_element_id") == member
                        and obj.get("rm_domain") in {"edge_label", "loop_label", "displayed_radial_loop"}), None)
        if spatial:
            assert labels[member].data.body == spatial.data.body
        for corner in labels[member].bound_box:
            position = (inverse @ (labels[member].matrix_world @ Vector(corner))).xy
            assert all(low[axis] < position[axis] < high[axis] for axis in range(2)), "Chart label exceeds its box"
    for head in arrows:
        path = scene.objects[head["rm_chart_arc"]]
        first, tip, last = curve_points(head)
        assert (curve_points(path)[-1] - tip).length < 1e-5
        travel = (inverse @ (tip - (first + last) / 2)).xy
        tip = (inverse @ tip).xy
        low, high = bounds[head["rm_chart_to"]]
        assert low.y < tip.y < high.y
        assert 0 < max(low.x - tip.x, tip.x - high.x) < 0.12
        assert ((low + high) / 2 - tip).dot(travel) > 0
    tip = (inverse @ curve_points(entries[0])[1]).xy
    low, high = bounds[members[0]]
    assert abs(tip.x - (low.x + high.x) / 2) < 1e-5 and 0 < tip.y - high.y < 0.12


def verify_overview_cycle_styles(scene, radial_scene, snapshot, vertices, inverse):
    radial_arc = next(obj for obj in radial_scene.objects if obj.get("rm_domain") == "projected_radial_arc")
    radial_head = next(obj for obj in radial_scene.objects if obj.get("rm_radial_arc") == radial_arc.name)
    orange = tuple(radial_arc.data.materials[0].diffuse_color)
    for direction in ("next", "prev"):
        sample = next(obj for obj in scene.objects if obj.name.endswith(f"/Layout/legend/{direction}"))
        material = sample.data.materials[0]
        assert scene.objects[sample["rm_chart_arc"]].data.materials[0] == material
        if direction == "next":
            assert tuple(material.diffuse_color) == orange
        else:
            assert tuple(material.diffuse_color) != orange
        for head in scene.objects:
            if head.get("rm_chart_direction") == direction:
                assert head.data.materials[0] == scene.objects[head["rm_chart_arc"]].data.materials[0] == material
    for obj in scene.objects:
        if obj.get("rm_domain") == "face_link_arc" or obj.get("rm_face_arc"):
            assert tuple(obj.data.materials[0].diffuse_color) == orange, "Face next links must use the cycle orange"
    if scene.get("rm_panel") != "disk":
        return
    disk_objects = [obj for obj in scene.objects if obj.get("rm_panel") == "disk"]
    black_dot = next(obj for obj in disk_objects if obj.get("rm_domain") == "vertex" and obj.get("rm_highlight"))
    edges = {obj["rm_element_id"]: obj for obj in disk_objects if obj.get("rm_domain") == "edge"}
    for edge in edges.values():
        if edge.get("rm_highlight"):
            assert edge.data.materials[0] == black_dot.data.materials[0], "Highlighted disk edges must use the dark vertex ink"
    padding = scene.camera.data.ortho_scale / 1050
    assert not any("/Cycle/cycle entry" in obj.name for obj in disk_objects)
    groups = []
    for head in disk_objects:
        if head.get("rm_cycle_domain") != "disk":
            continue
        path = scene.objects[head["rm_disk_arc"]]
        groups.append((path, head))
        assert path.data.materials[0] == head.data.materials[0] and tuple(path.data.materials[0].diffuse_color) == orange
        assert path.data.bevel_depth == radial_arc.data.bevel_depth
        assert 0 < head.data.bevel_depth <= radial_head.data.bevel_depth + 1e-6
        first_wing, tip, last_wing = curve_points(head)
        points = curve_points(path)
        assert (points[-1] - tip).length < 1e-5
        assert min((point - (first_wing + last_wing) / 2).length for point in points[:-1]) < 1e-5

        source = head["rm_cycle_base"]
        destination = head["rm_to"]
        endpoints = snapshot["edges"][destination]
        assert source in endpoints
        other = endpoints[1] if endpoints[0] == source else endpoints[0]
        hub, end = vertices["disk", source], vertices["disk", other]
        target = Vector(head["rm_link_target"])
        assert (inverse @ (target - hub.lerp(end, 0.37))).xy.length < 1e-5
        axis = (inverse @ (end - hub)).xy.normalized()
        distances = [axis.cross((inverse @ (point - target)).xy) for point in (first_wing, tip, last_wing)]
        side = 1 if distances[1] > 0 else -1
        edge = edges[destination]
        widths = sum(obj.data.bevel_depth * obj.matrix_world.to_scale().x for obj in (edge, head))
        assert min(side * distance for distance in distances) > widths + padding, f"Disk head crowds target {destination}"
    verify_disk_path_clearance(groups, inverse, padding)


def bounds_centre(obj):
    return sum((obj.matrix_world @ Vector(corner) for corner in obj.bound_box), Vector()) / 8


def verify_arrow_geometry(arrow, shaft, start, end, edge):
    first, last = curve_points(shaft)
    assert (first - start).length < 1e-5 and (last - first).normalized().dot(edge) > 0.9999
    tip = Vector(arrow["rm_arrow_end"])
    assert (tip - first).cross(edge).length < 1e-5
    assert 0 < (tip - last).dot(edge) and (end - tip).dot(edge) > 0.054
    head = [arrow.matrix_world @ point.co for point in arrow.data.vertices]
    assert ((head[2] + head[5]) / 2 - tip).length < 1e-5
    assert all((last - head[i]).dot(edge) > 0 for i in (0, 1, 3, 4))


def verify_polygon_walk(scene, snapshot, settings, vertices, inverse):
    boundary, = snapshot["faces"].values()
    indices = [snapshot["loops"][member]["vertex"] for member in boundary]
    scale = settings["model_scale"]
    inset = settings["spatial_perimeter_inset"] * scale
    for panel, title, order, sign in (("input", "Input order", indices, 1),
                                     ("walk", "Walk for hint −1", indices[::-1], -1)):
        objects = [obj for obj in scene.objects if obj.get("rm_panel") == panel]
        assert not any("rm_loop_face" in obj for obj in objects)
        labels = {obj["rm_element_id"]: obj for obj in objects if obj.get("rm_domain") == "vertex_label"}
        notes = {"start": order[0]}
        if panel == "walk":
            notes["reflex"] = settings["reflex_vertex"]
        assert sorted(obj.data.body for obj in objects if obj.type == "FONT") == sorted([title, *indices, *notes])
        for obj in objects:
            if obj.type == "FONT" and obj.data.body in notes:
                vertex = notes[obj.data.body]
                assert obj["rm_element_id"] == vertex
                delta = inverse @ (obj.location - labels[vertex].location)
                assert 0 < delta.x < 0.4 and abs(delta.y) < 1e-5
        offset = Vector(settings["model_offset"])
        if panel == "walk":
            offset.y -= scene.camera.data.ortho_scale / 2
        for vertex in indices:
            expected = Vector(snapshot["vertices"][vertex]).xy * scale + offset
            assert ((inverse @ vertices[panel, vertex]).xy - expected).length < 1e-5
            verify_overview_label(labels[vertex], {**settings, "id": panel}, snapshot, vertices, inverse, {})

        dots = {obj["rm_element_id"]: sum((obj.matrix_world @ Vector(c) for c in obj.bound_box), Vector()) / 8
                for obj in objects if obj.get("rm_domain") == "coordinate_corner"}
        arrows = [obj for obj in objects if "rm_arrow_start" in obj]
        assert len(arrows) == len(indices) and set(dots) == set(indices)
        successors = dict(zip(order, order[1:] + order[:1]))
        assert {obj["rm_from"]: obj["rm_to"] for obj in arrows} == successors
        for arrow in arrows:
            source, target = arrow["rm_from"], arrow["rm_to"]
            assert arrow["rm_domain"] == "coordinate_direction" and arrow["rm_element_id"] == source
            edge = (vertices[panel, target] - vertices[panel, source]).normalized()
            start, end = dots[source], dots[target]
            assert abs(edge.xy.cross((start - vertices[panel, source]).xy) * sign - inset) < 1e-5
            assert (end - start).normalized().dot(edge) > 0.9999
            shaft = scene.objects[arrow.name.removesuffix("/head") + "/shaft"]
            verify_arrow_geometry(arrow, shaft, start, end, edge)
        failures = overview_label_clearance(scene, panel, inverse)
        assert not failures, "\n".join(failures)


def verify_entry(marks, member, anchor, panel, inverse):
    label = marks.pop(("entry_label", member, "FONT"))
    assert label.data.body == "entry" and (Vector(label["rm_anchor_position"]) - anchor).length < 1e-5
    offset = Vector(panel["entry_offset"])
    assert ((inverse @ (label.matrix_world.translation - anchor)).xy - offset).length < 1e-5
    pointer = marks.pop(("entry_pointer", member, "CURVE"))
    head = marks.pop(("entry_head", member, "CURVE"))
    assert head.active_material == pointer.active_material == label.active_material
    tail, tip = [(inverse @ (point - anchor)).xy for point in curve_points(pointer)]
    first, point, last = [(inverse @ (point - anchor)).xy for point in curve_points(head)]
    assert (tip - point).length < 1e-5 and (tail - offset * 0.6).length < 1e-5
    assert (tip - offset.normalized() * 0.12).length < 1e-5
    assert ((first + last) / 2 - tip - offset.normalized() * 0.15).length < 1e-5
    assert (first - tip).cross(offset) * (last - tip).cross(offset) < 0


def verify_mark_material(obj, style, material):
    assert obj.active_material.name.endswith("/" + material), obj.name
    shader, = [node for node in obj.active_material.node_tree.nodes if node.type == "EMISSION"]
    channels = bytes.fromhex(style[material][1:])
    for channel, encoded in zip(shader.inputs[0].default_value, channels):
        value = encoded / 255
        linear = value / 12.92 if value <= 0.04045 else ((value + 0.055) / 1.055) ** 2.4
        assert abs(channel - linear) < 1e-5, obj.name
    assert shader.inputs[1].default_value == 1 and shader.outputs[0].is_linked
    assert not any(socket.is_linked for socket in shader.inputs)
    assert (obj.matrix_world.to_scale() - Vector((1, 1, 1))).length < 1e-5


def verify_mark_stroke(obj, width):
    assert obj.type == "CURVE" and abs(obj.data.bevel_depth - width) < 1e-5, obj.name
    spline, = obj.data.splines
    assert spline.type == "POLY" and not spline.use_cyclic_u and all(p.radius == 1 for p in spline.points)
    assert obj.data.bevel_factor_start == 0 and obj.data.bevel_factor_end == 1


def verify_linked_detail(scene, fixture, inverse):
    settings = fixture["presentation"]
    views = module.linked_views(fixture)
    verify_view(scene, settings)
    camera = scene.camera
    height = settings["ortho_scale"]
    width = height * settings["resolution"][0] / settings["resolution"][1]
    assert (camera.matrix_world.translation - Vector((0, 0, 20))).length < 1e-5
    assert abs(camera.data.ortho_scale - height) < 1e-5 and scene.render.resolution_percentage == 100
    assert not any(c.hide_render for c in scene.collection.children_recursive)
    assert json.loads(scene["rm_presentation"]) == settings and scene["rm_source"] == fixture["source"]
    style = json.loads((ROOT / "styles.json").read_text())[scene["rm_style"]]
    assert style == json.loads(scene["rm_style_config"])
    objects = {}
    for obj in scene.objects:
        if obj == camera:
            continue
        assert obj.get("rm_domain") == "measurement" and not obj.modifiers, obj.name
        assert not obj.hide_render and obj.visible_camera and obj.visible_get(view_layer=scene.view_layers[0]), obj.name
        key = (obj["rm_panel"], obj["rm_element_id"], obj["rm_role"], obj["rm_part"])
        assert key not in objects, f"Duplicate detail mark: {key}"
        objects[key] = obj

    def take(role, part, material):
        key = (panel, name, role, part)
        assert key in objects, f"Missing detail mark: {key}"
        obj = objects.pop(key)
        assert json.loads(obj["rm_sources"]) == list(mark.ids)
        assert obj["rm_origin_id"] == view["anchor"] and obj["rm_detail_scale"] == view["scale"]
        assert list(obj["rm_xy"]) == [coord for point in mark.source for coord in point]
        assert obj.get("rm_degrees") == mark.degrees
        verify_mark_material(obj, style, material)
        for corner in obj.bound_box:
            p = inverse @ (obj.matrix_world @ Vector(corner))
            assert camera.data.clip_start < 20 - p.z < camera.data.clip_end
            assert abs(p.x) <= width/2 and abs(p.y-shift) <= band/2, f"Outside detail band: {obj.name}"
        return obj

    band = height/len(views)
    for index, view in enumerate(settings["detail"]["views"]):
        panel = view["id"]
        shift = height/2 - (index+.5)*band
        for name, mark in views[panel].items():
            for stroke in module.detail_strokes(mark):
                obj = take(stroke.role, stroke.part, stroke.material)
                verify_mark_stroke(obj, stroke.width)
                assert obj.data.bevel_mode == "ROUND" and obj.data.use_fill_caps
                for actual, xy in zip(curve_points(obj), stroke.coordinates, strict=True):
                    expected = Vector((*xy, stroke.depth))
                    assert (inverse @ actual - expected).length < 1e-5, f"Moved mark: {obj.name}"
            if mark.label:
                obj = take("label", 0, "ink")
                assert obj.type == "FONT" and obj.data.body == mark.label
                assert obj.data.align_x == obj.data.align_y == "CENTER" and not obj.data.shear
                assert obj.data.offset_x == obj.data.offset_y == 0 and obj.data.font.name == "Bfont Regular"
                assert abs(obj.data.size - settings["label_size"]) < 1e-5
                assert (Vector(obj["rm_anchor_position"]) - Vector((*mark.anchor, 0))).length < 1e-5
                xy = module.along(mark.anchor, mark.offset, 1)
                assert (inverse @ obj.matrix_world.translation - Vector((*xy, 4.15))).length < 1e-5
                assert abs((inverse @ obj.matrix_world.to_quaternion()).w) > 1 - 1e-6
        failures = overview_label_clearance(scene, panel, inverse)
        assert not failures, "\n".join(failures)
    assert not objects, f"Extra detail marks: {list(objects)}"


def verify_spatial(scene, objects, state, panel, inverse, shift):
    verify_view(scene, panel)
    camera = scene.camera.data
    render = scene.render
    assert render.resolution_percentage == 100 and not any(c.hide_render for c in scene.collection.children_recursive)
    style = json.loads((ROOT / "styles.json").read_text())[scene["rm_style"]]
    assert style == json.loads(scene["rm_style_config"])
    marks = {}
    half_width = camera.ortho_scale * render.resolution_x / render.resolution_y / 2
    for obj in objects:
        assert not obj.hide_render and obj.visible_get(view_layer=scene.view_layers[0]), obj.name
        assert not obj.modifiers, obj.name
        for corner in obj.bound_box:
            point = inverse @ (obj.matrix_world @ Vector(corner))
            assert camera.clip_start < 20 - point.z < camera.clip_end, obj.name
            assert abs(point.x) <= half_width and abs(point.y - shift) <= abs(shift), obj.name
        if obj.get("rm_domain") == "measurement":
            key = (obj["rm_element_id"], obj["rm_role"], obj["rm_part"])
            assert key not in marks, f"Duplicate measurement: {key}"
            marks[key] = obj

    def take(role, part, material):
        key = (name, role, part)
        assert key in marks, f"Missing spatial mark: {key}"
        obj = marks.pop(key)
        verify_mark_material(obj, style, material)
        expected = [value for point in mark.points for value in point]
        assert tuple(obj["rm_xyz"]) == tuple(expected), f"Wrong spatial coordinates: {obj.name}"
        assert tuple(obj.get("rm_normal", ())) == mark.normal, f"Wrong normal: {obj.name}"
        assert obj.get("rm_degrees") == mark.degrees, f"Wrong sweep: {obj.name}"
        height = mark.points[0][2] if len(mark.points) == 1 and mark.degrees is None else None
        assert obj.get("rm_z") == height, f"Wrong height: {obj.name}"
        return obj

    offset = Vector(panel["model_offset"])
    offset.y += shift
    for name, mark in module.spatial_model(panel["spatial"], state["vertices"]).items():
        points = tuple((inverse @ Vector(p)).xy * panel["model_scale"] + offset for p in mark.points)
        for stroke in module.spatial_strokes(mark, points):
            obj = take(stroke.role, stroke.part, stroke.material)
            verify_mark_stroke(obj, stroke.width)
            for actual, xy in zip(curve_points(obj), stroke.coordinates, strict=True):
                expected = Vector((*xy, stroke.depth))
                assert (inverse @ actual - expected).length < 1e-5, f"Displaced spatial mark: {obj.name}"
        if mark.label:
            obj = take("label", 0, "ink")
            assert obj.type == "FONT" and obj.data.body == mark.label and obj.data.align_x == obj.data.align_y == "CENTER"
            assert abs(obj.data.size - panel["label_size"]) < 1e-5
            anchor = points[len(points)//2]
            assert (Vector(obj["rm_anchor_position"]) - Vector((*anchor, 0))).length < 1e-5
            position = Vector((*(anchor + Vector(mark.offset)), 4.15))
            assert (inverse @ obj.matrix_world.translation - position).length < 1e-5, obj.name
            assert abs((inverse @ obj.matrix_world.to_quaternion()).w) > 1 - 1e-6
    assert not marks, f"Unexpected spatial marks: {list(marks)}"


def verify_section(scene, objects, state, panel, shift):
    settings = panel["section"]
    camera = scene.camera
    render = scene.render
    assert render.pixel_aspect_x == render.pixel_aspect_y and not render.use_border
    assert render.resolution_percentage == 100 and not any(c.hide_render for c in scene.collection.children_recursive)
    assert camera.data.clip_start < 15 and camera.data.clip_end > 20
    assert camera.data.sensor_fit == "AUTO" and camera.data.shift_x == camera.data.shift_y == 0
    assert (camera.matrix_world.translation - Vector((0, 0, 20))).length < 1e-5
    assert all((column - axis).length < 1e-5 for column, axis in zip(
        camera.matrix_world.to_3x3().col, (Vector((1, 0, 0)), Vector((0, 1, 0)), Vector((0, 0, 1)))))
    half_height = panel["ortho_scale"] / 2
    assert abs(camera.data.ortho_scale - 2 * half_height) < 1e-5
    half_width = half_height * render.resolution_x / render.resolution_y
    style = json.loads((ROOT / "styles.json").read_text())[scene["rm_style"]]
    assert style == json.loads(scene["rm_style_config"])
    marks = {}
    for obj in objects:
        assert not obj.hide_render and obj.visible_get(view_layer=scene.view_layers[0]), obj.name
        assert all(not collection.hide_render for collection in obj.users_collection), obj.name
        assert not obj.modifiers, obj.name
        for corner in obj.bound_box:
            position = obj.matrix_world @ Vector(corner)
            assert abs(position.x) <= half_width and abs(position.y - shift) <= half_height - abs(shift), obj.name
        if obj.get("rm_domain") == "measurement":
            identity = (obj["rm_element_id"], obj["rm_role"], obj["rm_part"])
            assert identity not in marks, f"Duplicate measurement: {identity}"
            marks[identity] = obj

    def take(identity, role, part, material):
        key = (identity, role, part)
        assert key in marks, f"Missing measurement: {key}"
        obj = marks.pop(key)
        verify_mark_material(obj, style, material)
        return obj

    def stroke(identity, role, part, material, width, coords, depth=0.005):
        obj = take(identity, role, part, material)
        verify_mark_stroke(obj, width)
        vertices = curve_points(obj)
        if role == "span":
            actual_length = sum((b - a).length for a, b in zip(vertices, vertices[1:]))
            expected_length = sum((b - a).length for a, b in zip(coords, coords[1:]))
            assert abs(actual_length - expected_length) < 1e-5, f"Wrong span length: {obj.name}"
        for actual, point in zip(vertices, coords, strict=True):
            assert (actual - Vector((*point, depth))).length < 1e-5, f"Displaced {role}: {obj.name}"

    def circle(centre, radius):
        return [centre + Vector((cos(tau * index / 64), sin(tau * index / 64))) * radius for index in range(65)]

    offset = Vector(panel["model_offset"]) + Vector((0, shift))
    scale = panel["model_scale"]
    resolved = module.validate_section(panel, state["vertices"], state["edges"])
    points = {name: offset + scale * Vector(xy) for name, xy in resolved.items()}
    for item in settings["points"]:
        identity = item["id"]
        centre = points[identity]
        if item.get("mark") == "ring":
            stroke(identity, "ring", 0, "ink", 0.019, circle(centre, 0.15), 3.7)
            if "vertex" in item:
                dot, = [obj for obj in objects if obj.get("rm_domain") == "vertex"
                        and obj["rm_element_id"] == item["vertex"]]
                assert abs(dot.dimensions.x / 2) + 0.019 < 0.15, f"Ring touches {dot.name}"
        if item.get("mark") == "cross":
            for part, dy in enumerate((0.1, -0.1)):
                delta = Vector((0.1, dy))
                stroke(identity, "cross", part, "ink", 0.021, [centre - delta, centre + delta], 4)
        if "label" in item:
            label = take(identity, "label", 0, "ink")
            assert label.type == "FONT" and label.data.body == item["label"]
            assert abs(label.data.size - panel["label_size"]) < 1e-5
            assert label.data.align_x == "CENTER" and label.data.align_y == "CENTER"
            assert (Vector(label["rm_anchor_position"]) - Vector((*centre, 0))).length < 1e-5
            location = centre + Vector(item["offset"])
            assert (label.matrix_world.translation - Vector((*location, 4.15))).length < 1e-5
            assert label.matrix_world.to_quaternion().angle < 1e-5
    for item in settings.get("circles", []):
        stroke(item["id"], "circle", 0, "muted", 0.011, circle(points[item["centre"]], item["radius"] * scale))
    for path in settings.get("paths", []):
        coords = [points[ref] for ref in path["points"]]
        role = path["role"]
        if role == "extension":
            part = 0
            for start, end in zip(coords, coords[1:]):
                for low, high in module.extension_dashes((end - start).length):
                    stroke(path["id"], role, part, "muted", 0.015, [start.lerp(end, low), start.lerp(end, high)])
                    part += 1
        else:
            material, width = ("cycle", 0.025) if role == "span" else ("muted", 0.009)
            stroke(path["id"], role, 0, material, width, coords)
    assert not marks, f"Unexpected measurements: {list(marks)}"


def verify_view(scene, panel):
    camera = scene.camera
    render = scene.render
    assert render.pixel_aspect_x == render.pixel_aspect_y and not render.use_border
    assert camera.data.sensor_fit == "AUTO" and camera.data.shift_x == camera.data.shift_y == 0
    front = Vector(panel["view"]).normalized()
    up = Vector((0, 1, 0)) if abs(front.z) > .99 else Vector((0, 0, 1))
    right = up.cross(front).normalized()
    for column, expected in zip(camera.matrix_world.to_3x3().col, (right, front.cross(right), front)):
        assert (column - expected).length < 1e-5


def verify_correspondence(scene, objects, panel, inverse, shift, positions):
    verify_view(scene, panel)
    camera = scene.camera
    render = scene.render
    style = json.loads((ROOT / "styles.json").read_text())[scene["rm_style"]]
    assert style == json.loads(scene["rm_style_config"])
    half_width = panel["ortho_scale"] * render.resolution_x / (2 * render.resolution_y)
    marks = {}
    for obj in objects:
        assert not obj.hide_render and obj.visible_get(view_layer=scene.view_layers[0]), obj.name
        assert all(not collection.hide_render for collection in obj.users_collection), obj.name
        assert not obj.modifiers, obj.name
        for corner in obj.bound_box:
            point = inverse @ (obj.matrix_world @ Vector(corner))
            assert abs(point.x) <= half_width and abs(point.y - shift) <= abs(shift), obj.name
            assert camera.data.clip_start < 20 - point.z < camera.data.clip_end, obj.name
        if obj.get("rm_domain") == "correspondence":
            key = (obj["rm_element_id"], obj["rm_role"], obj.get("rm_member"), obj["rm_part"])
            assert key not in marks, f"Duplicate correspondence: {key}"
            marks[key] = obj

    def take(role, vertex=None, part=0):
        key = (identity, role, vertex, part)
        assert key in marks, f"Missing correspondence: {key}"
        obj = marks.pop(key)
        verify_mark_material(obj, style, "muted" if role == "link" else "ink")
        return obj

    def stroke(obj, width, points):
        verify_mark_stroke(obj, width)
        for actual, expected in zip(curve_points(obj), points, strict=True):
            assert (inverse @ actual - Vector((*expected, 3.7))).length < 1e-5, f"Displaced mark: {obj.name}"

    for group in panel["display_groups"]:
        identity = group["id"]
        centre = (inverse @ positions[group["members"][0]["vertex"]]).xy
        stroke(take("source"), .016, [centre + Vector((cos(tau * i / 64), sin(tau * i / 64))) * .14
                                     for i in range(65)])
        if "label" in group:
            label = take("label")
            assert label.type == "FONT" and label.data.body == group["label"]
            assert abs(label.data.size - panel["label_size"]) < 1e-5
            assert label.data.align_x == label.data.align_y == "CENTER"
            anchor = inverse @ Vector(label["rm_anchor_position"])
            assert (anchor - Vector((*centre, 0))).length < 1e-5
            location = centre + Vector(group["label_offset"])
            assert (inverse @ label.matrix_world.translation - Vector((*location, 4.15))).length < 1e-5
            assert abs((inverse @ label.matrix_world.to_quaternion()).w) > 1 - 1e-6
        for member in group["members"]:
            vertex = member["vertex"]
            delta = Vector(member["offset"])
            assert ((inverse @ positions[vertex]).xy - centre).length < 1e-5
            if not delta.length:
                continue
            positions[vertex] += inverse.inverted() @ Vector((*delta, 0))
            bend = Vector(member.get("bend", delta))
            path = [centre + .14 * bend.normalized()]
            if "bend" in member:
                path.append(centre + bend)
            last_leg = delta - bend if "bend" in member else delta
            factor = 1.15 if vertex in panel.get("highlight_vertices", []) else .6 if panel.get("muted_context") else 1
            path.append(centre + delta - style["vertex_radius"] * factor * last_leg.normalized())
            part = 0
            for start, end in zip(path, path[1:]):
                for low, high in module.extension_dashes((end - start).length):
                    stroke(take("link", vertex, part), .012, [start.lerp(end, low), start.lerp(end, high)])
                    part += 1
    assert not marks, f"Unexpected correspondence: {list(marks)}"


def verify_corner_values(scene, marks, state, panel, inverse, sides, positions, style):
    assert style == json.loads((ROOT / "styles.json").read_text())[scene["rm_style"]]
    assert all(not collection.hide_render for collection in scene.collection.children_recursive)
    starts = {member: (inverse @ side[0]).xy for member, side in sides.items()}
    for member, record in panel["corner_values"].items():
        label = marks.pop(("corner_value", member, "FONT"))
        assert label.visible_get(view_layer=scene.view_layers[0]) and label.visible_camera
        assert not label.modifiers and not label.data.shear
        assert label.data.offset_x == label.data.offset_y == 0 and label.data.font.name == "Bfont Regular"
        assert label.data.body == record["text"], label.name
        assert label.data.align_x == label.data.align_y == "CENTER"
        assert abs(label.data.size - panel.get("label_size", style["label_size"])) < 1e-5
        assert abs((inverse @ label.matrix_world.to_quaternion()).w) > 1 - 1e-6
        verify_mark_material(label, style, "ink")
        loop = state["loops"][member]
        assert label["rm_loop_face"] == loop["face"] and label["rm_start_vertex"] == loop["vertex"]
        assert (Vector(label["rm_anchor_position"]) - sides[member][0]).length < 1e-5
        centre = starts[member] + Vector(record["offset"])
        expected = Vector((*centre, 4.15))
        assert (inverse @ label.matrix_world.translation - expected).length < 1e-5, label.name
        assert scene.camera.data.clip_start < 20 - expected.z < scene.camera.data.clip_end

        # The stroke check excludes boundary crossings, so one interior point suffices.
        low, high = projected_bounds(label, inverse)
        middle = (low + high) / 2
        distance = (middle - starts[member]).length
        assert all((middle - start).length > distance for other, start in starts.items() if other != member), label.name
        vertices = [(inverse @ positions[state["loops"][corner]["vertex"]]).xy
                    for corner in state["faces"][loop["face"]]]
        crossings = sum(first.x + (middle.y - first.y) * (last.x - first.x) / (last.y - first.y) > middle.x
                        for first, last in zip(vertices, vertices[1:] + vertices[:1])
                        if (first.y > middle.y) != (last.y > middle.y))
        assert crossings % 2, f"Corner value outside face: {label.name}"


def verify_mesh_panel(scene, key, state, panel, inverse, shift, tints):
    objects = [obj for obj in scene.objects if obj != scene.camera and obj.get("rm_panel") == key]
    offset = Vector((*panel["model_offset"], 0))
    offset.y += shift
    positions = {v: Vector(coords) * panel["model_scale"] + inverse.inverted() @ offset
                 for v, coords in state["vertices"].items()}
    outlines = panel.get("outline_faces", {})
    if outlines:
        verify_view(scene, panel)
        assert abs(scene.camera.data.ortho_scale - panel["ortho_scale"]) < 1e-5
        assert (inverse @ scene.camera.matrix_world.translation - Vector((0, 0, 20))).length < 1e-5
        assert scene.render.resolution_percentage == 100
        assert all(not collection.hide_render for collection in scene.collection.children_recursive)
        for obj in objects:
            for point in obj.bound_box:
                depth = 20 - (inverse @ (obj.matrix_world @ Vector(point))).z
                assert scene.camera.data.clip_start < depth < scene.camera.data.clip_end
    if "display_groups" in panel:
        verify_correspondence(scene, objects, panel, inverse, shift, positions)
        objects = [obj for obj in objects if obj.get("rm_domain") != "correspondence"]
    if "spatial" in panel:
        verify_spatial(scene, objects, state, panel, inverse, shift)
        objects = [obj for obj in objects if obj.get("rm_domain") != "measurement"]
    if "section" in panel:
        verify_section(scene, objects, state, panel, shift)
        objects = [obj for obj in objects if obj.get("rm_domain") != "measurement"]
    marks = {}
    for obj in objects:
        identity = (obj.get("rm_domain"), obj.get("rm_element_id"), obj.type)
        assert identity not in marks and not obj.hide_render, f"Duplicate or hidden mark: {obj.name}"
        marks[identity] = obj
    style = json.loads(scene["rm_style_config"])
    if key is not None:
        heading = marks.pop((None, None, "FONT"), None)
        assert heading is not None, f"Missing heading in {key}"
        expected = panel.get("heading", "Before" if key == "before" else "After")
        assert heading.data.body == expected, f"Wrong {key} heading: {heading.data.body!r}"
        centre = Vector((0, shift + abs(shift) - 0.34, 4.15))
        assert (inverse @ heading.matrix_world.translation - centre).length < 1e-5, f"Displaced {key} heading"
        assert abs(heading.data.size - 0.45) < 1e-5
        assert heading.data.align_x == heading.data.align_y == "CENTER"
        assert abs((inverse @ heading.matrix_world.to_quaternion()).w) > 1 - 1e-6
        verify_mark_material(heading, style, "ink")
    vertices = {(key, v): position for v, position in positions.items()}
    offsets = {member["vertex"]: member["offset"] for group in panel.get("display_groups", [])
               for member in group["members"]}
    recovered = {}
    for vertex, expected_position in positions.items():
        dot = marks.pop(("vertex", vertex, "MESH"))
        centre = bounds_centre(dot)
        assert (centre - expected_position).length < 1e-5, f"Displaced dot: {dot.name}"
        if panel.get("moved_vertices"):
            translation = offset + Vector((*offsets.get(vertex, (0, 0)), 0))
            scale = panel["model_scale"]
            recovered[vertex] = (centre - inverse.inverted() @ translation) / scale
            assert (recovered[vertex] - Vector(state["vertices"][vertex])).length * scale < 1e-5, dot.name
        if outlines or {"section", "spatial", "display_groups"} & panel.keys():
            highlight = vertex in panel.get("highlight_vertices", [])
            assert dot["rm_highlight"] == highlight
            material = panel.get("vertex_highlight_material", "ink") if highlight else (
                "context_vertex" if panel.get("muted_context") else "vertex")
            verify_mark_material(dot, style, material)
            factor = 1.15 if vertex in panel.get("highlight_vertices", []) else 0.6 if panel.get("muted_context") else 1
            radius = style["vertex_radius"] * factor
            assert all(abs(size - 2 * radius) < 1e-5 for size in dot.dimensions)
    edge_radius = style["edge_radius"]
    for edge, endpoints in state["edges"].items():
        stroke = marks.pop(("edge", edge, "CURVE"))
        highlighted = edge in panel.get("highlight_edges", [])
        assert stroke["rm_highlight"] == highlighted
        role = panel.get("highlight_material", "ink") if highlighted else "edge"
        assert stroke.active_material.name.endswith("/" + role)
        radius = edge_radius * (1.65 if highlighted else 1)
        assert abs(stroke.data.bevel_depth - radius) < 1e-5
        if outlines or {"section", "spatial", "display_groups"} & panel.keys():
            verify_mark_material(stroke, style, role)
            verify_mark_stroke(stroke, radius)
        for point, vertex in zip(curve_points(stroke), endpoints, strict=True):
            assert (point - positions[vertex]).length < 1e-5, f"Displaced edge: {stroke.name}"
    for face, boundary in state["faces"].items():
        if face in outlines:
            assert ("face", face, "MESH") not in marks, f"Unexpected fill: {face}"
            continue
        obj = marks.pop(("face", face, "MESH"))
        polygon, = obj.data.polygons
        for index, member in zip(polygon.vertices, boundary, strict=True):
            point = obj.matrix_world @ obj.data.vertices[index].co
            assert (point - positions[state["loops"][member]["vertex"]]).length < 1e-5
        assert tints.setdefault(face, obj.active_material) == obj.active_material
    names = {face: panel.get("face_names", {}).get(face, face) for face in state["faces"]}
    for kind in ("vertex", "edge", "face"):
        for element in panel[kind + "_labels"]:
            label = marks.pop((kind + "_label", element, "FONT"))
            verify_overview_label(label, panel, state, vertices, inverse, names)
            if kind == "edge":
                first, last = (positions[v] for v in state["edges"][element])
                fraction = panel.get("edge_label_fractions", {}).get(element, 0.5)
                assert (Vector(label["rm_anchor_position"]) - first.lerp(last, fraction)).length < 1e-5

    selected = panel["highlight_loops"]
    sides = verify_inset_winding(objects, selected, state, vertices, panel, key, inverse)
    if panel.get("corner_values"):
        verify_corner_values(scene, marks, state, panel, inverse, sides, positions, style)
    for face in {state["loops"][member]["face"] for member in selected}:
        marks.pop(("spatial_face_perimeter", face, "CURVE"))
        for member in set(state["faces"][face]) - set(selected):
            marks.pop(("spatial_perimeter_winding", member, "CURVE"))
    for member, (start, end, glyph) in sides.items():
        dot = marks.pop(("spatial_loop_corner", member, "MESH"))
        assert (bounds_centre(dot) - start).length < 1e-5
        head = marks.pop(("spatial_loop_direction", member, "MESH"))
        assert head == glyph
        shaft = marks.pop(("spatial_loop_direction", member, "CURVE"))
        assert shaft.active_material == glyph.active_material
        direction = (end - start).normalized()
        verify_arrow_geometry(glyph, shaft, start, end, direction)
        if glyph["rm_loop_face"] in outlines:
            verify_mark_stroke(shaft, 0.022)
            assert all(abs(size - 0.108) < 1e-5 for size in dot.dimensions)
            tip = Vector(glyph["rm_arrow_end"])
            length = min(panel.get("winding_head_length", 0.35), (tip - start).length * 0.36)
            assert (curve_points(shaft)[-1] - (tip - direction * (0.75 * length))).length < 1e-5
            front = Vector(panel["view"]).normalized()
            across = front.cross(direction).normalized() * (0.36 * length)
            base = tip - direction * length
            expected = [point + front * side for side in (-0.022 * 0.52, 0.022 * 0.52)
                        for point in (base + across, base - across, tip)]
            for vertex, point in zip(glyph.data.vertices, expected, strict=True):
                assert (glyph.matrix_world @ vertex.co - point).length < 1e-5
        if member in panel["loop_labels"]:
            label = marks.pop(("loop_label", member, "FONT"))
            assert label.data.body == member and label.active_material == glyph.active_material
            assert (Vector(label["rm_anchor_position"]) - start.lerp(end, 0.5)).length < 1e-5
            verify_overview_label(label, panel, state, vertices, inverse, names)
    if "entry_edge" in panel:
        edge = panel["entry_edge"]
        entry = state["radial_entries"][edge]
        verify_entry(marks, entry, sides[entry][0], panel, inverse)
        first, last = (positions[v] for v in state["edges"][edge])
        uses = [obj for obj in objects if obj.get("rm_element_id") in state["radial_links"][edge]]
        verify_radial_stroke_clearance(uses, last - first, inverse, 0.01)
    assert not marks, f"Unexpected marks in {key}: {list(marks)}"
    failures = overview_label_clearance(scene, key, inverse)
    assert not failures, "\n".join(failures)
    return recovered


def verify_pair(scene, snapshot, settings, inverse):
    assert json.loads(scene["rm_presentation"]) == settings
    assert abs(scene.camera.data.ortho_scale - settings["ortho_scale"]) < 1e-5
    assert (scene.camera.matrix_world.translation - Vector(settings["view"]).normalized() * 20).length < 1e-5
    assert (inverse @ scene.camera.matrix_world.translation - Vector((0, 0, 20))).length < 1e-5
    unassigned = [obj for obj in scene.objects if obj != scene.camera and obj.get("rm_panel") not in snapshot]
    divider, = unassigned
    assert divider.name.endswith("/Layout/divider") and "rm_panel" not in divider
    tints = {}
    recovered = {}
    if settings.get("moved_vertices"):
        verify_view(scene, settings)
    for key, sign in (("before", 1), ("after", -1)):
        panel = {**settings, **settings[key], "id": key}
        shift = sign * settings["ortho_scale"] / 4
        recovered[key] = verify_mesh_panel(scene, key, snapshot[key], panel, inverse, shift, tints)
    for vertex in recovered["before"].keys() & recovered["after"].keys():
        actual = recovered["after"][vertex] - recovered["before"][vertex]
        expected = Vector(snapshot["after"]["vertices"][vertex]) - Vector(snapshot["before"]["vertices"][vertex])
        assert (actual - expected).length * settings["model_scale"] < 1e-5, f"Wrong motion: {vertex}"


fixtures = json.loads((ROOT / "fixtures.json").read_text())["figures"]
expected = {fixture["id"]: fixture for fixture in fixtures}
scenes = [scene for scene in bpy.data.scenes if scene.get("rm_owner") == "radial-mesh-illustrations-v1"]
by_panel = {(scene["rm_fixture"], scene.get("rm_panel")): scene for scene in scenes}
assert len(by_panel) == len(scenes), "Duplicate scene for a fixture panel"
assert set(by_panel) == {(fixture["id"], panel.get("id")) for fixture in fixtures
                         for panel in fixture["presentation"].get("panels", [{}])}, "Managed panels differ from fixtures"
face_colours = {}
for scene in scenes:
    fixture = expected[scene["rm_fixture"]]
    style = scene["rm_style"]
    suffix = f"-{scene['rm_panel']}" if "rm_panel" in scene else ""
    default_filename = f"{fixture['id']}{suffix}-{style}.png"
    render_filename = fixture.get("render_filenames", {}).get(style, default_filename)
    assert scene.get("rm_render_filename", default_filename) == render_filename
    assert Path(scene.render.filepath).name == render_filename
    paired = fixture["presentation"].get("layout") == "before_after"
    if paired:
        snapshot = {key: state.snapshot() for key, state in module.pair_states(fixture).items()}
    else:
        topology = module.Topology(fixture)
        if fixture["presentation"].get("layout") == "mesh_outline":
            module.validate_panel(fixture["presentation"], topology, "single")
        snapshot = topology.snapshot()
    snapshot = json.loads(json.dumps(snapshot))
    assert json.loads(scene["rm_topology"]) == snapshot, f"Stale topology: {scene.name}"
    assert scene.camera is not None and scene.camera.type == "CAMERA", f"Missing camera: {scene.name}"
    assert scene.camera.data.type == "ORTHO", f"Expected orthographic camera: {scene.name}"
    scene.view_layers[0].update()
    half_extent = scene.camera.data.ortho_scale / 2
    aspect = scene.render.resolution_x * scene.render.pixel_aspect_x / (scene.render.resolution_y * scene.render.pixel_aspect_y)
    half_width = half_extent * min(1, aspect)
    half_height = half_extent / max(1, aspect)
    if paired or "rm_panel" in scene or fixture["presentation"].get("layout") in (
            "linked_detail", "measured_section", "mesh_outline", "stacked", "radial_book", "polygon_walk"):
        assert aspect <= 1 and [scene.render.resolution_x, scene.render.resolution_y] == fixture["presentation"]["resolution"]
    inverse = scene.camera.rotation_quaternion.inverted()
    for obj in scene.objects:
        assert obj.get("rm_owner") == "radial-mesh-illustrations-v1", f"Unowned object: {obj.name}"
        for corner in obj.bound_box:
            position = obj.matrix_world @ Vector(corner)
            assert all(isfinite(value) for value in position), f"Non-finite bounds: {obj.name}"
            if obj.type == "FONT":
                screen = inverse @ position
                assert abs(screen.x) <= half_width + 0.02 and abs(screen.y) <= half_height + 0.02, f"Text outside frame: {obj.name}"
    if fixture["presentation"].get("layout") == "linked_detail":
        verify_linked_detail(scene, fixture, inverse)
        print(f"Verified {scene.name}: {len(scene.objects)} objects in linked views")
        continue
    if fixture["presentation"].get("layout") in ("measured_section", "mesh_outline"):
        assert json.loads(scene["rm_presentation"]) == fixture["presentation"]
        assert all("rm_panel" not in obj for obj in scene.objects)
        verify_mesh_panel(scene, None, snapshot, fixture["presentation"], inverse, 0, {})
        print(f"Verified {scene.name}: {len(scene.objects)} objects in one panel")
        continue
    if paired:
        verify_pair(scene, snapshot, fixture["presentation"], inverse)
        print(f"Verified {scene.name}: {len(scene.objects)} objects across both states")
        continue
    for domain, ids in (("vertex", snapshot["vertices"]), ("edge", snapshot["edges"]), ("face", snapshot["faces"])):
        present = {obj.get("rm_element_id") for obj in scene.objects if obj.get("rm_domain") == domain}
        assert set(ids) <= present, f"Missing {domain} geometry: {scene.name}"
    panels = fixture["presentation"].get("panels", [fixture["presentation"]])
    if "rm_panel" in scene:
        panels = [panel for panel in panels if panel["id"] == scene["rm_panel"]]
    topology = module.Topology(fixture)
    vertex_positions = {(obj.get("rm_panel"), obj.get("rm_element_id")):
                        bounds_centre(obj)
                        for obj in scene.objects if obj.get("rm_domain") == "vertex"}
    for panel_overrides in panels:
        panel = {**fixture["presentation"], **panel_overrides}
        panel_id = panel.get("id")
        objects = [obj for obj in scene.objects if obj.get("rm_panel") == panel_id]
        cycle = panel if "domain" in panel else panel.get("cycle", {})
        if cycle.get("domain") == "loop":
            members = topology.cycle("loop", cycle["base"])
            sides = verify_inset_winding(objects, members, snapshot, vertex_positions, panel, panel_id)
            labels = {obj["rm_element_id"]: obj for obj in objects if obj.get("rm_domain") == "loop_label"}
            assert set(labels) == set(panel.get("loop_labels", members))
            for member, label in labels.items():
                start, end, glyph = sides[member]
                fraction = panel.get("face_loop_label_fraction", 0.54)
                assert (Vector(label["rm_anchor_position"]) - start.lerp(end, fraction)).length < 1e-5
                assert label.data.materials[0] == glyph.data.materials[0]
        if panel.get("layout") == "stacked":
            members = topology.cycle(cycle["domain"], cycle["base"])
            verify_link_chart(scene, objects, members, topology.links(members), inverse)
            lowest_vertex = min((inverse @ vertex).y for vertex in vertex_positions.values())
            for obj in objects:
                if obj.get("rm_domain") == "chart_node":
                    assert all((inverse @ (obj.matrix_world @ vertex.co)).y < lowest_vertex for vertex in obj.data.vertices)
            if cycle["domain"] == "disk":
                labels = [obj.data.body for obj in objects if obj.type == "FONT"]
                expected_labels = list(snapshot["vertices"]) + 2 * members + [f"{cycle['base']}.disk_start", "next", "prev"]
                assert sorted(labels) == sorted(expected_labels), "Wire disk needs endpoint, spoke, entry, chart and key labels"
            if cycle["domain"] == "loop":
                labels = [obj.data.body for obj in objects if obj.type == "FONT"]
                expected_labels = (list(snapshot["vertices"]) + list(snapshot["edges"]) + [cycle["base"]]
                                   + 2 * members + [f"{cycle['base']}.loop_start", "next", "prev", "loop"])
                assert sorted(labels) == sorted(expected_labels), "Unexpected label inventory in the face chart"
                if panel.get("show_cycle_links"):
                    links = [obj for obj in objects if obj.get("rm_cycle_domain") == "loop"]
                    assert len(links) == len(members)
                    assert {link["rm_from"]: link["rm_to"] for link in links} == {
                        member: snapshot["loops"][member]["next"] for member in members}
                    verify_face_next_links(scene, links, sides, inverse)
        if "domain" in panel:
            members = topology.cycle(panel["domain"], panel["base"])
            links = [obj for obj in scene.objects if obj.get("rm_cycle_domain") == panel["domain"]
                     and obj.get("rm_panel") == panel["id"]]
            expected_links = ({(member, members[(index + 1) % len(members)]) for index, member in enumerate(members)}
                              if panel.get("show_cycle_links", panel["domain"] != "loop") else set())
            assert len(links) == len(expected_links) and {(obj["rm_from"], obj["rm_to"]) for obj in links} == expected_links, f"Incorrect contextual cycle links: {panel['id']}"
            verify_link_chart(scene, objects, members, topology.links(members), inverse)
            if panel["domain"] == "loop":
                verify_face_next_links(scene, links, sides, inverse)
            if panel["domain"] == "radial":
                base = panel["base"]
                objects = [obj for obj in scene.objects if obj.get("rm_panel") == panel["id"]]
                markers = {obj["rm_element_id"]: obj for obj in objects if obj.get("rm_domain") == "spatial_loop_projection"}
                assert set(markers) == set(members)
                sides = verify_inset_winding(objects, members, snapshot, vertex_positions, panel, panel_id)
                first, last = (vertex_positions[(panel["id"], vertex)] for vertex in snapshot["edges"][base])
                axis = (last - first).normalized()
                verify_radial_stroke_clearance(objects, axis, inverse, scene.camera.data.ortho_scale / 1050)
                camera_normal = scene.camera.rotation_quaternion @ Vector((0, 0, 1))
                away = -axis if axis.dot(camera_normal) > 0 else axis
                rear = first if away.dot(axis) < 0 else last
                scale = panel.get("model_scale", 1) * panel.get("zoom", 1)
                centre = rear + away * (panel.get("radial_projection_distance", 4.8) * scale)
                gap = panel.get("radial_link_target_gap", 0.065) * scale
                verify_projected_radial(scene, base, markers, links, centre, axis, snapshot["radial_entries"][base], gap, panel["id"])
                for member, marker in markers.items():
                    assert marker["rm_loop_face"] == snapshot["loops"][member]["face"]
                    assert (Vector(marker["rm_anchor_position"]) - Vector(marker["rm_guide_start"])).cross(axis).length < 1e-5
                radial_names = {obj["rm_element_id"]: obj.data.body for obj in objects
                                if obj.get("rm_domain") == "displayed_radial_loop"}
                assert set(radial_names) == set(members)
                for neighbour in fixture["presentation"]["panels"]:
                    if neighbour.get("domain") != "loop":
                        continue
                    loop_panel = {**fixture["presentation"], **neighbour}
                    face_scene = by_panel[fixture["id"], loop_panel["id"]]
                    for member in set(loop_panel["loop_labels"]) & set(members):
                        label = next(obj for obj in face_scene.objects if obj.type == "FONT"
                                     and obj.get("rm_panel") == loop_panel["id"] and obj.get("rm_element_id") == member)
                        assert label.data.body == radial_names[member], "Shared loop labels must match across panels"
                        face_arrow = next(obj for obj in face_scene.objects if obj.get("rm_panel") == loop_panel["id"]
                                          and obj.get("rm_element_id") == member and "rm_arrow_start" in obj)
                        radial_ink = tuple(sides[member][2].data.materials[0].diffuse_color)
                        assert tuple(face_arrow.data.materials[0].diffuse_color) == radial_ink, "Shared loop inks must match"
    if fixture["presentation"].get("layout") in ("context", "stacked"):
        visible_faces = set(fixture["presentation"]["face_labels"])
        for panel in panels:
            if panel.get("domain") == "radial":
                visible_faces.update(snapshot["loops"][member]["face"] for member in topology.cycle("radial", panel["base"]))
        face_names = {face: f"F{index}" for index, face in enumerate(
            (face for face in topology.faces if face in visible_faces), start=1)}
        if fixture["presentation"]["layout"] == "stacked":
            face_names = {face: face for face in visible_faces}
        for obj in scene.objects:
            if obj.get("rm_domain") == "face":
                face = obj["rm_element_id"]
                tint = tuple(obj.data.materials[0].diffuse_color)
                assert face_colours.setdefault((fixture["id"], face), tint) == tint, "Face hue and opacity must match across overview panels"
        failures = []
        for overrides in panels:
            panel = {**fixture["presentation"], **overrides}
            panel_id = panel.get("id")
            labels = [obj for obj in scene.objects if obj.type == "FONT" and obj.get("rm_panel") == panel_id]
            for domain, key in (("vertex_label", "vertex_labels"), ("edge_label", "edge_labels"), ("face_label", "face_labels")):
                element_labels = [label for label in labels if label.get("rm_domain") == domain]
                assert {label["rm_element_id"] for label in element_labels} == set(panel[key])
                for label in element_labels:
                    verify_overview_label(label, panel, snapshot, vertex_positions, inverse, face_names)
            for label in labels:
                if label.get("rm_domain") in {"loop_label", "displayed_radial_loop"}:
                    if panel["layout"] == "stacked":
                        assert label.data.body == label["rm_element_id"]
                    else:
                        owner = snapshot["loops"][label["rm_element_id"]]["face"]
                        assert label.data.body.startswith(f"{face_names[owner]}(loop")
            failures.extend(overview_label_clearance(scene, panel_id, inverse))
        assert not failures, "\n".join(failures)
        if fixture["id"] == "cycles-context":
            verify_overview_cycle_styles(scene, by_panel[fixture["id"], "radial"], snapshot, vertex_positions, inverse)

    layout = fixture["presentation"].get("layout")
    if layout == "polygon_walk":
        verify_polygon_walk(scene, snapshot, fixture["presentation"], vertex_positions, inverse)
    if layout == "radial_book":
        base = fixture["presentation"]["cycle"]["base"]
        members = topology.cycle("radial", base)
        radial_links = snapshot["radial_links"][base]
        arcs = [obj for obj in scene.objects if obj.get("rm_cycle_domain") == "radial" and obj.get("rm_panel") == "spatial"]
        verify_radial_links(arcs, members, radial_links, base, ("next",))
        markers = {obj["rm_element_id"]: obj for obj in scene.objects if obj.get("rm_domain") == "spatial_loop_projection"}
        assert set(markers) == set(members)
        assert all(markers[member]["rm_loop_face"] == snapshot["loops"][member]["face"] for member in markers)
        assert {obj["rm_element_id"] for obj in scene.objects
                if obj.get("rm_domain") == "face" and obj.get("rm_highlight")} == {snapshot["loops"][member]["face"] for member in members}
        assert {obj["rm_element_id"] for obj in scene.objects
                if obj.get("rm_domain") == "vertex" and obj.get("rm_highlight")} == set(snapshot["edges"][base])
        assert {obj["rm_element_id"] for obj in scene.objects
                if obj.get("rm_domain") == "edge" and obj.get("rm_highlight")} == {base}
        schematic = [obj for obj in scene.objects if obj.get("rm_panel") == "schematic"]
        verify_link_chart(scene, schematic, members, radial_links, inverse)
        first, last = (vertex_positions[("spatial", identity)] for identity in snapshot["edges"][base])
        midpoint = (first + last) / 2
        axis = (last - first).normalized()
        camera_normal = scene.camera.rotation_quaternion @ Vector((0, 0, 1))
        away = -axis if axis.dot(camera_normal) > 0 else axis
        rear = first if away.dot(axis) < 0 else last
        presentation = fixture["presentation"]
        if base in presentation.get("leader_labels", []):
            leader = next(obj for obj in scene.objects if obj.name.endswith(f"/Labels/leader/{base}"))
            anchor = (inverse @ (curve_points(leader)[0] - first)).xy
            screen_edge = (inverse @ (last - first)).xy
            fraction = anchor.dot(screen_edge) / screen_edge.length_squared
            assert 0 < fraction < 1 and (anchor - screen_edge * fraction).length < 1e-5
        projection_distance = presentation.get("radial_projection_distance", 4.8) * presentation.get("model_scale", 1)
        section_centre = rear + away * projection_distance
        gap = presentation.get("radial_link_target_gap", 0.065) * presentation.get("model_scale", 1)
        verify_projected_radial(scene, base, markers, arcs, section_centre, axis,
                                snapshot["radial_entries"][base], gap)
        guides = {member: [] for member in members}
        for obj in scene.objects:
            if obj.get("rm_domain") == "loop_projection_guide":
                guides[obj["rm_element_id"]].append(obj)
        spatial = [obj for obj in scene.objects if obj.get("rm_panel") == "spatial"]
        sides = verify_inset_winding(spatial, members, snapshot, vertex_positions, presentation, "spatial")
        verify_radial_stroke_clearance(spatial, axis, inverse, scene.camera.data.ortho_scale / 1050)
        if members:
            verify_overview_cycle_styles(scene, scene, snapshot, vertex_positions, inverse)
        for panel_id in ("spatial", "schematic"):
            failures = overview_label_clearance(scene, panel_id, inverse)
            assert not failures, "\n".join(failures)
        visible_faces = set(presentation["face_labels"]) | {snapshot["loops"][member]["face"] for member in members}
        face_labels = {face: f"F{index}" for index, face in enumerate(
            (face for face in topology.faces if face in visible_faces), start=1)}
        selected_in_order = [member for face in face_labels for member in topology.faces[face] if member in members]
        occurrences = 3 if presentation.get("show_spatial_loop_labels", True) else 2
        for index, member in enumerate(selected_in_order, start=1):
            expected_label = f"{face_labels[snapshot['loops'][member]['face']]}(loop{index})"
            labels = [obj.data.body for obj in scene.objects
                      if obj.get("rm_domain") in {"displayed_radial_loop", "chart_label"}
                      and obj.get("rm_element_id") == member]
            assert labels == [expected_label] * occurrences
        for obj in spatial:
            if obj.get("rm_domain") in {"face_label", "vertex_label", "edge_label"}:
                verify_overview_label(obj, {**presentation, "id": "spatial"}, snapshot, vertex_positions, inverse, face_labels)
        for member, (start, end, glyph) in sides.items():
            assert glyph["rm_loop_edge"] == base
            marker = markers[member]
            projection = Vector(marker["rm_anchor_position"])
            anchor = midpoint + (projection - section_centre)
            winding = (end - start).normalized()
            assert abs((anchor - midpoint).dot(axis)) < 1e-5
            assert (anchor - start).cross(winding).length < 1e-5
            assert 0 < (anchor - start).dot(winding) < (end - start).length
            rear_corner = max((start, end), key=lambda corner: corner.dot(away))
            assert (Vector(marker["rm_guide_start"]) - rear_corner).length < 1e-5
            assert (projection - rear_corner).cross(away).length < 1e-5
            assert len(guides[member]) > 1
            for dash in guides[member]:
                assert dash.data.materials[0] == marker.data.materials[0] == glyph.data.materials[0]
                for point in curve_points(dash):
                    assert (point - rear_corner).cross(away).length < 1e-5
                    assert 0 < (point - rear_corner).dot(away) < (projection - rear_corner).dot(away)
        cards = {obj["rm_card_loop"]: obj for obj in schematic if "rm_card_loop" in obj}
        nodes = {obj["rm_element_id"]: obj for obj in schematic if obj.get("rm_domain") == "chart_node"}
        lowest_vertex = min((inverse @ vertex).y for vertex in vertex_positions.values())
        assert set(cards) == set(nodes) == set(members)
        for member, arrow in cards.items():
            loop = snapshot["loops"][member]
            face = loop["face"]
            assert arrow["rm_loop_face"] == face and arrow["rm_loop_edge"] == base
            assert arrow["rm_start_vertex"] == loop["vertex"]
            prefix = arrow.name.rsplit("/boundary/", 1)[0]
            outline = scene.objects[prefix + "/boundary"]
            boundary = snapshot["faces"][face]
            assert json.loads(outline["rm_boundary_loops"]) == boundary
            points = [outline.matrix_world @ Vector(point.co[:3]) for point in outline.data.splines[0].points]
            assert len(points) == len(boundary) + 1 and (points[0] - points[-1]).length < 1e-5
            flat = [(inverse @ point).xy for point in points]
            node = nodes[member]
            box = [(inverse @ (node.matrix_world @ vertex.co)).xy for vertex in node.data.vertices]
            assert max(p.y for p in box) < min(p.y for p in flat) and max(p.y for p in flat) < lowest_vertex
            side = boundary.index(member)
            edge_centre = (flat[side].x + flat[side + 1].x) / 2
            assert abs(sum(p.x for p in box) / len(box) - edge_centre) < 1e-5
            assert scene.objects[prefix + "/face label"].data.body == face_labels[face]
            for index, corner in enumerate(boundary):
                glyph = scene.objects[f"{prefix}/boundary/{corner}/head"]
                assert glyph["rm_boundary_loop"] == corner and glyph["rm_boundary_owner"] == face
                assert glyph["rm_boundary_next"] == snapshot["loops"][corner]["next"]
                first, last = (inverse @ point for point in points[index:index + 2])
                first_fraction, last_fraction = (0, 0.91) if corner == member else (0.23, 0.77)
                start, end = (inverse @ Vector(glyph[property_name]) for property_name in ("rm_arrow_start", "rm_arrow_end"))
                assert (first.xy.lerp(last.xy, first_fraction) - start.xy).length < 1e-5
                assert (first.xy.lerp(last.xy, last_fraction) - end.xy).length < 1e-5
                if corner == member:
                    assert (end.x > start.x) == (loop["vertex"] == snapshot["edges"][base][0])
            spatial_face = next(obj for obj in scene.objects if obj.get("rm_domain") == "face" and obj.get("rm_element_id") == face)
            assert scene.objects[prefix + "/face"].data.materials[0] == spatial_face.data.materials[0]
            assert arrow.data.materials[0] == sides[member][2].data.materials[0]
    print(f"Verified {scene.name}: {len(scene.objects)} objects; topology, identity, camera and text bounds")
print("Illustration scene verification passed")
