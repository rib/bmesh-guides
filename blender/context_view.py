"""Orthographic views of three adjacency cycles attached to the same mesh."""

from math import ceil

from mathutils import Matrix, Vector


def disk_link(view, base, source, destination, first, last, control, material):
    target = last
    departure, approach = control - first, control - last
    first = first + departure.normalized() * min(0.055, departure.length / 3)
    last = last + approach.normalized() * min(0.12, approach.length / 3)
    points = []
    for index in range(25):
        fraction = index / 24
        position = first * (1 - fraction) ** 2 + control * (2 * fraction * (1 - fraction)) + last * fraction ** 2
        points.append(view.screen(*view.project(position), depth=3.9))
    path, arrow = view.cycle_arrow(f"disk/{source}/next", points, view.front, material,
                                  source, "disk_link_arc")
    arrow["rm_disk_arc"] = path.name
    arrow["rm_link_target"] = list(target)
    arrow["rm_cycle_domain"] = "disk"
    arrow["rm_cycle_base"] = base
    arrow["rm_from"] = source
    arrow["rm_to"] = destination


def zoom_panel(view, panel):
    zoom = panel.get("zoom", 1)
    if zoom == 1:
        return
    if zoom <= 0:
        raise ValueError("Panel zoom must be positive")
    centre = view.screen(*panel["model_offset"], depth=0)
    transform = Matrix.Translation(centre) @ Matrix.Scale(zoom, 4) @ Matrix.Translation(-centre)
    view.scene.view_layers[0].update()
    point_properties = ("rm_arrow_start", "rm_arrow_end", "rm_anchor_position",
                        "rm_section_origin", "rm_guide_start", "rm_link_target")
    for obj in view.scene.objects:
        if obj == view.camera or obj.get("rm_panel") != panel["id"]:
            continue
        obj.matrix_world = transform @ obj.matrix_world
        for name in point_properties:
            if name in obj:
                obj[name] = list(transform @ Vector(obj[name]))
        for name in ("rm_section_radius", "rm_perimeter_inset"):
            if name in obj:
                obj[name] *= zoom


def draw_disk_links(view, panel, members):
    if not members or not panel.get("show_cycle_links", True):
        return
    base, material = panel["base"], panel["colour"]
    vertex = view.positions[base]
    sources, targets = {}, {}
    source_fractions = panel.get("disk_link_source_fractions", {})
    for edge_id in members:
        endpoints = view.topology.edges[edge_id]
        other = endpoints[1] if endpoints[0] == base else endpoints[0]
        end = view.positions[other]
        sources[edge_id] = view.screen(*view.project(vertex.lerp(end, source_fractions.get(edge_id, 0.48))), depth=3.9)
        targets[edge_id] = view.screen(*view.project(vertex.lerp(end, 0.37)), depth=3.9)
    centre = view.screen(*view.project(vertex), depth=3.9)
    control_offsets = panel.get("disk_link_controls", {})
    for member, successor in zip(members, members[1:] + members[:1]):
        first, last = sources[member], targets[successor]
        midpoint = (first + last) / 2
        outward = midpoint - centre
        outward -= view.front * outward.dot(view.front)
        if outward.length < 1e-5:
            outward = view.up.copy()
        control = midpoint + outward.normalized() * 0.55
        if member in control_offsets:
            control = view.screen(*(Vector(panel["model_offset"]) + Vector(control_offsets[member])), depth=3.9)
        disk_link(view, base, member, successor, first, last, control, material)


def chart_arrow(view, name, corners, material):
    corners = [view.screen(*corner, depth=4.02) for corner in corners]
    points = [corners[0]]
    for first, last in zip(corners, corners[1:]):
        steps = max(1, ceil((last - first).length / 0.04))
        points.extend(first.lerp(last, index / steps) for index in range(1, steps + 1))
    path, head = view.cycle_arrow(name, points, view.front, material, collection="Layout")
    head["rm_chart_arc"] = path.name
    return head


