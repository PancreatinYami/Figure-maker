"""Make SVG objects independent and recover named styles from edited artwork."""

import re
import xml.etree.ElementTree as ET
from collections import Counter, defaultdict
from copy import deepcopy
from decimal import Decimal, InvalidOperation

from matplotlib.colors import to_hex


SVG = "http://www.w3.org/2000/svg"
XLINK = "http://www.w3.org/1999/xlink"
ET.register_namespace("", SVG)
ET.register_namespace("xlink", XLINK)
ET.register_namespace("dc", "http://purl.org/dc/elements/1.1/")
ET.register_namespace("cc", "http://creativecommons.org/ns#")
ET.register_namespace("rdf", "http://www.w3.org/1999/02/22-rdf-syntax-ns#")


def tag(name):
    return f"{{{SVG}}}{name}"


def rewrite_svg(path, size):
    tree = ET.parse(path)
    root = tree.getroot()
    root.set("width", f"{size[0]:g}mm")
    root.set("height", f"{size[1]:g}mm")
    definitions = {node.get("id"): node for node in root.iter() if node.get("id")}
    counters = Counter()

    def expand_uses(parent, owner=None):
        owner = parent.get("id") or owner
        for index, use in enumerate(list(parent)):
            if use.tag != tag("use"):
                expand_uses(use, owner)
                continue
            reference = use.get(f"{{{XLINK}}}href", "")
            template = definitions.get(reference[1:])
            if template is None or template.tag != tag("path"):
                continue
            obj = deepcopy(template)
            obj.attrib.pop("id", None)
            obj.attrib.update({key: value for key, value in use.attrib.items()
                               if key not in {f"{{{XLINK}}}href", "x", "y", "transform"}})
            translate = f"translate({use.get('x', '0')} {use.get('y', '0')})"
            obj.set("transform", " ".join(filter(None, (use.get("transform"), translate, obj.get("transform")))))
            if owner:
                counters[owner] += 1
                obj.set("id", f"{owner}-object-{counters[owner]}")
            parent.remove(use)
            parent.insert(index, obj)
    expand_uses(root)
    for text in root.iter(tag("text")):
        properties = declarations(text.attrib.pop("style", ""))
        expand_font(properties)
        for key, value in properties.items():
            text.set(key, value)
    if list(root.iter(tag("image"))) or list(root.iter(tag("use"))):
        raise ValueError("SVG export contains an embedded raster or shared object")
    tree.write(path, encoding="UTF-8", xml_declaration=True)


def declarations(value):
    return {key.strip(): val.strip() for key, val in
            (part.split(":", 1) for part in value.split(";") if ":" in part)}


def expand_font(properties):
    if "font" not in properties:
        return
    font = properties["font"]
    match = re.fullmatch(r"(.*?)\s*([\d.]+)(?:px|pt)\s+(.+)", font)
    if match is None:
        raise ValueError(f"Unrecognized SVG font declaration {font!r}")
    traits, size, family = match.groups()
    properties.pop("font")
    properties["font-family"] = family.strip("'\" ")
    properties["font-size"] = size
    properties["font-weight"] = "bold" if re.search(r"\b(?:bold|700)\b", traits) else "normal"
    if "italic" in traits:
        properties["font-style"] = "italic"


def inherited_styles(root):
    classes = {}
    for stylesheet in root.iter(tag("style")):
        for selectors, props in re.findall(r"([^{}]+)\{([^{}]+)\}", stylesheet.text or ""):
            for selector in selectors.split(","):
                if re.fullmatch(r"\s*\.[\w-]+\s*", selector):
                    classes[selector.strip()[1:]] = declarations(props)

    def visit(node, inherited, identifier=None):
        properties = dict(inherited)
        properties.update({key: value for key, value in node.attrib.items() if key in {
            "fill", "stroke", "stroke-width", "font-size", "font-family", "font-weight",
        }})
        for name in node.get("class", "").split():
            properties.update(classes.get(name, {}))
        properties.update(declarations(node.get("style", "")))
        properties = {key.strip(): value.strip() for key, value in properties.items()}
        expand_font(properties)
        own_id = node.get("id", node.get("data-name", ""))
        identifier = own_id if own_id.startswith("rf-") else identifier
        if identifier and node.tag in {tag("path"), tag("rect"), tag("circle"), tag("polyline"),
                                       tag("line"), tag("text"), tag("tspan"), tag("polygon")}:
            yield identifier, properties
        if node.tag not in {tag("defs"), tag("clipPath")}:
            for child in node:
                yield from visit(child, properties, identifier)

    objects = defaultdict(list)
    for identifier, properties in visit(root, {}):
        objects[identifier].append(properties)
    return objects


