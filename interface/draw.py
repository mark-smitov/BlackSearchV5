import os

from interface.banner import BANNER, MAX_BANNER_W, PHOENIX, MAX_ART_W
from interface.menu import MENU_ITEMS


def clear():
    os.system("cls" if os.name == "nt" else "clear")


def show_interface():
    clear()

    banner_total_w = MAX_BANNER_W + 2
    side_w = banner_total_w - MAX_ART_W - 2
    left_w = (side_w + 1) // 2
    right_w = side_w // 2
    inner_w = MAX_BANNER_W + 2
    total_w = inner_w + 2

    print("┌" + "─" * (total_w - 2) + "┐")
    for line in BANNER.split("\n"):
        print("│ " + line + " │")
    print("└" + "─" * (total_w - 2) + "┘")
    print()

    half = len(MENU_ITEMS) // 2
    rows = []
    for i in range(len(PHOENIX)):
        l_str = " " * left_w
        r_str = " " * right_w

        if i < half:
            l_num, l_text = MENU_ITEMS[i]
            l_str = f" [{l_num}] {l_text}".ljust(left_w)
            if i + half < len(MENU_ITEMS):
                r_num, r_text = MENU_ITEMS[i + half]
                r_str = f" [{r_num}] {r_text}".ljust(right_w)
        elif i == half and len(MENU_ITEMS) % 2:
            num, text = MENU_ITEMS[-1]
            l_str = f" [{num}] {text}".ljust(left_w)

        rows.append((l_str, r_str, PHOENIX[i]))

    print("┌" + "─" * left_w + "┬" + "─" * right_w + "┬" + "─" * MAX_ART_W + "┐")
    for l_str, r_str, art in rows:
        print(f"│{l_str}│{r_str}│{art}│")
    print("└" + "─" * left_w + "┴" + "─" * right_w + "┴" + "─" * MAX_ART_W + "┘")
    print()