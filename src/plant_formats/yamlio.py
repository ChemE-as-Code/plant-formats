"""YAML loading that remembers where each value was written, for file:line findings."""

from __future__ import annotations

from typing import Any

import yaml

Path = tuple[object, ...]


def load_with_lines(text: str) -> tuple[Any, dict[Path, int]]:
    """The YAML document in ``text`` and the 1-based line of every key and list item, by path.

    Raises ``yaml.YAMLError`` (with ``problem_mark``) for text that is not YAML.
    """
    loader = yaml.SafeLoader(text)
    try:
        node = loader.get_single_node()
        if node is None:
            return None, {(): 1}
        lines: dict[Path, int] = {(): node.start_mark.line + 1}
        data = _build(loader, node, (), lines)
    finally:
        loader.dispose()
    return data, lines


def _build(loader: yaml.SafeLoader, node: yaml.Node, path: Path, lines: dict[Path, int]) -> Any:
    if isinstance(node, yaml.MappingNode):
        loader.flatten_mapping(node)
        result: dict[Any, Any] = {}
        for key_node, value_node in node.value:
            key = loader.construct_object(key_node, deep=True)
            child = (*path, key)
            lines[child] = key_node.start_mark.line + 1
            result[key] = _build(loader, value_node, child, lines)
        return result
    if isinstance(node, yaml.SequenceNode):
        items = []
        for i, item in enumerate(node.value):
            child = (*path, i)
            lines[child] = item.start_mark.line + 1
            items.append(_build(loader, item, child, lines))
        return items
    return loader.construct_object(node, deep=True)


def line_of(path: Path, lines: dict[Path, int]) -> int:
    """The line of the longest prefix of ``path`` that was written in the file."""
    for end in range(len(path), -1, -1):
        if path[:end] in lines:
            return lines[path[:end]]
    return 1
