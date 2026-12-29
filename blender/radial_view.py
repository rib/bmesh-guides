"""Spatial mesh, face-local boundary diagrams, and a radial cross-section."""

import json
import math

from mathutils import Vector
from mathutils.geometry import normal


def draw_mesh(view, base, members, face_labels=None):
    faces = [view.topology.loops[member].face for member in members]
    view.settings = {**view.settings, "highlight_edge": base, "highlight_faces": faces,
                     "highlight_vertices": list(view.topology.edges[base]), "muted_context": True}
    view.surface(face_labels)


def face_card(view, base, member, x, y, size, face_labels):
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
    flat = [Vector((x, y)) + point * scale for point in flat]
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
                           head=min((0.18 if selected else 0.145) * size, (last - first).length * 0.22))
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
    view.text(f"card/{member}/face label", face_labels[face], x, y + span_y * scale * 0.52,
              0.26 * size, ink, "CENTER", "Cycle")


def draw_schematic(view, base, members, face_labels, loop_labels, context):
    view.panel_id = "schematic"
    if members:
        y = -2.96
        spacing = min(2.2, 4.68 / max(1, len(members) - 1))
        centres = context["draw_link_chart"](view, "radial", base, members, face_labels, loop_labels,
                                             y=y, spacing=spacing)
        for member, x in zip(members, centres):
            face_card(view, base, member, x, y + 1.18, min(0.95, spacing * 0.44), face_labels)
        context["draw_key"](view, "radial", y=y - 1.28)
    else:
        view.text("empty radial", f"{base}.radial_start = None", 0, -2.96, 0.33, align="CENTER")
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


def build_book(view, context):
    base = view.settings["cycle"]["base"]
    members = view.topology.cycle("radial", base)
    face_labels, loop_labels = radial_display_labels(view, members)
    view.panel_id = "spatial"
    draw_mesh(view, base, members, face_labels=face_labels)
    draw_spatial_cycle(view, base, members, loop_labels)
    draw_schematic(view, base, members, face_labels, loop_labels, context)
