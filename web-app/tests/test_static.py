"""Tests for the stylesheet modules, the theme and the page scripts."""

import re
from pathlib import Path

import pytest

CONTRACT_SELECTORS = [
    ".card",
    ".table",
    ".btn",
    ".btn-danger",
    ".form-field",
    ".error",
    ".muted",
    ".badge.up",
    ".badge.warning",
    ".badge.down",
    ".badge.paused",
    ".badge.pending",
    ".site-header",
    ".error-page",
    ".error-code",
]
MODULES = ["tokens", "base", "layout", "nav", "components", "menu", "pages"]
HEX_COLOUR = re.compile(r"#[0-9a-fA-F]{3,8}\b")


@pytest.fixture(name="static")
def static_fixture(app):
    """Return the app's static folder."""
    return Path(app.static_folder)


def read_css(static, name):
    """Return the text of one stylesheet module."""
    return (static / "css" / f"{name}.css").read_text()


def all_css(static):
    """Return the text of every module, in import order."""
    return "\n".join(read_css(static, name) for name in MODULES)


def rule_body(css, selector):
    """Return the declarations of the standalone rule for a selector."""
    match = re.search(rf"^{re.escape(selector)} \{{(.*?)\}}", css, re.M | re.S)
    assert match, f"no standalone rule for {selector}"
    return match.group(1)


def fetch(client, path):
    """Return a served file's text and close the response."""
    response = client.get(path)
    try:
        assert response.status_code == 200
        return response.data.decode()
    finally:
        response.close()


def test_entry_point_imports_every_module_in_order(static):
    """style.css imports each module, and no module is left out."""
    entry = (static / "style.css").read_text()

    imports = re.findall(r'@import url\("css/(\w+)\.css"\);', entry)
    assert imports == MODULES
    assert sorted(path.stem for path in (static / "css").glob("*.css")) == sorted(
        MODULES
    )


@pytest.mark.parametrize("name", MODULES)
def test_every_module_is_served(client, name):
    """Each module can be fetched from the paths style.css imports."""
    assert ":" in fetch(client, f"/static/css/{name}.css")


@pytest.mark.parametrize("selector", CONTRACT_SELECTORS)
def test_every_shared_class_has_a_rule_with_declarations(static, selector):
    """Each class is styled by a rule of its own that actually sets something."""
    body = rule_body(all_css(static), selector)

    assert re.search(r"[a-z-]+:\s*\S", body)


def test_error_text_is_red_and_hidden_elements_stay_hidden(static):
    """Errors use the danger colour, and the hidden attribute always wins."""
    css = all_css(static)

    assert re.search(r"color:\s*var\(--danger\)", rule_body(css, ".error"))
    assert re.search(r"display:\s*none\s*!important", rule_body(css, "[hidden]"))


def test_small_screen_rules_exist_and_are_not_empty(static):
    """The small-screen blocks contain rules for the table and the header."""
    components = read_css(static, "components")
    nav = read_css(static, "nav")

    assert re.search(
        r"@media \(max-width: 640px\) \{.*overflow-x: auto", components, re.S
    )
    assert re.search(
        r"@media \(max-width: 640px\) \{.*flex-direction: column", nav, re.S
    )


def test_every_colour_variable_in_use_is_defined(static):
    """No rule uses a variable that tokens.css does not define."""
    css = all_css(static)
    defined = set(re.findall(r"^\s*(--[\w-]+):", read_css(static, "tokens"), re.M))
    used = set(re.findall(r"var\((--[\w-]+)\)", css))

    assert used
    assert used <= defined


def test_no_module_hard_codes_a_colour(static):
    """Colours live in tokens.css only, so dark mode cannot be bypassed."""
    for name in MODULES:
        if name != "tokens":
            assert not HEX_COLOUR.findall(read_css(static, name)), name
            assert "rgb(" not in read_css(static, name), name


def test_every_themed_colour_has_a_light_and_a_dark_value(static):
    """Each colour token is written as light-dark(light, dark)."""
    tokens = read_css(static, "tokens")
    colours = re.findall(r"^\s*(--[\w-]+):\s*(.+);$", tokens, re.M)
    themed = {name for name, value in colours if value.startswith("light-dark(")}

    assert len(themed) >= 25
    for name, value in colours:
        if HEX_COLOUR.search(value) or "rgba(" in value:
            assert name in themed or name == "--on-danger", name


