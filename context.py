"""Komşu ses bloklarından cümle bağlamını koru."""
import re


def stitch(previous, current, max_overlap=5):
    """Ses üst üste geldiğinde tekrar eden sözcükleri çıkar."""
    a, b = previous.split(), current.split()
    norm = lambda word: re.sub(r"[^\w]", "", word).lower()
    for n in range(min(max_overlap, len(a), len(b)), 1, -1):
        if list(map(norm, a[-n:])) == list(map(norm, b[:n])) and norm(b[0]):
            return " ".join(b[n:])
    return current


INCOMPLETE_ENDINGS = {"a", "an", "the", "to", "of", "for", "in", "on", "at", "with", "and", "or", "that", "because", "if", "when", "from", "is", "are", "was", "were", "into", "as", "by", "will", "can", "would", "should", "need"}


class SentenceContext:
    """Kesilen cümleyi sonraki blokta tamamlayıp yeniden çevir."""
    def __init__(self):
        self.pending = ""
        self.last_end = None

    def update(self, text, hard_cut, start, end):
        contiguous = self.last_end is not None and -0.8 < start - self.last_end < 1.2
        combined = f"{self.pending} {text}".strip() if contiguous else text
        words = combined.split()
        if len(words) > 35:
            combined = text
        ending = re.sub(r"[^\w]", "", combined.split()[-1]).lower() if combined.split() else ""
        incomplete = ending in INCOMPLETE_ENDINGS
        self.pending = (combined.rstrip(".!?") if incomplete else combined) if hard_cut and (
            incomplete or not re.search(r"[.!?][\"']?$", combined)
        ) else ""
        self.last_end = end
        return combined
