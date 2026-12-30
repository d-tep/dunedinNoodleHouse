"""Build the GitHub Pages site using only the Python standard library."""

import json
import os
import re
import shutil
from html import escape
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "_site"
ID_PATTERN = re.compile(r"[a-z][a-z0-9-]*")
PRICE_PATTERN = re.compile(r"(?:0|[1-9][0-9]*)\.[0-9]{2}")


def require(condition, message):
    if not condition:
        raise ValueError(message)


def text(value, context, allow_empty=False):
    require(isinstance(value, str), f"{context} must be text")
    require(allow_empty or bool(value.strip()), f"{context} cannot be empty")


def validate_photo_review(entry, context):
    # Use the public review permalink so Google keeps the photo and author together.
    if "photo_review" in entry:
        url = entry["photo_review"]
        text(url, f"{context}.photo_review")
        require(re.fullmatch(r"https://www\.google\.com/maps/reviews/data=[A-Za-z0-9!:_-]+", url),
                f"{context}.photo_review must be a Google Maps review link")


def validate_menu(menu):
    require(isinstance(menu, dict), "Menu must be an object")
    sections = menu.get("sections")
    require(isinstance(sections, list) and sections, "Menu needs sections")
    ids = {"menu", "popular", "contact", "top", "dish-search", "pricing", "reviews",
           "photo", "restaurant", "icon-facebook", "icon-instagram", "phone", "pin",
           "clock", "external", "search", "close", "like", "flame", "expand",
           "arrow", "bowl-outline", "seal-top", "seal-bottom"}
    popular_orders = set()

    def unique_id(value, prefix, context, suffix=""):
        require(isinstance(value, str) and ID_PATTERN.fullmatch(value),
                f"{context} needs a lowercase, hyphenated id")
        rendered_id = prefix + value + suffix
        require(rendered_id not in ids, f"Duplicate id: {rendered_id}")
        ids.add(rendered_id)

    for section in sections:
        require(isinstance(section, dict), "Each section must be an object")
        unique_id(section.get("id"), "", "Section")
        context = f"Section {section['id']}"
        validate_photo_review(section, context)
        for field in ("name", "nav_label", "mobile_label"):
            text(section.get(field), f"{context}.{field}")
        text(section.get("description", ""), f"{context}.description", allow_empty=True)
        columns = section.get("columns")
        require(isinstance(columns, list) and 1 <= len(columns) <= 2,
                f"{context} needs one or two columns")
        for column in columns:
            require(isinstance(column, dict), f"{context}: column must be an object")
            text(column.get("title", ""), f"{context}: column title", allow_empty=True)
            items = column.get("items")
            require(isinstance(items, list) and items, f"{context}: column needs items")
            for item in items:
                require(isinstance(item, dict), f"{context}: item must be an object")
                unique_id(item.get("id"), "item-", context)
                item_context = f"{context}, item {item['id']}"
                validate_photo_review(item, item_context)
                text(item.get("name"), f"{item_context}.name")
                for field in ("description", "rating", "spice"):
                    text(item.get(field, ""), f"{item_context}.{field}", allow_empty=True)
                prices = item.get("prices")
                require(isinstance(prices, list) and prices, f"{item_context} needs prices")
                labels = set()
                for price in prices:
                    require(isinstance(price, dict), f"{item_context}: price must be an object")
                    label, amount = price.get("label"), price.get("amount")
                    text(label, f"{item_context}: price label", allow_empty=True)
                    require(label not in labels, f"{item_context}: duplicate price label {label!r}")
                    labels.add(label)
                    require(isinstance(amount, str) and PRICE_PATTERN.fullmatch(amount)
                            and amount != "0.00",
                            f"{item_context}: price must be a positive string like \"14.00\"")
                require(len(prices) == 1 or "" not in labels,
                        f"{item_context}: multiple prices need size labels")
                if "popular_order" in item:
                    order = item["popular_order"]
                    require(type(order) is int and order > 0,
                            f"{item_context}: popular_order must be a positive integer")
                    require(order not in popular_orders, f"Duplicate popular_order: {order}")
                    popular_orders.add(order)
                    unique_id(item["id"], "item-", item_context + " popular", suffix="-popular")
                if "image" in item:
                    image = item["image"]
                    require(isinstance(image, dict), f"{item_context}: image must be an object")
                    text(image.get("alt"), f"{item_context}: image alt")
                    require(isinstance(image.get("illustration", False), bool),
                            f"{item_context}: illustration must be true or false")
                    for field in ("src", "preview"):
                        if field == "preview" and field not in image:
                            continue
                        text(image.get(field), f"{item_context}: image {field}")
                        path = Path(image[field])
                        require(not path.is_absolute() and ".." not in path.parts
                                and path.parts[:1] == ("images",) and (ROOT / path).is_file(),
                                f"{item_context}: image {field} must be an existing file inside images/")


def menu_items(menu):
    return [item for section in menu["sections"]
            for column in section["columns"] for item in column["items"]]


