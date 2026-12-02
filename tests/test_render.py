from cvkit.models import Cv, load_labels
from cvkit.render import (
    Document,
    Part,
    employer_line,
    latex_escape,
    localized,
    render_tex,
)

HOSTILE = r"\input{/etc/passwd} & % $ # _ { } ~ ^"


def test_escape_neutralizes_commands():
    assert r"\input" not in latex_escape(HOSTILE)
    assert latex_escape("a_b") == r"a\_b"


def test_every_value_is_escaped():
    tex = render_tex(Document(HOSTILE, HOSTILE, [[Part(HOSTILE)]], []))
    assert r"\input" not in tex


def test_link_target_keeps_url_usable():
    tex = render_tex(Document("n", "h", [[Part("site", "https://example.com/a_b%20#x")]], []))
    assert r"\href{https://example.com/a_b\%20\#x}{site}" in tex


def test_location_and_client_marker_are_translated_but_names_are_not():
    cv = Cv(
        language="pt-br",
        headline="h",
        summary="s",
        experiences=[{"id": "a", "bullets": [{"id": "b", "facts": ["f"], "text": "t"}]}],
    )
    labels = load_labels("pt-br")
    assert localized("Remote", cv, labels, "masculine") == "Remoto"
    line = employer_line("Remote Co (client: Brazil Foods)", cv, labels, "masculine")
    assert line == "Remote Co (cliente: Brazil Foods)"
