"""The small, bounded editor language accepted at the database boundary."""

import ipaddress
import json
import re
import unicodedata
from urllib.parse import urlsplit

from django.core.exceptions import ValidationError

EMPTY_DOCUMENT = {"type": "doc", "content": [{"type": "paragraph"}]}
MAX_JSON_BYTES = 64 * 1024
MAX_TEXT = 10000
MAX_NODES = 2000
MAX_DEPTH = 20
BLOCKS = {"paragraph", "heading", "bulletList", "orderedList"}
INLINE = {"text", "hardBreak"}


def invalid():
    raise ValidationError({"content": ["Use a supported document within the content limits."]})


def valid_text(value):
    if not isinstance(value, str) or "\0" in value:
        return False
    try:
        value.encode("utf-8")
    except UnicodeEncodeError:
        return False
    return True


def valid_link(value):
    if not valid_text(value) or not value or "\\" in value:
        return False
    if any(char.isspace() or unicodedata.category(char).startswith("C") for char in value):
        return False
    try:
        parsed = urlsplit(value)
        if parsed.scheme not in {"http", "https"} or not parsed.hostname:
            return False
        if parsed.username is not None or parsed.password is not None:
            return False
        # Accessing port validates malformed/out-of-range ports, including IPv6 URLs.
        _ = parsed.port
        return valid_host(parsed)
    except ValueError:
        return False


def valid_host(parsed):
    host = parsed.hostname.encode("idna").decode("ascii")
    if "%" in host:
        return False
    if ":" in host:
        ipaddress.IPv6Address(host)
        return True
    if "[" in parsed.netloc or "]" in parsed.netloc:
        return False
    # Browsers parse numeric-final hosts as IPv4, not ordinary DNS names.
    # Accept canonical dotted IPv4 only, rejecting ambiguous numeric forms.
    labels = host.rstrip(".").split(".")
    if re.fullmatch(r"(?:\d+|0[xX][0-9a-fA-F]*)", labels[-1]):
        address = ipaddress.IPv4Address(host.rstrip("."))
        if parsed.hostname.rstrip(".") != str(address):
            return False
    return len(host) <= 253 and all(
        re.fullmatch(r"[a-zA-Z0-9](?:[a-zA-Z0-9-]{0,61}[a-zA-Z0-9])?", label) for label in labels
    )


def canonical_mark(mark):
    if not isinstance(mark, dict) or not isinstance(mark.get("type"), str):
        invalid()
    kind = mark["type"]
    if kind not in {"bold", "italic", "link"}:
        invalid()
    if kind != "link":
        if set(mark) != {"type"}:
            invalid()
        return {"type": kind}
    if set(mark) != {"type", "attrs"} or not isinstance(mark["attrs"], dict):
        invalid()
    if set(mark["attrs"]) != {"href"} or not valid_link(mark["attrs"]["href"]):
        invalid()
    return {"type": kind, "attrs": {"href": mark["attrs"]["href"]}}


def canonical_marks(value):
    if not isinstance(value, list) or len(value) > 3:
        invalid()
    result = []
    seen = set()
    for mark in value:
        canonical = canonical_mark(mark)
        kind = canonical["type"]
        if kind in seen:
            invalid()
        seen.add(kind)
        result.append(canonical)
    return sorted(result, key=lambda mark: mark["type"])


class DocumentValidator:
    def __init__(self):
        self.nodes = 0
        self.text_characters = 0
        self.parts = []

    def visit(self, node, allowed, depth):
        self.nodes += 1
        if self.nodes > MAX_NODES or depth > MAX_DEPTH or not isinstance(node, dict):
            invalid()
        kind = node.get("type")
        if not isinstance(kind, str) or kind not in allowed:
            invalid()
        if kind == "text":
            return self.text(node)
        if kind == "hardBreak":
            if set(node) != {"type"}:
                invalid()
            self.parts.append("\n")
            return {"type": kind}
        return self.container(node, kind, depth)

    def container(self, node, kind, depth):
        result = {"type": kind}
        permitted = {"type", "content"}
        if kind in {"heading", "orderedList"}:
            permitted.add("attrs")
            result["attrs"] = self.attributes(node, kind)
        if set(node) - permitted:
            invalid()
        children = self.children(node, kind)
        allowed_children = self.children_for(kind)
        content = [self.visit(child, allowed_children, depth + 1) for child in children]
        if content:
            result["content"] = content
        if kind in {"paragraph", "heading"}:
            self.parts.append("\n")
        return result

    @staticmethod
    def children(node, kind):
        children = node.get("content", [])
        if not isinstance(children, list):
            invalid()
        if kind in {"doc", "bulletList", "orderedList", "listItem"} and not children:
            invalid()
        if kind == "listItem" and (
            not isinstance(children[0], dict) or children[0].get("type") != "paragraph"
        ):
            invalid()
        return children

    @staticmethod
    def children_for(kind):
        if kind in {"paragraph", "heading"}:
            return INLINE
        if kind in {"bulletList", "orderedList"}:
            return {"listItem"}
        return BLOCKS

    @staticmethod
    def attributes(node, kind):
        attrs = node.get("attrs", {})
        if not isinstance(attrs, dict):
            invalid()
        key = "level" if kind == "heading" else "start"
        value = attrs.get(key, None if kind == "heading" else 1)
        if set(attrs) - {key} or type(value) is not int:
            invalid()
        if kind == "heading" and value not in {2, 3}:
            invalid()
        if kind == "orderedList" and not 1 <= value <= 2147483647:
            invalid()
        return {key: value}

    def text(self, node):
        value = node.get("text")
        if set(node) - {"type", "text", "marks"} or not valid_text(value) or not value:
            invalid()
        self.text_characters += len(value)
        if self.text_characters > MAX_TEXT:
            invalid()
        self.parts.append(value)
        result = {"type": "text", "text": value}
        if "marks" in node:
            marks = canonical_marks(node["marks"])
            if marks:
                result["marks"] = marks
        return result


def encoded_size(value):
    try:
        return len(
            json.dumps(value, ensure_ascii=False, separators=(",", ":"), allow_nan=False).encode(
                "utf-8"
            )
        )
    except (ValueError, TypeError, RecursionError):
        invalid()


def validate_content(value):
    if encoded_size(value) > MAX_JSON_BYTES:
        invalid()
    validator = DocumentValidator()
    canonical = validator.visit(value, {"doc"}, 1)
    plain_text = "".join(validator.parts).rstrip("\n")
    if len(plain_text) > MAX_TEXT or encoded_size(canonical) > MAX_JSON_BYTES:
        invalid()
    return canonical, plain_text