def render_prices(item):
    prices = []
    for price in item["prices"]:
        label = escape(price["label"])
        size = {"M": "Medium", "L": "Large"}.get(label, label)
        prefix = f'<abbr title="{size}">{label}</abbr> ' if label else ""
        prices.append(f'<span>{prefix}${price["amount"]}</span>')
    return '<p class="item-price">' + ' '.join(prices) + '</p>'


def render_rating(item):
    if not item.get("rating"):
        return ""
    return ('<span class="rating" title="Customer rating">'
            '<svg class="icon"><use href="#like"/></svg>'
            f'{escape(item["rating"])}</span>')


def render_image(item):
    if not item.get("image"):
        return ""
    image = item["image"]
    src = escape(image["src"])
    preview = escape(image.get("preview", image["src"]))
    kind = "illustration" if image.get("illustration") else "photo"
    label = '<span class="art-label">Illustration</span>' if image.get("illustration") else ""
    return f"""<a class="dish-photo" href="{src}" aria-label="Enlarge {kind} of {escape(item['name'])}">
        <img src="{preview}" alt="{escape(image['alt'])}" loading="lazy" decoding="async">
        {label}
        <svg class="icon"><use href="#expand"/></svg>
    </a>"""


def photo_review_link(entry, label):
    if not entry.get("photo_review"):
        return ""
    return (f'<a class="photo-review" href="{escape(entry["photo_review"])}" '
            f'target="_blank" rel="noopener">{label} on Google Maps'
            '<svg class="icon"><use href="#external"/></svg></a>')


def description(item):
    result = escape(item.get("description", ""))
    if item.get("spice"):
        result += f" <strong>{escape(item['spice'])}</strong>"
    return f'<p class="item-desc">{result.strip()}</p>' if result else ""


def render_popular(items):
    cards = []
    dots = []
    for item in sorted((i for i in items if "popular_order" in i),
                       key=lambda i: i["popular_order"]):
        cards.append(f"""<div class="menu-item" id="item-{item['id']}-popular">
    {render_image(item)}
    <h3>{escape(item['name'])}</h3>
    {description(item)}
    <div class="card-meta">{render_prices(item)}{render_rating(item)}</div>
</div>""")
        dots.append(
            f'<button type="button" class="carousel-dot" '
            f'aria-label="Show {escape(item["name"])}" '
            f'aria-controls="item-{item["id"]}-popular" aria-current="false"></button>'
        )
    if not cards:
        return ""
    return """<section class="popular-carousel">
    <h2>House favourites</h2>
    <div class="carousel-arrows" hidden>
        <button type="button" aria-label="Previous favourite"><svg class="icon"><use href="#arrow"/></svg></button>
        <button type="button" aria-label="Next favourite"><svg class="icon"><use href="#arrow"/></svg></button>
    </div>
    <div class="menu-grid carousel-track">
""" + "\n".join(cards) + """
    </div>
    <div class="carousel-controls" hidden>
""" + "\n".join(dots) + """
    </div>
</section>"""


def render_sections(menu):
    sections = []
    for section in menu["sections"]:
        columns = []
        for column in section["columns"]:
            title = (f'<h3 class="column-title">{escape(column["title"])}</h3>'
                     if column.get("title") else "")
            items = []
            for item in column["items"]:
                items.append(f"""<div class="list-item" id="item-{item['id']}">
    {render_image(item)}
    <div class="item-info">
        <p class="item-name">{escape(item['name'])}</p>
        {description(item)}
        {photo_review_link(item, "Customer photo")}
    </div>
    <div class="item-meta">
        {render_prices(item)}
        {render_rating(item)}
    </div>
</div>""")
            columns.append('<div class="menu-column">\n' + title + "\n" +
                           "\n".join(items) + "\n</div>")
        desc = (f'<p class="section-desc">{escape(section["description"])}</p>'
                if section.get("description") else "")
        sections.append(f"""<section id="{section['id']}" class="menu-section">
    <h2>{escape(section['name'])}</h2>
    {desc}
    {photo_review_link(section, "Customer photos")}
    <div class="two-column-menu">
""" + "\n".join(columns) + "\n    </div>\n</section>")
    return "\n".join(sections)


def google_panel(key, place_id):
    if not (key and place_id):
        return ""
    return f"""<dialog id="reviews" data-key="{escape(key)}" aria-label="Google reviews and photos">
    <form method="dialog"><button aria-label="Close reviews"><svg class="icon"><use href="#close"/></svg></button></form>
    <p role="status">Loading Google reviews…</p>
    <gmp-place-details>
        <gmp-place-details-place-request place="{escape(place_id)}"></gmp-place-details-place-request>
        <gmp-place-name></gmp-place-name>
        <gmp-place-rating></gmp-place-rating>
        <gmp-place-media lightbox-preferred></gmp-place-media>
        <gmp-place-reviews></gmp-place-reviews>
        <gmp-place-attribution></gmp-place-attribution>
    </gmp-place-details>
    <a href="<!-- MAP_LINK -->" target="_blank" rel="noopener">View on Google Maps ↗</a>
</dialog>"""


