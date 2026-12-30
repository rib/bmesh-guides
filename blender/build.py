"""Generate editable, camera-ready radial mesh illustrations inside Blender."""

import argparse
import importlib.util
import json
import math
import os
from pathlib import Path
import runpy
import shutil
import subprocess
import sys
import tempfile

import bpy
from mathutils import Matrix, Quaternion, Vector
from mathutils.geometry import normal


ROOT = Path(__file__).resolve().parent
ILLUSTRATIONS = ROOT.parent / "assets" / "illustrations"
OWNER = "radial-mesh-illustrations-v1"
SOURCE_FILES = ("build.py", "context_view.py", "radial_view.py", "pack_asset.py", "radial_topology.py", "fixtures.json", "styles.json",
                "verify_scene.py", "test_topology.py", "README.md", "AGENTS.md")
module_spec = importlib.util.spec_from_file_location("radial_illustration_topology", ROOT / "radial_topology.py")
topology_module = importlib.util.module_from_spec(module_spec)
sys.modules[module_spec.name] = topology_module
module_spec.loader.exec_module(topology_module)
Topology = topology_module.Topology


def enum_value(owner, property_name, preferred):
    identifiers = {item.identifier for item in owner.bl_rna.properties[property_name].enum_items}
    try:
        setattr(owner, property_name, preferred)
    except (TypeError, ValueError) as error:
        raise ValueError(f"{property_name}: {preferred} unavailable; RNA choices: {sorted(identifiers)}; {error}") from error


def colour(hexadecimal):
    channels = [int(hexadecimal[index:index + 2], 16) / 255 for index in (1, 3, 5)]
    return tuple(value / 12.92 if value <= 0.04045 else ((value + 0.055) / 1.055) ** 2.4
                 for value in channels) + (1.0,)


def camera_orientation(direction):
    direction = Vector(direction).normalized()
    world_up = Vector((0, 1, 0)) if abs(direction.z) > 0.99 else Vector((0, 0, 1))
    right = world_up.cross(direction).normalized()
    up = direction.cross(right).normalized()
    return Matrix((right, up, direction)).transposed().to_quaternion()


def mark(datablock):
    datablock["rm_owner"] = OWNER
    return datablock


def clear_generated():
    staging_scene = None
    if all(scene.get("rm_owner") == OWNER for scene in bpy.data.scenes):
        staging_scene = bpy.data.scenes.new("RM rebuild staging")
    for scene in list(bpy.data.scenes):
        if scene.get("rm_owner") == OWNER:
            bpy.data.scenes.remove(scene)
    for objects in (bpy.data.objects, bpy.data.collections, bpy.data.meshes, bpy.data.curves,
                    bpy.data.cameras, bpy.data.materials, bpy.data.worlds, bpy.data.texts):
        for datablock in list(objects):
            if datablock.get("rm_owner") == OWNER:
                objects.remove(datablock)
    return staging_scene


def inset_perimeter(points, face_normal, inset, face):
    if not math.isfinite(inset) or inset <= 0:
        raise ValueError(f"Face {face} needs a positive perimeter inset")
    directions = [(last - first).normalized() for first, last in zip(points, points[1:] + points[:1])]
    inward = [face_normal.cross(direction) for direction in directions]
    perimeter = []
    for index, point in enumerate(points):
        previous, outgoing = inward[index - 1], inward[index]
        denominator = 1 + previous.dot(outgoing)
        if denominator < 1e-6:
            raise ValueError(f"Cannot inset the folded corner of face {face}")
        perimeter.append(point + (previous + outgoing) * (inset / denominator))
    for index, point in enumerate(perimeter):
        next_point = perimeter[(index + 1) % len(perimeter)]
        if (next_point - point).dot(directions[index]) <= 1e-6:
            raise ValueError(f"Perimeter inset collapses a side of face {face}; choose a smaller inset")
    return perimeter



