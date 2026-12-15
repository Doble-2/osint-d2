"""Integration starter; adapt to existing Rich Console construction, do not replace CLI logic.
Use the canonical tokens to generate production themes; values below are sample mappings.
"""
from rich.theme import Theme

DARK = {
    'brand': '#A7DDF5', 'muted': '#92A7B5', 'text': '#EFF6FA',
    'status.running': '#A7DDF5', 'status.success': '#79D6AA',
    'status.warning': '#F1C36F', 'status.error': '#FFA4A4',
    'evidence.observed': '#A7DDF5', 'evidence.candidate': '#F1C36F',
    'evidence.corroborated': '#79D6AA', 'evidence.contradictory': '#FFA4A4',
    'evidence.inferred': '#92A7B5', 'evidence.unknown': '#92A7B5',
}
LIGHT = {
    'brand': '#245B7A', 'muted': '#456071', 'text': '#101820',
    'status.running': '#245B7A', 'status.success': '#166344',
    'status.warning': '#80530C', 'status.error': '#9C303B',
    'evidence.observed': '#245B7A', 'evidence.candidate': '#80530C',
    'evidence.corroborated': '#166344', 'evidence.contradictory': '#9C303B',
    'evidence.inferred': '#456071', 'evidence.unknown': '#456071',
}

def make_theme(light: bool = False) -> Theme:
    """Call only for human-readable output; let Rich handle NO_COLOR/TTY."""
    return Theme(LIGHT if light else DARK)