def draw_link_chart(view, domain, base, members, face_labels, loop_labels, *, y=-2.10, spacing=1.59):
    if not members:
        return
    half_width, half_height = 0.61, 0.22
    centres = [(index - (len(members) - 1) / 2) * spacing for index in range(len(members))]
    for member, x in zip(members, centres):
        corners = [view.screen(x + dx, y + dy, depth=3.75) for dx, dy in
                   ((-half_width, -half_height), (half_width, -half_height),
                    (half_width, half_height), (-half_width, half_height))]
        view.mesh(f"chart/{member}/box", corners, [(0, 1, 2, 3)], "panel", "Layout", member, "chart_node")
        view.stroke(f"chart/{member}/border", corners + corners[:1], "rule", 0.009, "Layout")
        label = view.text(f"chart/{member}/label", loop_labels.get(member, member), x, y, 0.255, "ink", "CENTER")
        label["rm_element_id"] = member
        label["rm_domain"] = "chart_label"

    incoming = half_width + 0.052
    for index, member in enumerate(members):
        successor_index = (index + 1) % len(members)
        successor = members[successor_index]
        source_x, target_x = centres[index], centres[successor_index]
        if successor_index:
            forward = [(source_x + half_width, y + 0.095), (target_x - incoming, y + 0.095)]
            reverse = [(target_x - half_width, y - 0.095), (source_x + incoming, y - 0.095)]
        else:
            forward = [(source_x + half_width, y - 0.10), (source_x + 0.82, y - 0.33),
                       (source_x + 0.82, y - 0.56), (target_x - 0.82, y - 0.56),
                       (target_x - 0.82, y - 0.33), (target_x - incoming, y - 0.10)]
            reverse = [(target_x - half_width, y + 0.07), (target_x - 1.05, y - 0.21),
                       (target_x - 1.05, y - 0.82), (source_x + 1.05, y - 0.82),
                       (source_x + 1.05, y - 0.21), (source_x + incoming, y + 0.07)]
        head = chart_arrow(view, f"chart/{member}/next", forward, "radial_next")
        head["rm_chart_from"], head["rm_chart_to"], head["rm_chart_direction"] = member, successor, "next"
        head = chart_arrow(view, f"chart/{successor}/prev", reverse, "radial_prev")
        head["rm_chart_from"], head["rm_chart_to"], head["rm_chart_direction"] = successor, member, "prev"

    first_x = centres[0]
    entry = chart_arrow(view, "chart/entry", [(first_x, y + 0.56), (first_x, y + half_height + 0.055)], "radial_entry")
    entry["rm_chart_entry"] = members[0]
    view.sphere("chart/entry dot", view.screen(first_x, y + 0.56, depth=4.02), 0.044, "radial_entry", "Layout")
    entry_field = {"disk": "disk_start", "radial": "radial_start", "loop": "loop_start"}[domain]
    base_label = face_labels.get(base, base) if domain == "loop" else base
    view.text("chart/entry label", f"{base_label}.{entry_field}", first_x, y + 0.81, 0.255, "radial_entry", "CENTER")
    return centres


def build_context(view, radial):
    settings = view.settings
    radial_members = list(dict.fromkeys(member for panel in settings["panels"] if panel["domain"] == "radial"
                                       for member in view.topology.cycle("radial", panel["base"])))
    face_labels, loop_labels = radial["radial_display_labels"](view, radial_members)
    for panel in settings["panels"]:
        if panel["domain"] != "loop":
            continue
        face = face_labels.get(panel["base"], panel["base"])
        number = 1
        for member in view.topology.cycle("loop", panel["base"]):
            if member in loop_labels:
                continue
            while f"{face}(loop{number})" in loop_labels.values():
                number += 1
            loop_labels[member] = f"{face}(loop{number})"

    panel = next(item for item in settings["panels"] if item["id"] == view.panel_id)
    view.settings = {**settings, **panel}
    view.set_positions()
    domain, base = panel["domain"], panel["base"]
    members = view.topology.cycle(domain, base)
    if domain == "radial":
        radial["draw_mesh"](view, base, members, face_labels=face_labels)
        radial["draw_spatial_cycle"](view, base, members, loop_labels)
    else:
        view.surface(face_labels)
        if domain == "loop":
            view.draw_face_cycle(base, loop_labels)
        else:
            draw_disk_links(view, panel, members)
    zoom_panel(view, panel)
    draw_link_chart(view, domain, base, members, face_labels, loop_labels)
    draw_key(view, domain)


def draw_key(view, domain, *, y=-3.38):
    x = -1.57 if domain == "disk" else -2.56
    for word, direction, material in (("next", 1, "radial_next"), ("prev", -1, "radial_prev")):
        chart_arrow(view, f"legend/{word}", [(x - direction * 0.26, y), (x + direction * 0.26, y)], material)
        view.text(f"legend/name/{word}", word, x + 0.43, y, 0.255, "ink")
        x += 2.03
    if domain != "disk":
        view.winding_arrow("legend/loop", view.screen(x - 0.26, y), view.screen(x + 0.26, y),
                           view.front, "face_ink0", "Layout")
        view.text("legend/name/loop", "loop", x + 0.43, y, 0.255, "ink")
