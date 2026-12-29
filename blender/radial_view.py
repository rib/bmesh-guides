"""Spatial mesh, face-local boundary diagrams, and a radial cross-section."""

import json
import math

from mathutils import Matrix, Vector
from mathutils.geometry import normal


def draw_mesh(view, base, members, face_labels=None):
    faces = [view.topology.loops[member].face for member in members]
    view.settings = {**view.settings, "highlight_edge": base, "highlight_faces": faces,
                     "highlight_vertices": list(view.topology.edges[base]), "muted_context": True}
    view.surface(face_labels)


def face_card(view, base, member, x, size, node_y, face_labels):
    loop = view.topology.loops[member]
    face = loop.face
    boundary = view.topology.faces[face]
    positions = view.topology.vertices
    start_id, end_id = view.topology.edges[base]
    start, end = Vector(positions[start_id]), Vector(positions[end_id])
    along = (end - start).normalized()
    midpoint = (start + end) / 2
    points = [Vector(positions[view.topology.loops[corner].vertex]) - midpoint for corner in boundary]
    winding = along if loop.vertex == start_id else -along
    inward = normal(points).cross(winding).normalized()
    flat = [Vector((point.dot(along), point.dot(inward))) for point in points]
    span_x = 2 * max(abs(point.x) for point in flat)
    span_y = max(point.y for point in flat) - min(point.y for point in flat)
    scale = min(1.94 / span_x, 1.13 / span_y) * size
    flat = [Vector((x, 0.24)) + point * scale for point in flat]
    fill = view.face_material(face)
    faint = view.face_material(face, "face_outline")
    ink = view.face_material(face, "face_ink")
    view.mesh(f"card/{member}/face", [view.screen(*point, depth=3.55) for point in flat],
                        [tuple(range(len(flat)))], fill, "Cycle", face, "boundary_face")
    outline = view.stroke(f"card/{member}/boundary", [view.screen(*point, depth=3.7) for point in flat + flat[:1]],
                          faint, 0.012, "Cycle")
    outline["rm_boundary_loops"] = json.dumps(boundary)
    for index, corner in enumerate(boundary):
        first, last = flat[index], flat[(index + 1) % len(flat)]
        selected = corner == member
        start_fraction, end_fraction = (0, 0.91) if selected else (0.23, 0.77)
        arrow = view.arrow(f"card/{member}/boundary/{corner}",
                           [view.screen(*first.lerp(last, fraction), depth=3.82)
                            for fraction in (start_fraction, end_fraction)],
                           ink if selected else faint, (0.023 if selected else 0.010) * size, "Cycle",
                           head=min((0.18 if selected else 0.09) * size, (last - first).length * 0.22))
        arrow["rm_boundary_owner"] = face
        arrow["rm_boundary_loop"] = corner
        arrow["rm_boundary_next"] = view.topology.loops[corner].next
        if selected:
            arrow["rm_card_loop"] = member
            arrow["rm_loop_face"] = face
            arrow["rm_loop_edge"] = base
            arrow["rm_start_vertex"] = loop.vertex
            view.sphere(f"card/{member}/start corner", view.screen(*first, depth=3.82),
                        0.049 * size, ink, "Cycle")
    view.text(f"card/{member}/face label", face_labels[face], x, 0.24 + span_y * scale * 0.52,
              0.26 * size, ink, "CENTER", "Cycle")
    view.stroke(f"card/{member}/loop identity", [view.screen(x, 0.23, 3.76), view.screen(x, node_y + 0.14, 3.76)],
                ink, 0.009, "Cycle", member, "loop_identity")


NODE_STRAIGHT_HALF = 0.44
NODE_CAP_RADIUS = 0.165


def loop_node(view, member, x, y, label):
    face = view.topology.loops[member].face
    points = []
    for side in (1, -1):
        for index in range(13):
            angle = math.pi * (index / 12 - 0.5)
            points.append(view.screen(x + side * (NODE_STRAIGHT_HALF + math.cos(angle) * NODE_CAP_RADIUS),
                                      y + side * math.sin(angle) * NODE_CAP_RADIUS, 4.02))
    node = view.mesh(f"radial/node/{member}", points, [tuple(range(len(points)))],
                     view.face_material(face, "face_ink"), "Cycle", member, "radial_loop")
    node["rm_loop_face"] = face
    node["rm_loop_edge"] = view.topology.loops[member].edge
    node["rm_anchor_position"] = list(view.screen(x, y, 4.02))
    node["rm_node_straight_half"] = NODE_STRAIGHT_HALF
    node["rm_node_cap_radius"] = NODE_CAP_RADIUS
    loop_text(view, f"radial/node/{member}/label", member, label, x, y, 0.24, "white", "Cycle")


