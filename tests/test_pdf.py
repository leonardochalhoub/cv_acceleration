import pytest
from conftest import FDE, REPO, SDE, edit

from cvkit.cli import main
from cvkit.models import COMPACT_MARGINS, DEFAULT_MARGINS, CvError, load_bundle
from cvkit.pdfcheck import inspect, ligatures, missing_in_order
from cvkit.render import Block, Document, Part, Section, compile_pdf, render_tex
from cvkit.score import build_pdf


def build(document, directory):
    return inspect(compile_pdf(render_tex(document), directory, "t"))


def test_hostile_and_ligature_text_extracts_literally(tmp_path):
    lines = [
        "Defined efficient office workflows; first offline flow, affluent staff",
        "Chars & % $ # _ { } ~ ^ \\ end",
        "\\input{/etc/passwd} -- --- `` '' << >> !` ?`",
        "[bracket] item * star, 'single' \"double\" a<b>c",
        "Ação, coração, três, façade, ñ",
        "A long sentence about infrastructure and well-known trade-offs " * 6,
    ]
    document = Document(
        "John Doe",
        "Engineer",
        [[Part("john.doe@example.com")]],
        [Section("Summary", [Block(bullets=lines)])],
    )
    pdf = build(document, tmp_path)
    assert missing_in_order(pdf.text, document.strings()) == []
    assert ligatures(pdf.text) == []
    assert pdf.images == 0


def test_missing_phone_leaves_no_stray_separator(root, tmp_path):
    pdf, document = build_pdf(load_bundle(root, FDE), "en", tmp_path)
    text = inspect(pdf).text
    assert [len(line) for line in document.contact] == [2, 1]
    assert "| |" not in text and "None" not in text


@pytest.mark.parametrize("role", [FDE, SDE])
@pytest.mark.parametrize("language", ["en", "pt-br"])
def test_examples_fit_and_extract(root, tmp_path, role, language):
    pdf, document = build_pdf(load_bundle(root, role), language, tmp_path)
    facts = inspect(pdf)
    assert facts.pages <= 2
    assert missing_in_order(facts.text, document.strings()) == []


def test_over_two_pages_fails_build(root, tmp_path, capsys):
    def inflate(data):
        entry = data["experiences"][0]
        base = entry["bullets"][0]
        entry["bullets"] += [dict(base, id=f"extra-{i}") for i in range(90)]

    edit(root / "cv" / FDE / "en.yaml", inflate)
    code = main(["build", "--root", str(root), "--role", FDE, "--out", str(tmp_path)])
    assert code == 1
    assert "limit is 2" in capsys.readouterr().err


@pytest.mark.parametrize(("extra", "compact"), [(0, False), (90, True)])
def test_long_cv_switches_to_compact_margins(root, tmp_path, extra, compact):
    def inflate(data):
        entry = data["experiences"][0]
        base = entry["bullets"][0]
        entry["bullets"] += [dict(base, id=f"extra-{i}") for i in range(extra)]

    edit(root / "cv" / FDE / "en.yaml", inflate)
    pdf, document = build_pdf(load_bundle(root, FDE), "en", tmp_path)
    assert (inspect(pdf).pages > 2) is compact  # 90 extra bullets overflow even compact
    assert document.margins == (COMPACT_MARGINS if compact else DEFAULT_MARGINS)


def test_chosen_margins_are_never_changed(root, tmp_path):
    edit(root / "cv" / FDE / "role.yaml", lambda d: d.update(margins={"side": 2, "vertical": 2}))
    _, document = build_pdf(load_bundle(root, FDE), "en", tmp_path)
    assert (document.margins.side, document.margins.vertical) == (2, 2)


@pytest.mark.parametrize(
    ("role", "language", "margins"),
    [
        (FDE, "en", COMPACT_MARGINS),
        (FDE, "pt-br", COMPACT_MARGINS),
        (SDE, "en", DEFAULT_MARGINS),
        (SDE, "pt-br", DEFAULT_MARGINS),
    ],
)
def test_showcase_example_fits(tmp_path, role, language, margins):
    showcase = REPO / "examples" / "john-doe"
    if not showcase.is_dir():
        pytest.skip("examples/ was removed")
    pdf, document = build_pdf(load_bundle(showcase, role), language, tmp_path)
    assert inspect(pdf).pages <= 2
    assert document.margins == margins
    assert missing_in_order(inspect(pdf).text, document.strings()) == []


def test_character_missing_from_font_is_named(tmp_path):
    with pytest.raises(CvError, match="cannot show.*★"):
        compile_pdf(render_tex(Document("John ★", "h", [], [])), tmp_path, "t")


def test_text_in_margin_fails(tmp_path):
    with pytest.raises(CvError, match="margin"):
        compile_pdf(render_tex(Document("n", "x" * 200, [], [])), tmp_path, "t")


def test_decomposed_accents_still_match():
    assert missing_in_order("Ação".replace("ç", "c\u0327"), ["Ação"]) == []
