"""Style plug-ins. Each style module exposes `compose(rng, **options) -> Piece`
and a `DEFAULTS` dict. Register new styles here."""
from . import kids, meditation, relaxing, song

STYLES = {
    "meditation": meditation,
    "song": song,
    "relaxing": relaxing,
    "kids": kids,
}