class Illustration:
    def __init__(self, fixture, style, style_name, engine, view=None, panel=None, states=None):
        self.fixture = fixture
        self.states = states
        self.topology = states["before"] if states else Topology(fixture)
        self.settings = fixture["presentation"]
        self.style = style
        self.panel_id = panel["id"] if panel else None
        suffix = f"-{self.panel_id}" if panel else ""
        scene_name = fixture["scene"] + (f" / {self.panel_id}" if panel else "")
        self.scene = mark(bpy.data.scenes.new(scene_name))
        if panel:
            self.scene["rm_panel"] = self.panel_id
        self.scene["rm_fixture"] = fixture["id"]
        self.scene["rm_style"] = style_name
        default_filename = f"{fixture['id']}{suffix}-{style_name}.png"
        self.scene["rm_render_filename"] = fixture.get("render_filenames", {}).get(style_name, default_filename)
        self.scene["rm_style_config"] = json.dumps(style, sort_keys=True)
        self.scene["rm_source"] = fixture["source"]
        snapshot = {key: state.snapshot() for key, state in states.items()} if states else self.topology.snapshot()
        self.scene["rm_topology"] = json.dumps(snapshot, sort_keys=True)
        self.scene["rm_presentation"] = json.dumps(self.settings, sort_keys=True)
        self.collections = {}
        for name in ("Surface", "Vertices", "Edges", "Loops", "Labels", "Cycle", "Layout"):
            collection = mark(bpy.data.collections.new(f"{fixture['id']}/{name}"))
            self.scene.collection.children.link(collection)
            self.collections[name] = collection
        self.materials = {}
        faces = self.topology.faces
        if states:
            faces = dict.fromkeys(face for state in states.values() for face in state.faces)
        self.face_indices = {face: index % len(style["faces"]) for index, face in enumerate(faces)}
        for name, value in style.items():
            if isinstance(value, str) and value.startswith("#"):
                self.materials[name] = self.material(name, value)
        for index, value in enumerate(style["faces"]):
            self.materials[f"face{index}"] = self.material(f"face{index}", value)
            self.materials[f"face_ink{index}"] = self.material(f"face_ink{index}", style["face_ink"][index])
            self.materials[f"face_outline{index}"] = self.material(f"face_outline{index}", style["face_outline"][index])
        camera_data = mark(bpy.data.cameras.new(f"{fixture['id']}/Camera"))
        enum_value(camera_data, "type", "ORTHO")
        camera_data.ortho_scale = self.settings.get("ortho_scale", 12.8)
        self.camera = self.object("Camera", camera_data, "Layout")
        direction = Vector(view or self.settings["view"]).normalized()
        self.camera.location = direction * 20
        self.camera.rotation_mode = "QUATERNION"
        self.camera.rotation_quaternion = (camera_orientation(direction)
                                           @ Quaternion(Vector((0, 0, 1)), math.radians(self.settings.get("camera_roll", 0))))
        self.right = self.camera.rotation_quaternion @ Vector((1, 0, 0))
        self.up = self.camera.rotation_quaternion @ Vector((0, 1, 0))
        self.front = self.camera.rotation_quaternion @ Vector((0, 0, 1))
        self.scene.camera = self.camera
        self.scene.render.engine = engine
        if hasattr(self.scene, "eevee"):
            self.scene.eevee.taa_render_samples = 256
        self.scene.render.resolution_x, self.scene.render.resolution_y = self.settings.get("resolution", style["resolution"])
        self.scene.render.resolution_percentage = 100
        enum_value(self.scene.render.image_settings, "file_format", "PNG")
        enum_value(self.scene.render.image_settings, "color_mode", "RGBA")
        self.scene.render.film_transparent = False
        self.scene.render.filepath = str(ROOT / "renders" / self.scene["rm_render_filename"])
        enum_value(self.scene.render.image_settings, "color_depth", "8")
        enum_value(self.scene.view_settings, "view_transform", "Standard")
        enum_value(self.scene.view_settings, "look", "None")
        self.scene.view_settings.exposure = 0
        self.scene.view_settings.gamma = 1
        world = mark(bpy.data.worlds.new(f"{fixture['id']}/World"))
        world.use_nodes = True
        background = next(node for node in world.node_tree.nodes if node.type == "BACKGROUND")
        background.inputs[0].default_value = colour(style["background"])
        background.inputs[1].default_value = 1
        self.scene.world = world
        if not states:
            self.set_positions()

    def set_positions(self):
        rotation = Matrix.Identity(3).to_quaternion()
        if "model_view" in self.settings:
            desired_orientation = camera_orientation(self.settings["model_view"])
            model_roll = Quaternion(Vector((0, 0, 1)), math.radians(self.settings.get("model_roll", 0)))
            rotation = self.camera.rotation_quaternion @ (desired_orientation @ model_roll).inverted()
        if "model_rotation" in self.settings:
            model_rotation = self.settings["model_rotation"]
            rotation = rotation @ Quaternion(Vector(model_rotation["axis"]), math.radians(model_rotation["degrees"]))
        self.positions = {identity: (rotation @ Vector(position)) * self.settings.get("model_scale", 1)
                          + self.screen(*self.settings["model_offset"], depth=0)
                          for identity, position in self.topology.vertices.items()}

    def material(self, name, value):
        prefix = self.fixture["id"] + (f"/{self.panel_id}" if self.panel_id else "")
        material = mark(bpy.data.materials.new(f"{prefix}/{name}"))
        material.diffuse_color = colour(value)
        material.use_nodes = True
        nodes = material.node_tree.nodes
        output = next(node for node in nodes if node.type == "OUTPUT_MATERIAL")
        shader = nodes.new("ShaderNodeEmission")
        shader.inputs[0].default_value = colour(value)
        shader.inputs[1].default_value = 1
        opacity = self.settings.get("face_opacity", 1) if name.startswith("face") and name[4:].isdigit() else 1
        if opacity < 1:
            transparent = nodes.new("ShaderNodeBsdfTransparent")
            mixture = nodes.new("ShaderNodeMixShader")
            mixture.inputs[0].default_value = opacity
            material.node_tree.links.new(transparent.outputs[0], mixture.inputs[1])
            material.node_tree.links.new(shader.outputs[0], mixture.inputs[2])
            material.node_tree.links.new(mixture.outputs[0], output.inputs[0])
            enum_value(material, "surface_render_method", "DITHERED")
            material.diffuse_color = (*colour(value)[:3], opacity)
        else:
            material.node_tree.links.new(shader.outputs[0], output.inputs[0])
        return material

    def screen(self, x, y, depth=4):
        return self.right * x + self.up * y + self.front * depth

    def project(self, position):
        return (position.dot(self.right), position.dot(self.up))

    def face_material(self, face, role="face"):
        return f"{role}{self.face_indices[face]}"

    def object(self, name, data, collection, identity=None, domain=None):
        prefix = self.fixture["id"] + (f"/{self.panel_id}" if self.panel_id else "")
        obj = mark(bpy.data.objects.new(f"{prefix}/{collection}/{name}", data))
        self.collections[collection].objects.link(obj)
        if identity is not None:
            obj["rm_element_id"] = identity
            obj["rm_domain"] = domain
        if self.panel_id:
            obj["rm_panel"] = self.panel_id
        return obj

    def mesh(self, name, vertices, faces, material, collection, identity=None, domain=None):
        mesh = mark(bpy.data.meshes.new(f"{self.fixture['id']}/{name}"))
        mesh.from_pydata(vertices, [], faces)
        mesh.materials.append(self.materials[material])
        return self.object(name, mesh, collection, identity, domain)

    def stroke(self, name, points, material, radius, collection, identity=None, domain=None):
        curve = mark(bpy.data.curves.new(f"{self.fixture['id']}/{name}", "CURVE"))
        enum_value(curve, "dimensions", "3D")
        curve.resolution_u = 1
        curve.bevel_depth = radius
        curve.bevel_resolution = 3
        curve.use_fill_caps = True
        spline = curve.splines.new("POLY")
        spline.points.add(len(points) - 1)
        for control_point, position in zip(spline.points, points):
            control_point.co = (*position, 1)
        curve.materials.append(self.materials[material])
        return self.object(name, curve, collection, identity, domain)

    def sphere(self, name, position, radius, material, collection, identity=None, domain=None):
        vertices = []
        for latitude in range(9):
            theta = math.pi * latitude / 8
            for longitude in range(16):
                phi = math.tau * longitude / 16
                vertices.append(position + Vector((math.sin(theta) * math.cos(phi),
                                                   math.sin(theta) * math.sin(phi), math.cos(theta))) * radius)
        faces = []
        for latitude in range(8):
            for longitude in range(16):
                current = latitude * 16 + longitude
                adjacent = latitude * 16 + (longitude + 1) % 16
                faces.append((current, current + 16, adjacent + 16, adjacent))
        return self.mesh(name, vertices, faces, material, collection, identity, domain)

    def arrow(self, name, points, material, radius, collection, identity=None, domain=None, head=0.13, head_side=None):
        points = [Vector(position) for position in points]
        direction = points[-1] - points[-2]
        if direction.length < 1e-8:
            raise ValueError(f"Zero-length arrow: {name}")
        direction.normalize()
        shaft = list(points)
        remaining = head * 0.75
        while len(shaft) > 1:
            segment = shaft[-1] - shaft[-2]
            if segment.length > remaining:
                shaft[-1] = shaft[-1] - segment.normalized() * remaining
                break
            remaining -= segment.length
            shaft.pop()
        if len(shaft) < 2:
            raise ValueError(f"Arrow path is shorter than its head: {name}")
        self.stroke(name + "/shaft", shaft, material, radius, collection, identity, domain)
        base = points[-1] - direction * head
        if head_side is None:
            rotation = direction.to_track_quat("Z", "Y")
            vertices = [base + rotation @ Vector((math.cos(angle) * head * 0.36,
                                                  math.sin(angle) * head * 0.36, 0))
                        for angle in [math.tau * index / 16 for index in range(16)]]
            vertices.append(points[-1])
            faces = [(index, (index + 1) % 16, 16) for index in range(16)]
            faces.append(tuple(reversed(range(16))))
        else:
            across = head_side.normalized() * (head * 0.36)
            normal_offset = direction.cross(across).normalized() * radius * 0.52
            triangle = (base + across, base - across, points[-1])
            vertices = [point + normal_offset * side for side in (-1, 1) for point in triangle]
            faces = [(2, 1, 0), (3, 4, 5), (0, 1, 4, 3), (1, 2, 5, 4), (2, 0, 3, 5)]
        obj = self.mesh(name + "/head", vertices, faces, material, collection, identity, domain)
        obj["rm_arrow_start"] = list(points[0])
        obj["rm_arrow_end"] = list(points[-1])
        return obj

    def circle(self, name, x, y, radius, material, width, collection, depth=3.7, identity=None, domain=None):
        points = [self.screen(x + math.cos(math.tau * index / 64) * radius,
                              y + math.sin(math.tau * index / 64) * radius, depth)
                  for index in range(65)]
        return self.stroke(name, points, material, width, collection, identity, domain)

    def dashed_stroke(self, name, first, last, material, radius, collection, identity=None, domain=None, pattern=(0.1, 0.065)):
        direction = last - first
        length = direction.length
        if length < 1e-6:
            return
        direction.normalize()
        dash, gap = pattern
        if dash <= 0 or gap < 0:
            raise ValueError("Dash length must be positive and gap nonnegative")
        for index in range(math.ceil(length / (dash + gap))):
            offset = index * (dash + gap)
            self.stroke(f"{name}/{index}", [first + direction * offset,
                                            first + direction * min(offset + dash, length)],
                        material, radius, collection, identity, domain)

    def chevron(self, name, base, tip, plane_normal, material, width, half_span, collection, identity=None, domain=None):
        across = plane_normal.cross(tip - base).normalized() * half_span
        return self.stroke(name, [base + across, tip, base - across], material, width, collection, identity, domain)

    def cycle_arrow(self, name, points, plane_normal, material, identity=None, domain=None, collection="Cycle"):
        length = sum((last - first).length for first, last in zip(points, points[1:]))
        if length < 1e-8:
            raise ValueError(f"Zero-length cycle link: {name}")
        path = self.stroke(f"{name}/arc", points, material, 0.010, collection, identity, domain)
        size = min(1, length / 0.33)
        head_steps = max(1, round(0.14 * size * (len(points) - 1) / length))
        head = self.chevron(name, points[-1 - head_steps], points[-1], plane_normal,
                            material, 0.013 * size, 0.066 * size, collection)
        return path, head

    def winding_arrow(self, name, start, tip, face_normal, ink, collection, member=None, *, step=None):
        direction = tip - start
        head_length = min(self.settings.get("winding_head_length", 0.35), direction.length * 0.36)
        if self.settings.get("screen_facing_heads"):
            face_normal = self.front
        identity, domain = (step[0], "coordinate") if step else (member, "spatial_loop")
        arrow = self.arrow(f"{name}/direction", [start, tip], ink, 0.022,
                           collection, identity, f"{domain}_direction", head=head_length,
                           head_side=face_normal.cross(direction))
        corner = self.sphere(f"{name}/start corner", start, 0.054, ink, collection, identity, f"{domain}_corner")
        if step:
            arrow["rm_from"], arrow["rm_to"] = step
        elif member is not None:
            loop = self.topology.loops[member]
            arrow["rm_loop_face"] = loop.face
            arrow["rm_loop_edge"] = loop.edge
            arrow["rm_start_vertex"] = loop.vertex
            corner["rm_start_vertex"] = loop.vertex
            corner["rm_anchor_position"] = list(start)

    def face_perimeter(self, face, highlighted, draw_outline=True):
        boundary = self.topology.faces[face]
        points = [self.positions[self.topology.loops[member].vertex] for member in boundary]
        records = self.settings.get("outline_faces", {}).get(face)
        if records:
            # A crossed boundary has no single inward normal. Project its corners onto one annotation plane.
            face_normal = self.front
            depth = max(position.dot(self.front) for position in self.positions.values()) + 0.25
            perimeter = []
            for member, point in zip(boundary, points):
                x, y = self.project(point)
                dx, dy = records[member]["offset"]
                perimeter.append(self.screen(x + dx, y + dy, depth))
        else:
            face_normal = normal(points)
            if face_normal.length < 1e-8:
                raise ValueError(f"Cannot draw zero-area face: {face}")
            default_inset = self.settings.get("spatial_perimeter_inset", 0.22)
            inset = self.settings.get("spatial_face_insets", {}).get(face, default_inset) * self.settings.get("model_scale", 1)
            perimeter = inset_perimeter(points, face_normal, inset, face)
        faint = self.settings.get("face_perimeter_material", self.face_material(face, "face_outline"))
        closed = perimeter + perimeter[:1]
        sides = dict(zip(boundary, zip(closed, closed[1:])))
        if not draw_outline:
            return sides, face_normal
        outline = self.stroke(f"{face}/perimeter", closed, faint, 0.009, "Loops", face, "spatial_face_perimeter")
        outline["rm_boundary_loops"] = json.dumps(boundary)
        if not records:
            outline["rm_perimeter_inset"] = inset
        for member, (start, end) in sides.items():
            if member in highlighted:
                continue
            direction = (end - start).normalized()
            tip = start.lerp(end, 0.57)
            head_length = min(0.14, (end - start).length * 0.23)
            self.chevron(f"{face}/winding/{member}", tip - direction * head_length, tip, face_normal,
                         faint, 0.009, head_length * 0.44, "Loops", member, "spatial_perimeter_winding")
        return sides, face_normal

    def draw_face_cycle(self, face, loop_tags=None):
        members = self.topology.cycle("loop", face)
        show_links = self.settings.get("show_cycle_links", False)
        sides, face_normal = self.face_perimeter(face, set(members), draw_outline=not show_links)
        ink = self.face_material(face, "face_ink")
        labels = set(self.settings.get("loop_labels", members))
        loop_tags = loop_tags or {}
        arrow_fraction = self.settings.get("face_loop_arrow_fraction", 0.765)
        label_fraction = self.settings.get("face_loop_label_fraction", 0.54)
        for member in members:
            start, end = sides[member]
            tip = start.lerp(end, arrow_fraction)
            self.winding_arrow(member, start, tip, face_normal, ink, "Loops", member)
            if show_links:
                self.face_next_link(face, member, tip, end, face_normal)
            if member in labels:
                self.label(member, start.lerp(end, label_fraction), ink, loop_tags.get(member), domain="loop_label")
        return members

    def face_next_link(self, face, member, start, corner, face_normal):
        direction = (corner - start).normalized()
        projected = Vector(self.project(direction)).length
        if projected < 1e-6:
            raise ValueError(f"Face next link projects to a point: {member}")
        length = (corner - start).length
        first = start + direction * min(0.055 / projected, length * 0.20)
        last = corner - direction * min(0.125 / projected, length * 0.42)
        points = [first.lerp(last, index / 8) for index in range(9)]
        path, head = self.cycle_arrow(f"loop/{member}/next", points, face_normal, "radial_next",
                                      member, "face_link_arc")
        head["rm_face_arc"] = path.name
        head["rm_cycle_domain"] = "loop"
        head["rm_cycle_base"] = face
        head["rm_from"] = member
        head["rm_to"] = self.topology.loops[member].next

    def text(self, name, content, x, y, size=0.21, material="ink", align="LEFT", collection="Layout"):
        data = mark(bpy.data.curves.new(f"{self.fixture['id']}/text/{name}", "FONT"))
        data.body = content
        data.size = size
        enum_value(data, "align_x", align)
        enum_value(data, "align_y", "CENTER")
        data.materials.append(self.materials[material])
        obj = self.object(name, data, collection)
        obj.location = self.screen(x, y, 4.15)
        obj.rotation_mode = "QUATERNION"
        obj.rotation_quaternion = self.camera.rotation_quaternion
        return obj

    def label(self, identity, position, material="ink", content=None, domain=None):
        x, y = self.project(position)
        offset = self.settings.get("label_offsets", {}).get(identity, [0, 0.2])
        obj = self.text("label/" + identity, content or identity, x + offset[0], y + offset[1],
                        self.settings.get("label_size", self.style["label_size"]), material, "CENTER", "Labels")
        obj["rm_element_id"] = identity
        obj["rm_anchor_position"] = list(position)
        if domain is not None:
            obj["rm_domain"] = domain
        if identity in self.settings.get("leader_labels", []):
            start = self.screen(x, y, 3.95)
            finish = self.screen(x + offset[0], y + offset[1], 3.95)
            delta = finish - start
            if delta.length > 0.2:
                self.scene.view_layers[0].update()
                direction = delta.normalized()
                along = self.project(direction)
                distances = [(max(abs(corner[axis]) for corner in obj.bound_box) + 0.045) / abs(component)
                             for axis, component in enumerate(along) if abs(component) > 1e-6]
                clearance = min(distances)
                if clearance < delta.length:
                    self.stroke("leader/" + identity, [start, finish - direction * clearance],
                                self.settings.get("leader_material", "muted"), 0.008, "Labels", identity, "label_leader")
        return obj

    def vertex_radius(self, vertex):
        selected = vertex in self.settings.get("highlight_vertices", [])
        return self.style["vertex_radius"] * (1.15 if selected else .60 if self.settings.get("muted_context") else 1)

    def surface(self, face_tags=None):
        muted = self.settings.get("muted_context", False)
        highlighted_faces = set(self.settings.get("highlight_faces", []))
        highlighted_edges = set(self.settings.get("highlight_edges", [])) | {self.settings.get("highlight_edge")}
        highlighted_vertices = set(self.settings.get("highlight_vertices", []))
        face_tags = face_tags or {}
        for face_id, face_loops in self.topology.faces.items():
            points = [self.positions[self.topology.loops[loop].vertex] for loop in face_loops]
            centre = sum(points, Vector()) / len(points)
            highlight = face_id in highlighted_faces
            tint = highlight or not muted or self.settings.get("tint_context_faces", False)
            fill = self.face_material(face_id) if tint else "context_face"
            if face_id not in self.settings.get("outline_faces", {}):
                if normal(points).length < 1e-8:
                    raise ValueError(f"Cannot draw zero-area face: {face_id}")
                face = self.mesh(face_id, points, [tuple(range(len(points)))], fill, "Surface", face_id, "face")
                face["rm_highlight"] = highlight
            if face_id in self.settings["face_labels"]:
                weights = self.settings.get("face_label_weights", {}).get(face_id)
                label_position = centre
                if weights is not None:
                    if len(weights) != len(points) or any(weight < 0 for weight in weights) or sum(weights) <= 0:
                        raise ValueError(f"Invalid face label weights: {face_id}")
                    label_position = sum((position * weight for position, weight in zip(points, weights)), Vector()) / sum(weights)
                ink = self.face_material(face_id, "face_ink") if highlight or not muted else "muted"
                self.label(face_id, label_position, ink, face_tags.get(face_id), domain="face_label")
        for edge_id, endpoints in self.topology.edges.items():
            points = [self.positions[vertex] for vertex in endpoints]
            highlight = edge_id in highlighted_edges
            if highlight and self.settings.get("highlight_overlay"):
                first, last = [Vector(self.project(position)) for position in points]
                direction = (last - first).normalized()
                points = [self.screen(*(first + direction * 0.1), depth=3.6),
                          self.screen(*(last - direction * 0.1), depth=3.6)]
            material = self.settings.get("highlight_material", "ink") if highlight else "context_edge" if muted else "edge"
            edge = self.stroke(edge_id, points, material,
                               self.style["edge_radius"] * (1.65 if highlight else 0.65 if muted else 1),
                               "Edges", edge_id, "edge")
            edge["rm_highlight"] = highlight
            if edge_id in self.settings["edge_labels"]:
                fraction = self.settings.get("edge_label_fractions", {}).get(edge_id, 0.5)
                self.label(edge_id, points[0].lerp(points[1], fraction),
                           self.settings.get("highlight_material", "ink") if highlight else "ink", domain="edge_label")
        for vertex_id, position in self.positions.items():
            highlight = vertex_id in highlighted_vertices
            material = self.settings.get("vertex_highlight_material", "ink") if highlight else "context_vertex" if muted else "vertex"
            radius = self.vertex_radius(vertex_id)
            vertex = self.sphere(vertex_id, position, radius, material, "Vertices", vertex_id, "vertex")
            vertex["rm_highlight"] = highlight
            if vertex_id in self.settings["vertex_labels"]:
                name = topology_module.vertex_name(self.settings, vertex_id)
                self.label(vertex_id, position, content=name, domain="vertex_label")

    def diagram(self):
        settings = self.settings["cycle"]
        members = self.topology.cycle(settings["domain"], settings["base"])
        centre = Vector((3.1, 0.15))
        positions = [centre + Vector((math.sin(math.tau * index / len(members)),
                                     math.cos(math.tau * index / len(members)))) * 1.13
                     for index in range(len(members))]
        self.text("cycle/title", settings["title"], 1.05, 2.05, 0.18, "cycle")
        entry_fields = {"disk": "disk_start", "radial": "radial_start", "loop": "loop_start"}
        entry = members[0] if members else "None"
        self.text("cycle/entry", f"{settings['base']}.{entry_fields[settings['domain']]} = {entry}", 1.05, 1.7, 0.24)
        if len(members) == 1:
            positions = [Vector((3.1, 0.5))]
        if not members:
            self.text("cycle/empty", "Empty cycle", 3.1, 0.4, 0.3, "muted", "CENTER", "Cycle")
        for index, member in enumerate(members):
            start, finish = positions[index], positions[(index + 1) % len(members)]
            direction = (finish - start).normalized() if len(members) > 1 else Vector((1, 0))
            perpendicular = Vector((-direction.y, direction.x))
            for suffix, colour_name, reverse, offset, radius in (
                ("next", "cycle", False, -0.065, 0.014),
                ("prev", "prev", True, 0.065, 0.009),
            ):
                if len(members) == 2 and reverse:
                    continue
                first = start + direction * 0.29 + perpendicular * offset
                last = finish - direction * 0.29 + perpendicular * offset
                points = [self.screen(*first), self.screen(*last)]
                if len(members) == 1:
                    circle_centre = start + Vector((0.55, 0))
                    points = [self.screen(*(circle_centre + Vector((math.cos(angle), math.sin(angle))) * (0.47 if not reverse else 0.36)))
                              for angle in [math.pi + 0.3 + (math.tau - 0.6) * step / 32 for step in range(33)]]
                if reverse:
                    points.reverse()
                self.arrow(f"{member}/{suffix}", points, colour_name, radius, "Cycle", member,
                           settings["domain"], head=0.13 if not reverse else 0.1)
            x, y = positions[index]
            node_ink = self.face_material(self.topology.loops[member].face, "face_ink") if settings["domain"] != "disk" else "edge"
            self.sphere("cycle/" + member, self.screen(x, y), 0.073, node_ink, "Cycle", member, settings["domain"])
            label_side = -1 if x < centre.x - 0.1 else 1
            self.text("cycle/id/" + member, member, x + label_side * 0.14, y + 0.02, 0.24,
                      align="RIGHT" if label_side < 0 else "LEFT", collection="Cycle")
            if member in self.topology.loops:
                loop = self.topology.loops[member]
                reference = f"{loop.face} / {loop.vertex} / {loop.edge}"
            else:
                reference = " — ".join(self.topology.edges[member])
            reference_x, reference_y = x, y - 0.22
            if len(members) == 1:
                reference_x -= 0.65
                reference_y -= 0.12
            elif index == 0:
                reference_x += 0.65
                reference_y = y + 0.28
            elif abs(y - centre.y) < 0.1:
                reference_x += 0.4 if x > centre.x else -0.4
            self.text("cycle/ref/" + member, reference, reference_x, reference_y,
                      0.14, "muted", "CENTER", "Cycle")
        if members:
            entry_x, entry_y = positions[0]
            self.arrow("entry pointer", [self.screen(entry_x, 1.59), self.screen(entry_x, entry_y + 0.12)],
                       "ink", 0.012, "Cycle", head=0.11)
        self.text("cycle/next-key", "next", 1.25, -1.4, 0.17, "cycle")
        self.text("cycle/prev-key", "prev", 2.4, -1.4, 0.17, "muted")
        self.arrow("next key", [self.screen(1.8, -1.4), self.screen(2.12, -1.4)], "cycle", 0.014, "Cycle", head=0.1)
        self.arrow("prev key", [self.screen(3.26, -1.4), self.screen(2.94, -1.4)], "prev", 0.009, "Cycle", head=0.1)
        order = " → ".join(members + members[:1]) if members else "No members; no entry."
        self.text("cycle/order", order, 1.05, -1.88, 0.23)
        if len(members) == 2:
            self.text("cycle/two", "next and prev name the same neighbour", 1.05, -1.62, 0.14, "muted")
        self.text("cycle/note", settings["note"], 1.05, -2.24, 0.155, "muted")
        self.text("cycle/detail", settings["detail"], 1.05, -2.51, 0.155, "muted")

    def layout(self):
        self.text("kicker", "RADIAL MESH  /  STRUCTURE STUDIES", -5.85, 3.52, 0.14, "muted")
        self.text("title", self.fixture["title"], -5.85, 3.12, 0.43)
        self.text("subtitle", self.fixture["subtitle"], -5.85, 2.66, 0.19, "muted")
        self.stroke("divider", [self.screen(0.48, 2.12, 3.5), self.screen(0.48, -2.62, 3.5)],
                    "rule", 0.008, "Layout")
        self.stroke("footer rule", [self.screen(-5.85, -2.95), self.screen(5.85, -2.95)], "rule", 0.006, "Layout")
        self.text("footer", self.settings["footer"], -5.85, -3.18, 0.155, "muted")
        self.legend(-5.75, -3.52)
        self.text("source", self.fixture["source"], 5.85, -3.52, 0.115, "muted", "RIGHT")

    def legend(self, x, y, gap=1.8):
        self.sphere("legend/vertex", self.screen(x + 0.17, y), 0.055, "vertex", "Layout")
        self.stroke("legend/edge", [self.screen(x + gap, y), self.screen(x + gap + 0.38, y)],
                    "edge", self.style["edge_radius"], "Layout")
        corners = [self.screen(x + gap * 2 + u, y + v)
                   for u, v in ((0, -0.085), (0.38, -0.085), (0.38, 0.085), (0, 0.085))]
        self.materials["face_key"] = self.material("face_key", self.style["faces"][0])
        self.mesh("legend/face", corners, [(0, 1, 2, 3)], "face_key", "Layout")
        self.stroke("legend/face border", corners + corners[:1], "face_outline0", 0.008, "Layout")
        loop_x = x + gap * 3
        self.winding_arrow("legend/loop", self.screen(loop_x, y), self.screen(loop_x + 0.48, y),
                           self.front, "face_ink0", "Layout")
        for index, word in enumerate(("vertex", "edge", "face", "per-face Loop")):
            self.text("legend/name/" + word, word, x + gap * index + 0.64, y, 0.135, "muted")

    def draw_polygon_walk(self):
        face, = self.topology.faces
        sides, face_normal = self.face_perimeter(face, set(), draw_outline=False)
        corners = {self.topology.loops[member].vertex: start for member, (start, _) in sides.items()}
        ink = self.face_material(face, "face_ink")
        positions = self.positions
        height = self.camera.data.ortho_scale / 2
        self.stroke("divider", [self.screen(-2.5, 0), self.screen(2.5, 0)], "rule", 0.012, "Layout")
        for panel, title, order, shift in (
            ("input", "Input order", list(corners), 0),
            ("walk", "Walk for hint −1", list(reversed(corners)), -height),
        ):
            self.panel_id = panel
            offset = self.up * shift
            self.positions = {vertex: point + offset for vertex, point in positions.items()}
            self.surface()
            self.text("order", title, 0, height + shift - 0.36, 0.46, ink, "CENTER")
            for source, target in zip(order, order[1:] + order[:1]):
                start, end = corners[source] + offset, corners[target] + offset
                tip = end - (end - start).normalized() * 0.18
                self.winding_arrow(source, start, tip, face_normal, ink, "Cycle", step=(source, target))
            notes = {"start": order[0]}
            if panel == "walk":
                notes["reflex"] = self.settings["reflex_vertex"]
            for word, vertex in notes.items():
                anchor = Vector(self.project(self.positions[vertex])) + Vector(self.settings["label_offsets"][vertex])
                note = self.text(word, word, anchor.x + 0.24, anchor.y, 0.37, "radial_next", collection="Labels")
                note["rm_element_id"] = vertex
                note["rm_domain"] = "coordinate_note"
        self.panel_id = None
        self.positions = positions

    def draw_linked_detail(self):
        def identify(obj, role, part=0):
            obj["rm_domain"] = "measurement"
            obj["rm_element_id"] = name
            obj["rm_role"] = role
            obj["rm_part"] = part
            obj["rm_sources"] = json.dumps(mark.ids)
            obj["rm_origin_id"] = view["anchor"]
            obj["rm_detail_scale"] = float(view["scale"])
            obj["rm_xy"] = [float(value) for point in mark.source for value in point]
            if mark.degrees is not None:
                obj["rm_degrees"] = mark.degrees

        views = topology_module.linked_views(self.fixture)
        for view in self.settings["detail"]["views"]:
            self.panel_id = view["id"]
            for name, mark in views[self.panel_id].items():
                for stroke in topology_module.detail_strokes(mark):
                    points = [self.screen(*p, depth=stroke.depth) for p in stroke.coordinates]
                    obj = self.stroke(f"{name}/{stroke.role}/{stroke.part}", points,
                                      stroke.material, stroke.width, "Layout")
                    identify(obj, stroke.role, stroke.part)
                if mark.label:
                    xy = topology_module.along(mark.anchor, mark.offset, 1)
                    obj = self.text(name, mark.label, *xy, self.settings["label_size"],
                                    align="CENTER", collection="Labels")
                    obj["rm_anchor_position"] = [*mark.anchor, 0]
                    identify(obj, "label")

    def draw_spatial(self):
        def identify(obj, role, part=0):
            obj["rm_domain"] = "measurement"
            obj["rm_element_id"] = name
            obj["rm_role"] = role
            obj["rm_part"] = part
            obj["rm_xyz"] = [value for point in mark.points for value in point]
            if mark.normal:
                obj["rm_normal"] = list(mark.normal)
            if mark.degrees is not None:
                obj["rm_degrees"] = mark.degrees
            elif len(mark.points) == 1:
                obj["rm_z"] = mark.points[0][2]

        for name, mark, anchor, strokes in topology_module.spatial_drawing(self.settings, self.topology.vertices):
            for stroke in strokes:
                coords = [self.screen(*xy, depth=stroke.depth) for xy in stroke.coordinates]
                obj = self.stroke(f"{name}/{stroke.role}/{stroke.part}", coords, stroke.material, stroke.width, "Layout")
                identify(obj, stroke.role, stroke.part)
            if mark.label:
                xy = Vector(anchor) + Vector(mark.offset)
                obj = self.text(name, mark.label, *xy, self.settings["label_size"], align="CENTER", collection="Labels")
                obj["rm_anchor_position"] = [*anchor, 0]
                identify(obj, "label")

    def draw_section(self):
        section = self.settings["section"]
        scale = self.settings["model_scale"]
        offset = Vector(self.settings["model_offset"])
        points = {name: Vector(xy) * scale + offset for name, xy in
                  topology_module.section_points(section, self.topology.vertices, self.topology.edges).items()}

        def identify(obj, identity, role, part=0):
            obj["rm_domain"] = "measurement"
            obj["rm_element_id"] = identity
            obj["rm_role"] = role
            obj["rm_part"] = part

        for path in section.get("paths", []):
            identity, role = path["id"], path["role"]
            ends = [self.screen(*points[name], depth=0.005) for name in path["points"]]
            if role == "extension":
                part = 0
                for start, end in zip(ends, ends[1:]):
                    for low, high in topology_module.extension_dashes((end - start).length):
                        dash = self.stroke(f"{identity}/{part}", [start.lerp(end, low), start.lerp(end, high)],
                                           "muted", 0.015, "Layout")
                        identify(dash, identity, role, part)
                        part += 1
            else:
                material, radius = ("cycle", 0.025) if role == "span" else ("muted", 0.009)
                identify(self.stroke(identity, ends, material, radius, "Layout"), identity, role)
        for circle in section.get("circles", []):
            obj = self.circle(circle["id"], *points[circle["centre"]], scale * circle["radius"],
                              "muted", 0.011, "Layout", depth=0.005)
            identify(obj, circle["id"], "circle")
        for point in section["points"]:
            identity = point["id"]
            centre = points[identity]
            if point.get("mark") == "ring":
                identify(self.circle(identity, *centre, 0.15, "ink", 0.019, "Layout"), identity, "ring")
            if point.get("mark") == "cross":
                for part, dy in enumerate((0.1, -0.1)):
                    delta = Vector((0.1, dy))
                    ends = [self.screen(*(centre + shift)) for shift in (-delta, delta)]
                    identify(self.stroke(f"{identity}/{part}", ends, "ink", 0.021, "Layout"), identity, "cross", part)
            if "label" in point:
                position = centre + Vector(point["offset"])
                obj = self.text(identity, point["label"], *position, self.settings["label_size"],
                                align="CENTER", collection="Labels")
                obj["rm_anchor_position"] = [*centre, 0]
                identify(obj, identity, "label")

    def separate_vertices(self):
        def mark_link(obj, role, vertex=None, part=0):
            obj["rm_domain"] = "correspondence"
            obj["rm_element_id"] = identity
            obj["rm_role"] = role
            obj["rm_part"] = part
            if vertex is not None:
                obj["rm_member"] = vertex

        for group in self.settings["display_groups"]:
            identity = group["id"]
            source = self.positions[group["members"][0]["vertex"]]
            centre = Vector(self.project(source))
            mark_link(self.circle(identity, *centre, .14, "ink", .016, "Layout"), "source")
            if "label" in group:
                location = centre + Vector(group["label_offset"])
                label = self.text(identity, group["label"], *location, self.settings["label_size"],
                                  align="CENTER", collection="Labels")
                label["rm_anchor_position"] = list(self.screen(*centre, depth=0))
                mark_link(label, "label")
            for member in group["members"]:
                vertex = member["vertex"]
                delta = Vector(member["offset"])
                if not delta.length:
                    continue
                self.positions[vertex] += self.screen(*delta, depth=0)
                path = [centre.copy()]
                if "bend" in member:
                    path.append(centre + Vector(member["bend"]))
                path.append(centre + delta)
                path[0] += (path[1] - path[0]).normalized() * .14
                path[-1] -= (path[-1] - path[-2]).normalized() * self.vertex_radius(vertex)
                part = 0
                for start, end in zip(path, path[1:]):
                    for low, high in topology_module.extension_dashes((end - start).length):
                        points = [self.screen(*start.lerp(end, t), depth=3.7) for t in (low, high)]
                        dash = self.stroke(f"{identity}/{vertex}/{part}", points, "muted", .012, "Layout")
                        mark_link(dash, "link", vertex, part)
                        part += 1

    def draw_before_after(self):
        settings = self.settings
        height = self.camera.data.ortho_scale / 2
        width = height * self.scene.render.resolution_x / self.scene.render.resolution_y
        self.stroke("divider", [self.screen(-width * 0.9, 0), self.screen(width * 0.9, 0)],
                    "rule", 0.012, "Layout")
        for panel, shift in (("before", height / 2), ("after", -height / 2)):
            self.panel_id = panel
            self.topology = self.states[panel]
            x, y = settings["model_offset"]
            self.settings = {**settings, **settings[panel], "model_offset": [x, y + shift]}
            self.set_positions()
            if "display_groups" in self.settings:
                self.separate_vertices()
            heading = topology_module.panel_heading(settings[panel], panel)
            self.text("state", heading, 0, shift + height / 2 - 0.34, 0.45, "ink", "CENTER")
            self.draw_mesh_panel()

    def draw_mesh_panel(self):
        self.surface(self.settings.get("face_names"))
        if "spatial" in self.settings:
            self.draw_spatial()
        if "section" in self.settings:
            self.draw_section()
        selected = set(self.settings["highlight_loops"])
        entry = self.topology.radial_entries.get(self.settings.get("entry_edge"))
        for face, boundary in self.topology.faces.items():
            if selected.isdisjoint(boundary):
                continue
            sides, face_normal = self.face_perimeter(face, selected)
            ink = self.face_material(face, "face_ink")
            for member, (start, end) in sides.items():
                if member not in selected:
                    continue
                record = self.settings.get("outline_faces", {}).get(face, {}).get(member, {})
                self.winding_arrow(member, start, start.lerp(end, record.get("tip", 0.85)), face_normal, ink, "Loops", member)
                if member in self.settings["loop_labels"]:
                    self.label(member, start.lerp(end, 0.5), ink, domain="loop_label")
                if member in self.settings.get("corner_values", {}):
                    self.draw_corner_value(self.topology.loops[member], start)
                if member == entry:
                    self.draw_entry(member, start)

    def draw_corner_value(self, loop, start):
        record = self.settings["corner_values"][loop.id]
        x, y = self.project(start)
        dx, dy = record["offset"]
        label = self.text("value/" + loop.id, record["text"], x + dx, y + dy,
                          self.settings.get("label_size", self.style["label_size"]), "ink", "CENTER", "Labels")
        label["rm_domain"] = "corner_value"
        label["rm_element_id"] = loop.id
        label["rm_loop_face"] = loop.face
        label["rm_start_vertex"] = loop.vertex
        label["rm_anchor_position"] = list(start)

    def draw_entry(self, member, corner):
        offset = self.settings["entry_offset"]
        target = self.screen(*self.project(corner))
        delta = self.screen(*offset, depth=0)
        outward = delta.normalized()
        tip = target + outward * 0.12
        tail = target + delta * 0.6
        self.stroke("entry", [tail, tip], "radial_entry", 0.014, "Cycle", member, "entry_pointer")
        self.chevron("entry head", tip + outward * 0.15, tip, self.front, "radial_entry",
                     0.016, 0.067, "Cycle", member, "entry_head")
        label = self.text("entry", "entry", *self.project(target + delta), self.settings["label_size"],
                          "radial_entry", "CENTER")
        label["rm_element_id"] = member
        label["rm_domain"] = "entry_label"
        label["rm_anchor_position"] = list(corner)

    def build(self):
        layout = self.settings.get("layout")
        if layout == "linked_detail":
            self.draw_linked_detail()
            return self.scene
        if layout == "before_after":
            self.draw_before_after()
            return self.scene
        if layout in ("measured_section", "mesh_outline"):
            self.draw_mesh_panel()
            return self.scene
        if layout == "polygon_walk":
            self.draw_polygon_walk()
            return self.scene
        if layout in ("radial_book", "context"):
            radial = runpy.run_path(str(ROOT / "radial_view.py"), run_name="radial_view")
            context = runpy.run_path(str(ROOT / "context_view.py"), run_name="radial_context_view")
            if layout == "context":
                context["build_context"](self, radial)
            else:
                radial["build_book"](self, context)
            return self.scene
        self.surface()
        cycle = self.settings["cycle"]
        if cycle["domain"] == "loop":
            self.draw_face_cycle(cycle["base"])
        if layout == "stacked":
            context = runpy.run_path(str(ROOT / "context_view.py"), run_name="radial_context_view")
            domain, base = cycle["domain"], cycle["base"]
            context["draw_link_chart"](self, domain, base, self.topology.cycle(domain, base), {}, {})
            context["draw_key"](self, domain)
        else:
            self.diagram()
            self.layout()
        return self.scene


