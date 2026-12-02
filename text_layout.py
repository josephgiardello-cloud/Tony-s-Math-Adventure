"""Word wrapping shared by the game's text renderers."""


def wrap_text(text, measure, max_width):
    if max_width <= 0:
        raise ValueError("Text width must be positive")
    lines = []
    current = ""
    for word in text.split():
        trial = f"{current} {word}".strip()
        if measure(trial) <= max_width:
            current = trial
            continue
        if current:
            lines.append(current)
            current = ""
        while word and measure(word) > max_width:
            end = 1
            while end < len(word) and measure(word[:end + 1]) <= max_width:
                end += 1
            lines.append(word[:end])
            word = word[end:]
        current = word
    if current:
        lines.append(current)
    return lines
