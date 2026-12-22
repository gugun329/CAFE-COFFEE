"""Membuat ilustrasi SVG untuk tiap menu (palet: Roasted Bean, Warm Beige, Amber Glow, Soft Cream).

Jalankan:  python tools/generate_images.py
"""
import os

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "static", "img")
BEAN, BEIGE, AMBER, CREAM, DARK = "#5C4033", "#E6D3B3", "#C97B5A", "#FAF3E0", "#3E2A21"


def wrap(inner, bg=CREAM):
    return (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 240 240" role="img">'
        f'<rect width="240" height="240" rx="28" fill="{BEIGE}"/>'
        f'<circle cx="120" cy="124" r="98" fill="{bg}"/>'
        f"{inner}</svg>"
    )


def steam():
    return (f'<g fill="none" stroke="{AMBER}" stroke-width="4" stroke-linecap="round" opacity=".8">'
            '<path d="M100 66c-8 10 8 16 0 28"/><path d="M122 58c-8 10 8 16 0 28"/>'
            '<path d="M144 66c-8 10 8 16 0 28"/></g>')


def mug(liquid, foam=None, extra="", small=False):
    s = 0.82 if small else 1
    body = (
        f'<ellipse cx="120" cy="196" rx="84" ry="13" fill="{BEIGE}" stroke="{BEAN}" stroke-width="3"/>'
        f'<path d="M64 112h112v36q0 46-56 46t-56-46z" fill="{CREAM}" stroke="{BEAN}" stroke-width="5" stroke-linejoin="round"/>'
        f'<path d="M176 126q36-2 30 24-5 22-36 22" fill="none" stroke="{BEAN}" stroke-width="6" stroke-linecap="round"/>'
        f'<ellipse cx="120" cy="112" rx="56" ry="13" fill="{liquid}" stroke="{BEAN}" stroke-width="4"/>'
    )
    if foam:
        body += f'<ellipse cx="120" cy="112" rx="46" ry="9" fill="{foam}"/>'
    return f'<g transform="translate(120 130) scale({s}) translate(-120 -130)">{steam()}{body}{extra}</g>'


GLASS = "M62 64h116l-12 142H74z"


def glass(layers, ice=True, straw=AMBER, extra="", top=None):
    """layers: daftar (warna, tinggi_px) dari bawah ke atas, total maksimal 130."""
    y = 204
    fills = ""
    for color, h in layers:
        y -= h
        fills += f'<rect x="50" y="{y}" width="140" height="{h + 1}" fill="{color}"/>'
    cubes = ""
    if ice:
        cubes = (
            '<g fill="#FFFFFF" opacity=".35" stroke="#FFFFFF" stroke-width="1.5">'
            '<rect x="78" y="96" width="30" height="30" rx="6" transform="rotate(-12 93 111)"/>'
            '<rect x="122" y="110" width="30" height="30" rx="6" transform="rotate(10 137 125)"/>'
            '<rect x="90" y="146" width="30" height="30" rx="6" transform="rotate(8 105 161)"/>'
            '</g>'
        )
    topfill = f'<ellipse cx="120" cy="{y}" rx="55" ry="7" fill="{top}"/>' if top else ""
    return (
        f'<defs><clipPath id="c"><path d="{GLASS}"/></clipPath></defs>'
        f'<path d="M136 20l14 52" stroke="{straw}" stroke-width="9" stroke-linecap="round"/>'
        f'<g clip-path="url(#c)">{fills}{cubes}{topfill}</g>'
        f'<path d="{GLASS}" fill="#FFFFFF" fill-opacity=".12" stroke="{BEAN}" stroke-width="5" stroke-linejoin="round"/>'
        f'<path d="M76 80l8 100" stroke="#FFFFFF" stroke-width="5" stroke-linecap="round" opacity=".55"/>'
        f'{extra}'
    )