def radial_arrow(view, base, source, destination, points, width=0.016, head=0.13, direction="next"):
    colour = "radial_next" if direction == "next" else "radial_prev"
    arrow = view.arrow(f"radial/{source}/{direction}", points, colour, width, "Cycle", head=head)
    arrow["rm_cycle_domain"] = "radial"
    arrow["rm_cycle_base"] = base
    arrow["rm_link_direction"] = direction
    arrow["rm_from"] = source
    arrow["rm_to"] = destination
    return arrow


def link_nodes(view, base, members, node_centres, y):
    for index, member in enumerate(members[:-1]):
        successor = members[index + 1]
        first, last = node_centres[member], node_centres[successor]
        next_path = [(first + 0.59, y + 0.06), (last - 0.59, y + 0.06)]
        prev_path = [(last - 0.51, y - 0.15), (last - 0.77, y - 0.37),
                     (first + 0.77, y - 0.37), (first + 0.51, y - 0.15)]
        radial_arrow(view, base, member, successor, [view.screen(*point, depth=3.92) for point in next_path])
        radial_arrow(view, base, successor, member, [view.screen(*point, depth=3.92) for point in prev_path],
                     width=0.013, head=0.12, direction="prev")

    first, last = node_centres[members[0]], node_centres[members[-1]]
    next_path = [(last + 0.51, y - 0.15), (last + 0.91, y - 0.48),
                 (last + 0.91, -1.73), (first - 0.91, -1.73),
                 (first - 0.91, y - 0.48), (first - 0.51, y - 0.15)]
    prev_path = [(first - 0.605, y - 0.02), (first - 1.25, y - 0.45),
                 (first - 1.25, -2.15), (last + 1.25, -2.15),
                 (last + 1.25, y - 0.45), (last + 0.605, y - 0.02)]
    radial_arrow(view, base, members[-1], members[0], [view.screen(*point, depth=3.92) for point in next_path])
    radial_arrow(view, base, members[0], members[-1], [view.screen(*point, depth=3.92) for point in prev_path],
                 width=0.013, head=0.12, direction="prev")
    entry = view.arrow("radial entry", [view.screen(first - 1.85, y + 0.09),
                                        view.screen(first - 0.578, y + 0.09)], "ink", 0.013, "Cycle", head=0.13)
    entry["rm_entry_edge"] = base
    entry["rm_entry_loop"] = members[0]
    view.text("radial entry label", f"{base}.radial_start", first - 1.14, y + 0.29, 0.24, align="CENTER")
    if len(members) > 1:
        label_x = (first + node_centres[members[1]]) / 2
        view.text("radial next key", "radial next", label_x, y + 0.23, 0.24, "radial_next", "CENTER")
        view.text("radial prev key", "radial prev", label_x, y - 0.56, 0.24, "muted", "CENTER")


SCHEMATIC_SCALE = 0.54


def draw_schematic(view, base, members, face_labels, loop_labels):
    view.panel_id = "schematic"
    if members:
        distance = min(3.32, 6.64 / max(1, len(members) - 1))
        left = 2.15 - distance * (len(members) - 1) / 2
        node_centres = {member: left + index * distance for index, member in enumerate(members)}
        size = distance / 3.32
        node_y = -0.60
        for member, x in node_centres.items():
            face_card(view, base, member, x, size, node_y, face_labels)
            loop_node(view, member, x, node_y, loop_labels[member])
        link_nodes(view, base, members, node_centres, node_y)
    else:
        view.text("empty radial", f"{base}.radial_start = None", 0, 0, 0.33)
    view.scene.view_layers[0].update()
    transform = Matrix.Translation(view.screen(4.10, 0.38, depth=2)) @ Matrix.Scale(SCHEMATIC_SCALE, 4)
    for obj in view.scene.objects:
        if obj.get("rm_panel") != "schematic":
            continue
        obj.matrix_world = transform @ obj.matrix_world
        for property_name in ("rm_arrow_start", "rm_arrow_end", "rm_anchor_position"):
            if property_name in obj:
                obj[property_name] = list(transform @ Vector(obj[property_name]))
    view.scene["rm_schematic_scale"] = SCHEMATIC_SCALE
    view.panel_id = None


def radial_sectors(members, directions, horizontal, vertical):
    angles = {member: math.atan2(direction.dot(vertical), direction.dot(horizontal))
              for member, direction in directions.items()}
    successors = members[1:] + members[:1]
    forward = sum((angles[successor] - angles[member]) % math.tau
                  for member, successor in zip(members, successors))
    sign = 1 if forward <= len(members) * math.pi else -1
    for member, successor in zip(members, successors):
        sweep = sign * ((sign * (angles[successor] - angles[member])) % math.tau or math.tau)
        yield member, successor, angles[member], sweep


