"""Tests for the stylesheet and page scripts."""

import re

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


def fetch(client, path):
    """Return a static file's text and close the response."""
    response = client.get(path)
    try:
        assert response.status_code == 200
        return response.data.decode()
    finally:
        response.close()


def rule_body(css, selector):
    """Return the declarations of the standalone rule for a selector."""
    match = re.search(rf"^{re.escape(selector)} \{{(.*?)\}}", css, re.M | re.S)
    assert match, f"no standalone rule for {selector}"
    return match.group(1)


@pytest.mark.parametrize("selector", CONTRACT_SELECTORS)
def test_stylesheet_defines_every_shared_class_with_declarations(client, selector):
    """Each class is styled by a rule of its own that actually sets something."""
    body = rule_body(fetch(client, "/static/style.css"), selector)

    assert re.search(r"[a-z-]+:\s*\S", body)


def test_error_text_is_red_and_hidden_elements_stay_hidden(client):
    """Errors are red, and the hidden attribute always wins over other rules."""
    css = fetch(client, "/static/style.css")

    assert re.search(r"color:\s*var\(--danger\)", rule_body(css, ".error"))
    assert re.search(r"display:\s*none\s*!important", rule_body(css, "[hidden]"))


def test_stylesheet_has_a_non_empty_small_screen_rule(client):
    """There is a small-screen block and it contains rules."""
    css = fetch(client, "/static/style.css")

    match = re.search(r"@media \(max-width: 640px\) \{(.*)\}\s*$", css, re.S)
    assert match
    assert ".table {" in match.group(1)
    assert "overflow-x: auto" in match.group(1)


def test_badge_colours_are_distinct(client):
    """Each status badge has its own background and text colours."""
    css = fetch(client, "/static/style.css")
    colours = {
        status: tuple(
            re.findall(
                r"(?<![a-z-])(?:background|color):\s*([^;]+);",
                rule_body(css, f".badge.{status}"),
            )
        )
        for status in ("up", "warning", "down", "paused", "pending")
    }

    assert all(len(values) == 2 for values in colours.values())
    assert len(set(colours.values())) == 5
    assert len({values[0] for values in colours.values()}) == 5


def test_every_page_loads_the_stylesheet_and_confirm_script(client):
    """The base template links the stylesheet and the confirm script."""
    body = client.get("/login").data.decode()

    assert '/static/style.css"' in body
    assert '/static/confirm.js" defer' in body


def test_confirm_script_only_blocks_the_submit_when_the_user_cancels(client):
    """The script listens for submits and cancels one only if confirm is declined."""
    script = fetch(client, "/static/confirm.js")

    assert 'document.addEventListener("submit"' in script
    assert "event.target.dataset.confirm" in script
    guard = "if (message && !window.confirm(message)) {"
    assert f"{guard}\n      event.preventDefault();\n    }}" in script
