# -*- coding: utf-8 -*-
"""Shared, auditable team crest catalog used by all page builders."""

import json
import re
from urllib.parse import urlsplit

from lib.paths import CRESTS_DIR, ROOT, TEAMS_JSON
from lib.team_names import normalize_name


def load_catalog():
    payload = json.loads(TEAMS_JSON.read_text(encoding="utf-8"))
    return payload["teams"]


def normalize_team(name):
    return normalize_name(name)


def verified_paths(catalog):
    return {
        item["name"]: item["path"]
        for item in catalog.values()
        if item.get("status") == "verified" and item.get("path")
    }


def load_legacy_map():
    return verified_paths(load_catalog())


def validate_catalog(catalog):
    problems = []
    for item in catalog.values():
        name, status, path = item.get("name"), item.get("status"), item.get("path")
        if status == "fallback":
            if path:
                problems.append(f"文字徽章不应带图片路径: {name}")
            continue
        if status != "verified":
            problems.append(f"未知队徽状态: {name} -> {status}")
            continue
        if not isinstance(path, str) or not re.fullmatch(
            r"assets/crests/[^/\\:]+\.png", path
        ):
            problems.append(f"队徽路径无效: {name} -> {path}")
        elif (
            not (ROOT / path).is_file()
            or (ROOT / path).resolve().parent != CRESTS_DIR.resolve()
        ):
            problems.append(f"队徽文件不存在或越界: {name} -> {path}")
        kind = item.get("source_type")
        source = item.get("source_url")
        if not all(isinstance(x, str) and x.strip() for x in (kind, source)):
            problems.append(f"缺少来源元数据: {name}")
        elif kind == "manual":
            if not source.startswith("manual:") or not source[7:].strip():
                problems.append(f"缺少手工来源标记: {name}")
        elif urlsplit(source).scheme != "https" or not urlsplit(source).hostname:
            problems.append(f"缺少 HTTPS 来源: {name}")
    return problems
