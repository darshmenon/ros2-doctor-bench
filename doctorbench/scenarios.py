"""Load and validate scenarios.yaml."""
import yaml

TOOLS = ("nav2_doctor", "armdoc")
REPORT_DT = 0.5


def load(path):
    with open(path) as f:
        raw = yaml.safe_load(f)
    if not isinstance(raw, dict):
        raise ValueError(f"{path}: expected a mapping of tool name to a list of scenarios")
    out = []
    for tool, items in raw.items():
        if tool not in TOOLS:
            raise ValueError(f"unknown tool {tool!r}; known: {', '.join(TOOLS)}")
        if not isinstance(items, list) or not all(isinstance(it, dict) for it in items):
            raise ValueError(f"{path}: {tool!r} must hold a list of scenarios")
        for it in items:
            out.append(validate(dict(it, tool=tool)))
    ids = [s["id"] for s in out]
    if len(set(ids)) != len(ids):
        raise ValueError("duplicate scenario ids")
    return out


def validate(s):
    for k in ("id", "kind", "duration", "expect"):
        if k not in s:
            raise ValueError(f"scenario {s.get('id')!r}: missing {k!r}")
    if isinstance(s["duration"], bool) or not isinstance(s["duration"], (int, float)) or not s["duration"] > 0:
        raise ValueError(f"scenario {s['id']!r}: duration must be a positive number of seconds")
    if s["kind"] == "fault":
        for k in ("at", "for", "fault"):
            if k not in s:
                raise ValueError(f"scenario {s['id']!r}: fault scenario needs {k!r}")
        for k in ("at", "for"):
            if isinstance(s[k], bool) or not isinstance(s[k], (int, float)) or s[k] < 0 or s[k] != s[k]:
                raise ValueError(f"scenario {s['id']!r}: {k!r} must be a number of seconds, not negative")
        if s["for"] == 0:
            raise ValueError(f"scenario {s['id']!r}: 'for' must be longer than 0 s, or nothing is injected")
        if not isinstance(s["expect"], str) or s["expect"] == "none":
            raise ValueError(f"scenario {s['id']!r}: fault scenario needs one expected code")
        if s["at"] + s["for"] >= s["duration"]:
            raise ValueError(f"scenario {s['id']!r}: duration must outlast the fault")
    elif s["kind"] == "healthy":
        if s["expect"] != "none":
            raise ValueError(f"scenario {s['id']!r}: healthy control must expect none")
    else:
        raise ValueError(f"scenario {s['id']!r}: kind must be fault or healthy")
    return s
