"""Checks on the produced PDF, using Poppler."""

import re
import unicodedata
from dataclasses import dataclass
from pathlib import Path

from cvkit.models import CvError
from cvkit.render import run_tool


@dataclass(frozen=True)
class PdfFacts:
    pages: int
    text: str
    images: int


def _output(command: list[str]) -> str:
    result = run_tool(command)
    if result.returncode != 0:
        raise CvError(f"{command[0]} failed: {result.stderr.strip()}")
    return result.stdout


def inspect(pdf: Path) -> PdfFacts:
    info = _output(["pdfinfo", str(pdf)])
    match = re.search(r"^Pages:\s+(\d+)", info, re.MULTILINE)
    if not match:
        raise CvError(f"{pdf}: pdfinfo reported no page count")
    text = _output(["pdftotext", "-enc", "UTF-8", str(pdf), "-"])
    listing = _output(["pdfimages", "-list", str(pdf)]).strip().splitlines()
    return PdfFacts(int(match.group(1)), text, max(len(listing) - 2, 0))


def ligatures(text: str) -> list[str]:
    return re.findall("[ﬀ-ﬆ]", text)


def _squash(text: str) -> str:
    return re.sub(r"[\s•]+", "", unicodedata.normalize("NFC", text)).casefold()


def missing_in_order(extracted: str, expected: list[str]) -> list[str]:
    haystack, position, missing = _squash(extracted), 0, []
    for item in expected:
        needle = _squash(item)
        found = haystack.find(needle, position)
        if found < 0:
            missing.append(item)
        else:
            position = found + len(needle)
    return missing