def loop_text(view, name, member, label, x, y, size, material, collection, align="CENTER"):
    text = view.text(name, label, x, y, size, material, align, collection)
    text["rm_element_id"] = member
    text["rm_domain"] = "displayed_radial_loop"


def projected_entry(view, base, member, target, outward):
    x, y = view.project(target)
    lateral = Vector(view.project(outward)).normalized()
    upwards = Vector((-lateral.y, lateral.x))
    offset = lateral * 0.62 + upwards * 0.75
    tick = view.screen(x, y, depth=3.9)
    start = view.screen(x + offset.x, y + offset.y, depth=3.9)
    direction = (tick - start).normalized()
    end = tick - direction * 0.095
    mark = view.sphere("radial entry dot", start, 0.053, "radial_entry", "Cycle", base, "radial_entry_dot")
    mark["rm_anchor_position"] = list(start)
    leader = view.stroke("radial entry leader", [start, end], "radial_entry", 0.008, "Cycle")
    leader["rm_entry_edge"] = base
    leader["rm_entry_loop"] = member
    head_base = end - direction * 0.13
    head = view.chevron("radial entry chevron", head_base, end, view.front,
                   "radial_entry", 0.010, 0.058, "Cycle")
    leader["rm_entry_head"] = head.name
    label_height = view.settings.get("radial_entry_label_height", 0.23)
    view.text("radial entry label", f"{base}.radial_start", x + offset.x, y + offset.y + label_height,
              view.settings.get("label_size", 0.19),
              "radial_entry", "CENTER", "Labels")


def projected_radial_ring(view, base, members, centre, axis, offsets, radius, loop_labels):
    directions = {member: offset.normalized() for member, offset in offsets.items()}
    horizontal = directions[members[0]]
    vertical = axis.cross(horizontal)
    target_gap = view.settings.get("radial_link_target_gap", 0.065)
    if not math.isfinite(target_gap) or target_gap < 0:
        raise ValueError("Radial link target gap must be nonnegative")
    target_gap *= view.settings.get("model_scale", 1)
    for member, direction in directions.items():
        face = view.topology.loops[member].face
        ink = view.face_material(face, "face_ink")
        tick_tip = centre + direction * (radius + 0.057)
        view.stroke(f"{member}/ring tick", [centre + direction * (radius - 0.061), tick_tip],
                    ink, 0.018, "Cycle", member, "projected_radial_tick")
        if member in view.settings.get("leader_labels", []):
            view.label(member, tick_tip, ink, loop_labels[member], domain="displayed_radial_loop")
            continue
        screen_direction = Vector(view.project(direction)).normalized()
        label = centre + direction * (radius + 0.25 + 0.08 * max(0, screen_direction.y))
        alignment = "LEFT" if screen_direction.x > 0.6 else "RIGHT" if screen_direction.x < -0.6 else "CENTER"
        loop_text(view, f"{member}/projection label", member, loop_labels[member], *view.project(label),
                  view.settings.get("label_size", 0.18), ink, "Labels", align=alignment)
    for member, successor, start, sweep in radial_sectors(members, directions, horizontal, vertical):
        gap = min(target_gap / radius, abs(sweep) * 0.20)
        extent = sweep - math.copysign(gap, sweep)
        steps = max(4, math.ceil(abs(extent) * 128 / math.tau))
        angles = [start + extent * step / steps for step in range(steps + 1)]
        points = [centre + radius * (horizontal * math.cos(angle) + vertical * math.sin(angle)) for angle in angles]
        path, head = view.cycle_arrow(f"radial/{member}/next", points, axis, "radial_next",
                                      member, "projected_radial_arc")
        path["rm_section_origin"] = list(centre)
        path["rm_section_normal"] = list(axis)
        path["rm_section_radius"] = radius
        head["rm_radial_arc"] = path.name
        head["rm_cycle_domain"] = "radial"
        head["rm_cycle_base"] = base
        head["rm_link_direction"] = "next"
        head["rm_from"] = member
        head["rm_to"] = successor

    first = members[0]
    projected_entry(view, base, first, centre + directions[first] * (radius + 0.057), directions[first])