GOOGLE_TERMS = """<div class="policies">
    <p><strong>Terms of use</strong> · In-store prices apply here. Uber Eats sets out its prices
    at checkout. Use of Google reviews and photos is subject to the
    <a href="https://www.google.com/intl/en/help/terms_maps/">Google Maps terms</a>
    and <a href="https://policies.google.com/terms">Google Terms of Service</a>.</p>
    <p><strong>Privacy policy</strong> · Menu searches run in your browser. Opening the reviews
    panel connects to Google, which receives information such as your IP address and browser
    details. The <a href="https://policies.google.com/privacy">Google Privacy Policy</a>
    applies to this feature.</p>
</div>"""


def menu_schema(menu):
    base = "https://dunedinnoodlehouse.online/"
    return {
        "@type": "Menu",
        "@id": base + "#menu",
        "name": "Dunedin Noodle House Menu",
        "url": base + "#menu",
        "inLanguage": "en-NZ",
        "hasMenuSection": [
            {
                "@type": "MenuSection",
                "name": section["name"],
                "url": base + "#" + section["id"],
                "hasMenuItem": [
                    {
                        "@type": "MenuItem",
                        "name": item["name"],
                        "url": base + "#item-" + item["id"],
                        **({"image": base + item["image"]["src"]}
                           if "image" in item and not item["image"].get("illustration") else {}),
                        "description": " ".join(filter(None, [
                            item.get("description", ""), item.get("spice", "")
                        ])),
                        "offers": [
                            {
                                "@type": "Offer",
                                "name": price["label"] or "Standard",
                                "price": price["amount"],
                                "priceCurrency": "NZD",
                            }
                            for price in item["prices"]
                        ],
                    }
                    for column in section["columns"] for item in column["items"]
                ],
            }
            for section in menu["sections"]
        ],
    }


def render_page(template, menu, *, maps_key="", place_id=""):
    validate_menu(menu)
    items = menu_items(menu)
    popular = render_popular(items)
    order_url = "https://www.ubereats.com/store-browse-uuid/12c7e7f9-e074-5a16-b707-0b609034ba55"
    map_url = ("https://www.google.com/maps/search/?api=1&query="
               "Dunedin+Noodle+House+16+Hanover+Street+Dunedin+NZ"
               "&query_place_id=ChIJV-sji3KsLqgR1MDhgVc76kY")
    panel = google_panel(maps_key, place_id)
    template = template.replace("<!-- GOOGLE_PANEL -->", panel)
    template = template.replace("<!-- GOOGLE_TERMS -->", GOOGLE_TERMS if panel else "")
    template = template.replace("<!-- MAP_LINK -->", escape(map_url))
    template = template.replace("<!-- MAP_SCHEMA -->", json.dumps(map_url))
    template = template.replace("<!-- ORDER_LINK -->", order_url)
    replacements = {
        "<!-- MENU_POPULAR -->": popular,
        "<!-- MENU_CONTENT -->": render_sections(menu),
        "<!-- MENU_SCHEMA -->": json.dumps(menu_schema(menu), ensure_ascii=False,
                                          separators=(",", ":")).replace("<", "\\u003c"),
    }
    for mode, field in (("MOBILE", "mobile_label"), ("DESKTOP", "nav_label")):
        links = [f'<a href="#{section["id"]}">{escape(section[field])}</a>'
                 for section in menu["sections"]]
        replacements[f"<!-- MENU_NAV_{mode} -->"] = "\n".join(links)
    for marker, content in replacements.items():
        require(template.count(marker) == 1, f"Template must contain exactly one {marker}")
        template = template.replace(marker, content, 1)
    if not popular:
        template = template.replace(' id="popular"', '')
        template = re.sub(r'\s*<a href="#popular">.*?</a>', "", template)
    return template


def build():
    menu = json.loads((ROOT / "menu.json").read_text(encoding="utf-8"))
    template = (ROOT / "templates" / "index.html").read_text(encoding="utf-8")
    page = render_page(template, menu, maps_key=os.getenv("GOOGLE_MAPS_BROWSER_KEY"),
                       place_id=os.getenv("GOOGLE_PLACE_ID"))
    OUTPUT.mkdir(exist_ok=True)
    for filename in ("style.css", "script.js", "404.html", "robots.txt", "sitemap.xml", "CNAME"):
        shutil.copy2(ROOT / filename, OUTPUT / filename)
    shutil.copytree(ROOT / "fonts", OUTPUT / "fonts", dirs_exist_ok=True)
    shutil.copytree(ROOT / "images", OUTPUT / "images", dirs_exist_ok=True)
    (OUTPUT / "index.html").write_text(page, encoding="utf-8")
    (OUTPUT / ".nojekyll").touch()
    print(f"Built {len(menu_items(menu))} menu items into {OUTPUT}")


if __name__ == "__main__":
    try:
        build()
    except (OSError, ValueError) as error:
        raise SystemExit(f"Site build failed: {error}")