def test_theme_can_be_forced_either_way(static):
    """data-theme picks the colour scheme, and the default follows the system."""
    tokens = read_css(static, "tokens")

    assert "color-scheme: light dark;" in rule_body(tokens, ":root")
    assert "color-scheme: light;" in rule_body(tokens, ':root[data-theme="light"]')
    assert "color-scheme: dark;" in rule_body(tokens, ':root[data-theme="dark"]')


def test_status_badges_have_their_own_colours(static):
    """Each status badge has its own background and text colour variables."""
    components = read_css(static, "components")
    seen = {}
    for status in ("up", "warning", "down", "paused", "pending"):
        seen[status] = tuple(
            re.findall(
                r"(?<![a-z-])(?:background|color):\s*var\((--[\w-]+)\);",
                rule_body(components, f".badge.{status}"),
            )
        )

    assert all(len(pair) == 2 for pair in seen.values())
    assert len({pair[0] for pair in seen.values() if pair[0] != "--neutral-bg"}) == 4
    assert seen["up"] != seen["down"] != seen["warning"]
    assert seen["paused"] == ("--neutral-bg", "--neutral-text")


def test_forms_and_headings_are_centred(static):
    """Form cards and the narrow page wrapper centre themselves."""
    layout = read_css(static, "layout")
    components = read_css(static, "components")

    assert "margin-inline: auto" in rule_body(components, "form.card")
    assert "max-width: var(--form-width)" in rule_body(components, "form.card")
    assert "margin-inline: auto" in rule_body(layout, ".narrow")
    assert "margin-inline: auto" in rule_body(layout, ".container")
    assert "text-align: center" in rule_body(layout, ".narrow > h1,\n.narrow > .muted")


def test_nav_links_are_rounded_buttons_with_hover_animation(static):
    """Nav items are pills that lift on hover and respect reduced motion."""
    nav = read_css(static, "nav")
    base = read_css(static, "base")

    pill = rule_body(nav, ".nav-link,\n.nav-button")
    assert "border-radius: var(--radius-pill)" in pill
    assert "translateY(-1px)" in rule_body(nav, ".nav-link:hover,\n.nav-button:hover")
    assert "transition:" in rule_body(nav, ".nav-link,\n.nav-button")
    assert "prefers-reduced-motion: reduce" in base
    assert "transition: none !important" in base


def test_every_page_loads_the_theme_stylesheet_and_confirm_script(client):
    """The base template links the stylesheet, theme script and confirm script."""
    body = client.get("/login").data.decode()

    assert body.index("/static/theme.js") < body.index("/static/style.css")
    assert '/static/confirm.js" defer' in body


def test_theme_toggle_is_in_the_nav_and_hidden_until_the_script_runs(client):
    """The toggle button exists on every page but is hidden without JavaScript."""
    body = client.get("/login").data.decode()

    start = body.index('<button class="menu-item" id="theme-toggle"')
    tag = body[start : body.index(">", start)]
    assert "hidden" in tag
    assert 'aria-pressed="false"' in tag


def test_theme_script_remembers_the_choice_and_follows_the_system(client):
    """The theme script stores the choice and listens to the system setting."""
    script = fetch(client, "/static/theme.js")

    assert 'localStorage.getItem("theme")' in script
    assert 'localStorage.setItem("theme"' in script
    assert "prefers-color-scheme: dark" in script
    assert "root.dataset.theme = next" in script
    assert 'getElementById("theme-toggle")' in script


def test_confirm_script_only_blocks_the_submit_when_the_user_cancels(client):
    """The script listens for submits and cancels one only if confirm is declined."""
    script = fetch(client, "/static/confirm.js")

    assert 'document.addEventListener("submit"' in script
    assert "event.target.dataset.confirm" in script
    guard = "if (message && !window.confirm(message)) {"
    assert f"{guard}\n      event.preventDefault();\n    }}" in script


def test_menu_marks_the_current_page(client):
    """The current page is marked in the menu for assistive tech."""
    body = client.get("/register").data.decode()

    assert 'class="menu-item" href="/register" aria-current="page"' in body
    assert 'class="menu-item" href="/login">Log in</a>' in body


