import pytest

from l10n import FormatError, placeholders


@pytest.mark.parametrize(
    "text, expected",
    [
        ("Save", {}),
        ("%@", {1: "@"}),
        ("%@ for %lld times", {1: "@", 2: "lld"}),
        ("%2$lld of %1$@", {1: "@", 2: "lld"}),
        ("%1$@ and %1$@", {1: "@"}),
        ("%lld%%", {1: "lld"}),
        ("100%%", {}),
        ("%.2f", {1: ".2f"}),
        ("%d", {1: "d"}),
    ],
)
def test_reads_placeholders(text, expected):
    assert placeholders(text) == expected


@pytest.mark.parametrize(
    "text",
    [
        "100 %",
        "% done",
        "%1$@ and %@",
        "%1$@ and %1$lld",
    ],
)
def test_rejects_broken_formats(text):
    with pytest.raises(FormatError):
        placeholders(text)
