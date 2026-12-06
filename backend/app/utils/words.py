def count_words(text: str) -> int:
    cleaned = (text or "").strip()
    return len(cleaned.split()) if cleaned else 0


def count_chars(text: str) -> int:
    return len((text or "").strip())
