"""Bound the existing HTML card by parsed text, preserving whole semantic blocks."""

from html.parser import HTMLParser

# Telegram sendMessage protocol bound (after entity parsing), not raw HTML bytes.
TELEGRAM_TEXT_LIMIT = 4096


class _TextLength(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.length = 0

    def handle_data(self, data: str) -> None:
        self.length += len(data)


def compose_card(parts: list[str]) -> list[str] | None:
    """Keep fitting cards intact; split only between complete formatter blocks.

    None means a single block cannot fit: the caller sends the complete card as
    a document with its existing actions instead. Never cut tags/entities or
    silently omit data. The normal card keeps one keyboard on its final message.
    """
    messages: list[str] = []
    current = ""
    length = 0
    for part in parts:
        counter = _TextLength()
        counter.feed(part)
        counter.close()
        if counter.length > TELEGRAM_TEXT_LIMIT:
            return None
        combined = length + (2 if current else 0) + counter.length
        if current and combined > TELEGRAM_TEXT_LIMIT:
            messages.append(current)
            current, length = part, counter.length
        else:
            current = current + "\n\n" + part if current else part
            length = combined
    if current:
        messages.append(current)
    return messages