def embed_sources():
    texts = []
    for filename in SOURCE_FILES:
        text = mark(bpy.data.texts.new("RM/" + filename))
        text.write((ROOT / filename).read_text())
        texts.append(text)
    text = mark(bpy.data.texts.new("RM/START_HERE.py"))
    text.write('"""Disk sources are authoritative. Run intentionally; no automatic execution."""\n'
               'from pathlib import Path\nimport bpy, runpy\n'
               'root = Path(bpy.path.abspath("//"))\n'
               'builder = runpy.run_path(str(root / "build.py"), run_name="radial_illustrations")\n'
               'scenes = builder["build_all"](style_name="light")\n'
               'builder["save_asset"]()\n')
    texts.append(text)
    return texts


def build_all(style_name="light", view_overrides=None):
    fixtures = json.loads((ROOT / "fixtures.json").read_text())
    styles = json.loads((ROOT / "styles.json").read_text())
    if fixtures["schema_version"] != 1:
        raise ValueError("Unsupported fixture schema")
    style = styles[style_name]
    pairs = {}
    for fixture in fixtures["figures"]:
        settings = fixture["presentation"]
        if settings.get("layout") == "linked_detail":
            topology_module.linked_views(fixture)
            if fixture["id"] in (view_overrides or {}):
                raise ValueError("Linked details have a fixed view")
            continue
        topology_module.validate_detail_placement(fixture)
        paired = settings.get("layout") == "before_after"
        measured = settings.get("layout") == "measured_section"
        single_outline = settings.get("layout") == "mesh_outline"
        if not paired and any("spatial" in owner for owner in (
                fixture, settings, settings.get("before", {}), settings.get("after", {}), *settings.get("panels", []))):
            raise ValueError("Spatial measurements require a before_after panel")
        if "outline_faces" in fixture or ("outline_faces" in settings and not single_outline) or any(
                "outline_faces" in panel for panel in settings.get("panels", [])):
            raise ValueError("Declare outlines on mesh_outline views or before_after panels")
        if (single_outline or paired and any("outline_faces" in settings[key] for key in ("before", "after"))) and (
                fixture["id"] in (view_overrides or {})):
            raise ValueError("Outline views are fixed")
        if "moved_vertices" in fixture or (not paired and any(
                "moved_vertices" in panel for panel in (settings, *settings.get("panels", [])))):
            raise ValueError("moved_vertices requires a shared before_after presentation")
        if paired:
            pairs[fixture["id"]] = topology_module.pair_states(fixture)
            if fixture["id"] in (view_overrides or {}) and settings.get("moved_vertices"):
                raise ValueError("Moving vertices have a fixed view")
            if fixture["id"] in (view_overrides or {}) and any(
                    "display_groups" in settings[key] for key in ("before", "after")):
                raise ValueError("Display groups have a fixed view")
            measured = any({"section", "spatial"} & settings[key].keys() for key in ("before", "after"))
        else:
            topology_module.validate_corner_placement(fixture)
            if any("vertex_names" in owner for owner in (fixture, settings, *settings.get("panels", []))):
                raise ValueError("Vertex names require a before_after panel")
            topology = Topology(fixture)
            if "display_groups" in settings:
                raise ValueError("Display groups require a before_after panel")
            if single_outline:
                topology_module.validate_panel(settings, topology, "single")
            elif measured:
                topology_module.validate_section(settings, topology.vertices, topology.edges)
                topology_module.validate_panel(settings, topology, "section")
            elif "heading" in settings:
                raise ValueError("Headings require a before_after panel")
            elif "section" in settings:
                raise ValueError("Measurements require a measured_section or before_after layout")
        if measured and fixture["id"] in (view_overrides or {}):
            raise ValueError("Measured sections have a fixed view")
    engine = bpy.context.scene.render.engine
    staging_scene = clear_generated()
    scenes = [Illustration(fixture, style, style_name, engine,
                           (view_overrides or {}).get(fixture["id"]), panel, pairs.get(fixture["id"])).build()
              for fixture in fixtures["figures"]
              for panel in fixture["presentation"].get("panels", [None])]
    embed_sources()
    if bpy.context.window:
        bpy.context.window.scene = scenes[0]
        for screen in bpy.data.screens:
            for area in screen.areas:
                if area.type == "VIEW_3D":
                    area.spaces.active.region_3d.view_perspective = "CAMERA"
                    area.spaces.active.overlay.show_overlays = False
                    area.spaces.active.shading.type = "MATERIAL"
                    area.spaces.active.shading.use_scene_world = True
    if staging_scene is not None:
        bpy.data.scenes.remove(staging_scene)
    print(json.dumps({"built": [scene.name for scene in scenes], "style": style_name,
                      "objects": sum(len(scene.objects) for scene in scenes)}))
    return scenes