def lemon():
    return (f'<g transform="translate(176 74)"><circle r="22" fill="#F4D35E" stroke="{BEAN}" stroke-width="3"/>'
            '<circle r="16" fill="#FBE9A0"/><g stroke="#F4D35E" stroke-width="3">'
            '<path d="M0 -16V16M-16 0H16M-11 -11L11 11M11 -11L-11 11"/></g></g>')


def lychee():
    return (f'<g stroke="{BEAN}" stroke-width="3"><circle cx="102" cy="168" r="14" fill="#FBE4E4"/>'
            '<circle cx="132" cy="178" r="14" fill="#FBE4E4"/>'
            f'<circle cx="104" cy="168" r="5" fill="#8A5A44" stroke="none"/></g>'
            f'<path d="M150 66c10-14 28-10 30 2-14 2-24 0-30-2z" fill="#6B8F4E" stroke="{BEAN}" stroke-width="3"/>')


def drizzle(color):
    return (f'<path d="M72 92q14 14 28 0t28 0t28 0t14 6" fill="none" stroke="{color}" '
            'stroke-width="7" stroke-linecap="round"/>')


DRINKS = {
    # --- coffee
    "espresso": mug("#2B1A12", foam="#8A5A3C", small=True),
    "americano": glass([("#2B1A12", 100), ("#4A2F22", 22)], top="#6B4630"),
    "cappuccino": mug("#7B4B32", foam="#FAF3E0",
                      extra=f'<path d="M120 104c-10-8-20 0-12 8l12 6 12-6c8-8-2-16-12-8z" fill="{AMBER}" opacity=".7"/>'),
    "latte": glass([("#7B4B32", 28), ("#C9A27F", 52), ("#F4E6D0", 42)], top="#FAF3E0"),
    "caramel-macchiato": glass([("#F4E6D0", 48), ("#C9A27F", 40), ("#5A3524", 36)], top="#FAF3E0",
                               extra=drizzle("#D98E3E")),
    "mocha": mug("#4A2A1C", foam="#FAF3E0",
                 extra='<path d="M92 112q14-8 28 0t28 0" fill="none" stroke="#5C4033" stroke-width="5" stroke-linecap="round"/>'),
    # --- non coffee
    "chocolate": mug("#5A3524", foam="#8A5A44"),
    "matcha-latte": glass([("#F4E6D0", 36), ("#A9C47F", 48), ("#7FA650", 44)], top="#C2D89B"),
    "red-velvet": glass([("#B3263A", 60), ("#D9566A", 40), ("#FAF3E0", 28)], top="#FAF3E0"),
    "taro-latte": glass([("#9B7BB8", 70), ("#C7B0DC", 40), ("#E8DDF0", 20)], top="#F3ECF8"),
    "lemon-tea": glass([("#B8651B", 80), ("#E09B3D", 50)], top="#F0B65A", extra=lemon()),
    "lychee-tea": glass([("#F2C9B8", 60), ("#F8E0D4", 70)], top="#FBEDE6", extra=lychee()),
}


def logo():
    return (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64">'
        f'<circle cx="32" cy="32" r="30" fill="{AMBER}"/>'
        f'<path d="M16 28h26v8a12 12 0 0 1-12 12h-2a12 12 0 0 1-12-12z" fill="{CREAM}"/>'
        f'<path d="M42 30h3a5 5 0 0 1 0 10h-4" fill="none" stroke="{CREAM}" stroke-width="3.5" stroke-linecap="round"/>'
        f'<path d="M23 14c-2 4 2 6 0 10M30 14c-2 4 2 6 0 10M37 14c-2 4 2 6 0 10" fill="none" stroke="{CREAM}" stroke-width="3" stroke-linecap="round"/>'
        "</svg>"
    )


if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    for name, inner in DRINKS.items():
        with open(os.path.join(OUT, f"{name}.svg"), "w", encoding="utf-8") as f:
            f.write(wrap(inner))
    with open(os.path.join(OUT, "logo.svg"), "w", encoding="utf-8") as f:
        f.write(logo())
    print(f"{len(DRINKS)} gambar menu + logo dibuat di {os.path.normpath(OUT)}")
