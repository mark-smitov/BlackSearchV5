BRANCH = "├──"
LAST = "└──"
CONTINUE = "│  "
SPACE = "   "


def _child_prefix(prefix: str, is_last: bool) -> str:
    return prefix + (SPACE if is_last else CONTINUE)


def add_node(name, value, prefix="", is_last=True):
    if value is None:
        return

    if isinstance(value, dict):
        if not value:
            return
        conn = LAST if is_last else BRANCH
        print(f"{prefix}{conn} {name}")
        items = list(value.items())
        for i, (k, v) in enumerate(items):
            add_node(k, v, _child_prefix(prefix, is_last), i == len(items) - 1)
    elif isinstance(value, list):
        if not value:
            return
        conn = LAST if is_last else BRANCH
        print(f"{prefix}{conn} {name} ({len(value)})")
        for i, item in enumerate(value, 1):
            add_node(str(i), item, _child_prefix(prefix, is_last), i == len(value))
    else:
        conn = LAST if is_last else BRANCH
        print(f"{prefix}{conn} {name}: {value}")


def print_tree(data: dict) -> None:
    items = list(data.items())
    for i, (k, v) in enumerate(items):
        add_node(k, v, "", i == len(items) - 1)