def property_value(key, value):
    if not value:
        return None
    if key in {"stroke-width", "font-size"}:
        try:
            return float(Decimal(value.removesuffix("px").removesuffix("pt")))
        except InvalidOperation:
            return None
    if key in {"fill", "stroke"}:
        try:
            return to_hex(value) if value != "none" else "none"
        except ValueError:
            return None
    if key == "font-family":
        value = value.split(",")[0].strip("'\" ")
        return "Arial" if value == "ArialMT" else value
    if key == "font-weight":
        return {"700": "bold", "400": "normal"}.get(value, value)
    return value


def learn_overrides(original, edited):
    before, after = (ET.parse(path).getroot() for path in (original, edited))
    if before.get("viewBox") != after.get("viewBox"):
        def box_size(node):
            return [float(part) for part in node.get("viewBox", "").replace(",", " ").split()][2:]
        first, second = box_size(before), box_size(after)
        if len(first) != 2 or len(second) != 2 or any(abs(a - b) > 0.05 for a, b in zip(first, second)):
            raise ValueError("The artboard scale changed. Re-export at the original size or review recipe values manually.")
    old, new = inherited_styles(before), inherited_styles(after)
    matches = (old.keys() & new.keys())
    if not matches:
        raise ValueError("No named objects matched. Re-export using Layer Names, or use the edited SVG as a visual reference.")
    roles = {
        "frame": {"stroke-width": "frame_pt", "stroke": "axis_color"},
        "line": {"stroke-width": "line_pt"},
        "bar": {"stroke-width": "bar_edge_pt", "stroke": "bar_edge_color"},
        "box": {"stroke-width": "box_edge_pt"},
        "error": {"stroke-width": "error_pt"},
        "point": {"stroke-width": "point_edge_pt", "stroke": "point_edge_color"},
        "replicate": {"fill": "replicate_fill", "stroke-width": "point_edge_pt", "stroke": "point_edge_color"},
        "axislabel": {"font-family": "font", "font-weight": "font_weight", "font-size": "axis_font_pt"},
        "ticklabel": {"font-family": "font", "font-weight": "font_weight", "font-size": "tick_font_pt"},
        "legend": {"font-family": "font", "font-weight": "font_weight", "font-size": "legend_font_pt"},
    }
    observations = defaultdict(list)
    for identifier in sorted(matches):
        role = identifier.split("-")[1]
        for key, style_key in roles.get(role, {}).items():
            for original_obj, edited_obj in zip(old[identifier], new[identifier]):
                past = property_value(key, original_obj.get(key, ""))
                present = property_value(key, edited_obj.get(key, ""))
                if past is not None and present is not None:
                    observations[style_key].append((past, present))
        if role in {"bar", "point", "line", "box", "violin"}:
            fields = identifier.split("-")
            if len(fields) > 2 and fields[2] != "none":
                color = "stroke" if role == "line" else "fill"
                for original_obj, edited_obj in zip(old[identifier], new[identifier]):
                    past = property_value(color, original_obj.get(color, ""))
                    present = property_value(color, edited_obj.get(color, ""))
                    if past and present:
                        observations["series:" + fields[2]].append((past, present))
    overrides, review = {}, []
    for key, values in sorted(observations.items()):
        changed = Counter(present for past, present in values if past != present)
        if not changed:
            continue
        if len(changed) == 1 and sum(changed.values()) == len(values):
            overrides[key] = next(iter(changed))
        else:
            review.append({"setting": key, "matched_objects": len(values), "changed_values": dict(changed)})
    return overrides, review, len(matches)