def save_asset(filepath=None):
    target = Path(filepath or ROOT / "radial-mesh.blend").resolve()
    scenes = [scene for scene in bpy.data.scenes if scene.get("rm_owner") == OWNER]
    if not scenes:
        raise ValueError("Build illustrations before exporting")
    datablocks = set(scenes) | {text for text in bpy.data.texts if text.get("rm_owner") == OWNER}
    target.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".rm-export-", dir=target.parent) as temporary:
        library_path = Path(temporary) / "scenes.blend"
        packed_path = Path(temporary) / "packed.blend"
        bpy.data.libraries.write(str(library_path), datablocks, path_remap="RELATIVE", fake_user=True, compress=True)
        result = subprocess.run([bpy.app.binary_path, "--background", "--factory-startup", str(library_path),
                                 "--python-exit-code", "1", "--python", str(ROOT / "pack_asset.py"),
                                 "--", str(packed_path)], capture_output=True, text=True, timeout=60)
        if result.returncode or not packed_path.is_file():
            raise RuntimeError(f"Could not pack standalone blend: {result.stdout}\n{result.stderr}")
        os.replace(packed_path, target)
    print(f"Exported {len(scenes)} illustration scenes to {target}")
    return str(target)


def render_all(directory=None, percentage=100):
    if not 1 <= percentage <= 100:
        raise ValueError("Render percentage must be between 1 and 100")
    target = Path(directory or ROOT / "renders").resolve()
    target.mkdir(parents=True, exist_ok=True)
    results = []
    for scene in bpy.data.scenes:
        if scene.get("rm_owner") != OWNER:
            continue
        filename = scene.get("rm_render_filename", f"{scene['rm_fixture']}-{scene['rm_style']}.png")
        filepath = target / filename
        previous_percentage = scene.render.resolution_percentage
        previous_filepath = scene.render.filepath
        try:
            scene.render.resolution_percentage = percentage
            scene.render.filepath = str(filepath)
            bpy.ops.render.render(write_still=True, scene=scene.name)
            results.append(str(filepath))
        finally:
            scene.render.resolution_percentage = previous_percentage
            scene.render.filepath = previous_filepath
    print(json.dumps({"rendered": results}))
    return results


