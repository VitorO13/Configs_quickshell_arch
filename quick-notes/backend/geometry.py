"""Logical desktop coordinates; no note data enters this module."""
from dataclasses import dataclass, asdict


@dataclass(frozen=True)
class Rect:
    x: int
    y: int
    width: int
    height: int

    def data(self):
        return asdict(self)


def workarea(monitor):
    scale = monitor.get("scale", 1) or 1
    width, height = monitor["width"], monitor["height"]
    if monitor.get("transform", 0) % 2:
        width, height = height, width
    left, top, right, bottom = monitor.get("reserved", [0, 0, 0, 0])
    top = max(42, top)
    return Rect(round(monitor["x"] + left + 8), round(monitor["y"] + top + 8),
                max(1, round(width / scale - left - right - 16)),
                max(1, round(height / scale - top - bottom - 16)))


def clamp(rect, area):
    width = max(min(440, area.width), min(round(rect.width), area.width))
    height = max(min(280, area.height), min(round(rect.height), area.height))
    return Rect(max(area.x, min(round(rect.x), area.x + area.width - width)),
                max(area.y, min(round(rect.y), area.y + area.height - height)), width, height)


def initial(area):
    width, height = round(area.width * .56), round(area.height * .62)
    return clamp(Rect(area.x + (area.width - width) // 2, area.y, width, height), area)


def drag(rect, area, edge, dx, dy):
    if edge == "move":
        return clamp(Rect(rect.x + dx, rect.y + dy, rect.width, rect.height), area)
    left, top, right, bottom = rect.x, rect.y, rect.x + rect.width, rect.y + rect.height
    min_w, min_h = min(440, area.width), min(280, area.height)
    if "w" in edge:
        left = max(area.x, min(left + dx, right - min_w))
    if "e" in edge:
        right = min(area.x + area.width, max(right + dx, left + min_w))
    if "n" in edge:
        top = max(area.y, min(top + dy, bottom - min_h))
    if "s" in edge:
        bottom = min(area.y + area.height, max(bottom + dy, top + min_h))
    return Rect(round(left), round(top), round(right - left), round(bottom - top))


def terminal_rect(panel):
    return Rect(panel.x + 8, panel.y + 62, max(1, panel.width - 16), max(1, panel.height - 70))
