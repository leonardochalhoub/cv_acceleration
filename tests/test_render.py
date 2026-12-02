from cvkit.render import Document, Part, latex_escape, render_tex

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