def export_figures(renders, directory=ILLUSTRATIONS):
    target = Path(directory).resolve()
    target.mkdir(parents=True, exist_ok=True)
    for render in map(Path, renders):
        asset = target / render.with_suffix(".webp").name
        phone = render.with_name(f"{render.stem}-phone.png")
        subprocess.run(["magick", render, "-define", "webp:lossless=true", "-write", asset,
                        "-resize", "780x", phone], check=True)
        print(json.dumps({"webp": str(asset), "phone": str(phone)}))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--style", default="light")
    parser.add_argument("--render", action="store_true")
    parser.add_argument("--render-dir", type=Path, help="PNG directory (default: blender/renders)")
    parser.add_argument("--export-webp", nargs="?", type=Path, const=ILLUSTRATIONS, metavar="DIR",
                        help="Render, export lossless WebPs (default: assets/illustrations) "
                             "and write 780 px phone previews beside the PNGs")
    parser.add_argument("--percentage", type=int, default=100)
    parser.add_argument("--output", type=Path)
    options = parser.parse_args(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else [])
    if options.export_webp is not None:
        if options.export_webp.resolve() == ILLUSTRATIONS and options.percentage != 100:
            parser.error("Supply a scratch directory to --export-webp for reduced-size renders")
        if not shutil.which("magick"):
            parser.error("--export-webp requires ImageMagick 7 with WebP support")
    build_all(options.style)
    save_asset(options.output)
    if options.render or options.export_webp is not None:
        renders = render_all(directory=options.render_dir, percentage=options.percentage)
        if options.export_webp is not None:
            export_figures(renders, options.export_webp)