def draw_spatial_cycle(view, base, members, loop_labels):
    if not members:
        return
    previous_panel = view.panel_id
    view.panel_id = previous_panel or "spatial"
    first, last = [view.positions[vertex] for vertex in view.topology.edges[base]]
    centre = (first + last) / 2
    axis = (last - first).normalized()
    away = -axis if axis.dot(view.front) > 0 else axis
    rear = first if away.dot(axis) < 0 else last
    model_scale = view.settings.get("model_scale", 1)
    projection_distance = view.settings.get("radial_projection_distance", 4.8) * model_scale
    if not math.isfinite(projection_distance) or projection_distance <= 0:
        raise ValueError("Radial projection distance must be positive")
    section_centre = rear + away * projection_distance
    offsets = {}
    for member in members:
        loop = view.topology.loops[member]
        sides, face_normal = view.face_perimeter(loop.face, {member})
        start, end = sides[member]
        winding = (end - start).normalized()
        length_to_midplane = (centre - start).dot(winding)
        if not 0 < length_to_midplane < (end - start).length:
            raise ValueError(f"Inset loop {member} misses the plane through the edge midpoint")
        anchor = start + winding * length_to_midplane
        offsets[member] = anchor - centre
        ink = view.face_material(loop.face, "face_ink")
        fraction = view.settings.get("radial_winding_arrow_fractions", {}).get(member)
        tip = anchor.lerp(end, 0.53) if fraction is None else start.lerp(end, fraction)
        view.winding_arrow(member, start, tip, face_normal, ink, "Loops", member)
        projection = section_centre + offsets[member]
        guide_start = end if (end - start).dot(away) > 0 else start
        view.dashed_stroke(f"{member}/projection guide", guide_start + away * 0.07, projection - away * 0.09,
                           ink, 0.015, "Cycle", member, "loop_projection_guide", pattern=(0.028, 0.20))
        marker = view.sphere(f"{member}/projection", projection, 0.045, ink, "Cycle", member, "spatial_loop_projection")
        marker["rm_loop_face"] = loop.face
        marker["rm_anchor_position"] = list(projection)
        marker["rm_guide_start"] = list(guide_start)
        if view.settings.get("show_spatial_loop_labels", True):
            x, y = view.project(anchor)
            outward = Vector(view.project(offsets[member])).normalized()
            x_offset, y_offset = view.settings.get("spatial_loop_label_offsets", {}).get(member, outward * 0.30)
            loop_text(view, f"{member}/label", member, loop_labels[member], x + x_offset, y + y_offset, 0.19, ink, "Labels")
    radius = max(offset.length for offset in offsets.values()) + 0.32 * model_scale
    projected_radial_ring(view, base, members, section_centre, axis, offsets, radius, loop_labels)
    view.panel_id = previous_panel


def radial_display_labels(view, members):
    member_set = set(members)
    visible_faces = set(view.settings["face_labels"]) | {view.topology.loops[member].face for member in members}
    face_labels = {face: f"F{index}" for index, face in enumerate(
        (face for face in view.topology.faces if face in visible_faces), start=1)}
    loops_in_face_order = [member for face in face_labels for member in view.topology.faces[face] if member in member_set]
    loop_labels = {member: f"{face_labels[view.topology.loops[member].face]}(loop{index})"
                   for index, member in enumerate(loops_in_face_order, start=1)}
    return face_labels, loop_labels


def build_book(view):
    base = view.settings["cycle"]["base"]
    members = view.topology.cycle("radial", base)
    face_labels, loop_labels = radial_display_labels(view, members)
    draw_mesh(view, base, members, face_labels=face_labels)
    draw_spatial_cycle(view, base, members, loop_labels)
    draw_schematic(view, base, members, face_labels, loop_labels)
    view.stroke("divider", [view.screen(1.93, 2.49), view.screen(1.93, -2.42)], "rule", 0.008, "Layout")
    if members:
        entry = view.topology.loops[members[0]]
        loop_ink = view.face_material(entry.face, "face_ink")
        view.winding_arrow("key/loop", view.screen(-7.70, -3.22), view.screen(-7.22, -3.22),
                           view.front, loop_ink, "Layout")
        view.text("key/loop label", "per-face Loop", -7.08, -3.22, 0.17, "muted")
        key_centre = view.screen(-5.32, -3.49)
        radial_key = [key_centre + 0.34 * (view.right * math.cos(angle) + view.up * math.sin(angle))
                      for angle in (math.radians(142 - 104 * index / 24) for index in range(25))]
        view.stroke("key/radial arc", radial_key, "radial_next", 0.010, "Layout")
        view.chevron("key/radial chevron", radial_key[19], radial_key[-1], view.front,
                 "radial_next", 0.013, 0.066, "Layout")
        view.text("key/radial label", "Radial next", -4.89, -3.22, 0.17, "muted")