def test_form_pages_use_the_centred_wrapper(client):
    """Register and login wrap their heading and form in the narrow section."""
    for path in ("/register", "/login"):
        body = client.get(path).data.decode()

        assert '<section class="narrow">' in body
        assert body.index('<section class="narrow">') < body.index("<h1>")
        assert body.index("<h1>") < body.index('class="card"')


def nav_markup(body):
    """Return the header nav, split into its top-level part and its menu."""
    nav = body[body.index('<nav class="nav">') : body.index("</nav>")]
    menu_start = nav.index('<details class="menu"')
    return nav[:menu_start], nav[menu_start:]


def test_only_dashboard_and_demo_are_top_level_links(client, database, login):
    """Everything else lives in the hamburger menu, not the bar."""
    login(client, database)

    top, menu = nav_markup(client.get("/page").data.decode())

    assert re.findall(r'href="([^"]+)"', top) == ["/dashboard", "/demo/flaky"]
    assert re.findall(r'href="([^"]+)"', menu) == ["/settings"]
    assert 'action="/logout"' in menu
    assert 'id="theme-toggle"' in menu


def test_logged_out_nav_has_no_top_level_links(client):
    """Visitors see only the menu, with log in and register inside it."""
    top, menu = nav_markup(client.get("/login").data.decode())

    assert "href=" not in top
    assert re.findall(r'href="([^"]+)"', menu) == ["/login", "/register"]
    assert "/settings" not in menu
    assert "/logout" not in menu


def test_menu_button_is_labelled_and_the_icon_is_decorative(client):
    """The hamburger has an accessible name and its icon is hidden from readers."""
    _, menu = nav_markup(client.get("/login").data.decode())

    assert '<summary class="nav-button menu-button" aria-label="Open menu">' in menu
    assert '<span class="menu-icon" aria-hidden="true"></span>' in menu


def test_settings_link_is_marked_when_on_the_settings_page(client, database, login):
    """The menu marks Settings as the current page."""
    login(client, database)

    body = client.get("/settings").data.decode()

    assert 'href="/settings" aria-current="page"' in body


def test_menu_script_closes_on_escape_and_outside_click(client):
    """The script closes the open menu for Escape and for clicks elsewhere."""
    script = fetch(client, "/static/menu.js")

    assert 'getElementById("site-menu")' in script
    assert '"Escape"' in script
    assert "menu.contains(event.target)" in script
    assert "menu.open = false" in script
    assert "summary" in script
    assert '/static/menu.js" defer' in client.get("/login").data.decode()


def test_menu_is_a_floating_panel_that_does_not_move_the_page(static):
    """The panel is positioned under the button, above the page, and animated."""
    menu = read_css(static, "menu")

    assert "position: relative" in rule_body(menu, ".menu")
    panel = rule_body(menu, ".menu-panel")
    assert "position: absolute" in panel
    assert "z-index" in panel
    assert "right: 0" in panel
    assert "animation: menu-in" in panel
    assert "@keyframes menu-in" in menu
    assert "display: none" in rule_body(menu, ".menu-item[hidden]")
    assert "display: none" in rule_body(menu, ".menu-button::-webkit-details-marker")


def test_form_script_can_check_that_two_fields_match(client):
    """The form script supports data-match for the password confirmation."""
    script = fetch(client, "/static/form-errors.js")

    assert "field.dataset.match" in script
    assert "field.form.elements[field.dataset.match]" in script
    assert "other.value !== value" in script


def test_detail_grid_is_horizontal_and_stacks_on_narrow_screens(static):
    """The monitor page grid has five columns and one column below 900px."""
    css = read_css(static, "pages")
    wide = rule_body(css, ".detail-grid")
    narrow = css.split("@media (max-width: 900px)")[1]

    assert "display: grid" in wide
    assert "repeat(5, minmax(0, 1fr))" in wide
    assert '"checks checks checks incidents incidents"' in wide
    assert "grid-template-columns: minmax(0, 1fr)" in narrow
    assert '"checks"' in narrow
    assert not re.search(r"#[0-9a-fA-F]{3,8}\b", css)
