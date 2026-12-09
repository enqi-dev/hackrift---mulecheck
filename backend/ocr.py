"""Read the text out of a screenshot (chat or job ad), so it can be checked like a message.

Needs the Tesseract program installed once:
    Mac:     brew install tesseract
    Windows: https://github.com/UB-Mannheim/tesseract/wiki  (then restart the terminal)
"""
import io
import re


def ocr_available() -> bool:
    try:
        import pytesseract
        pytesseract.get_tesseract_version()
        return True
    except Exception:
        return False


def image_to_text(data: bytes) -> str:
    """bytes of a PNG/JPG -> cleaned text ('' if nothing readable)."""
    import pytesseract
    from PIL import Image, ImageOps

    img = Image.open(io.BytesIO(data)).convert("L")          # greyscale
    if img.width < 1000:                                      # phone screenshots read better larger
        img = img.resize((img.width * 2, img.height * 2))
    # Dark-mode chats: white text on black reads badly, so flip it
    if sum(img.resize((1, 1)).getdata()) < 110:
        img = ImageOps.invert(img)
    text = pytesseract.image_to_string(img, config="--psm 6")
    lines = [re.sub(r"\s+", " ", l).strip() for l in text.splitlines()]
    # drop timestamps / ticks / one-character noise from chat UIs
    lines = [l for l in lines if len(l) > 2 and not re.fullmatch(r"[\d:.\sapmAPM✓/]+", l)]
    return "\n".join(lines)
