"""Style plug-ins. Each style module exposes `compose(rng, **options) -> Piece`
and a `DEFAULTS` dict. Register new styles here."""
from . import adventure, fusion, kids, meditation, relaxing, shiva, song

STYLES = {
    "meditation": meditation,
    "song": song,
    "relaxing": relaxing,
    "kids": kids,
    "adventure": adventure,
    "fusion": fusion,
    "shiva": shiva,
}
