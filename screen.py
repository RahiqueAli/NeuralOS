"""One-shot OCR. Neither pixels nor the extracted text are written to a file."""

import asyncio
import io


async def recognize(image):
    from winrt.windows.graphics.imaging import BitmapDecoder
    from winrt.windows.media.ocr import OcrEngine
    from winrt.windows.storage.streams import DataWriter, InMemoryRandomAccessStream

    reader = OcrEngine.try_create_from_user_profile_languages()
    if not reader:
        raise ValueError("No Windows OCR language is installed.")
    limit = OcrEngine.max_image_dimension
    image.thumbnail((limit, limit))
    raw = io.BytesIO()
    image.convert("RGB").save(raw, "PNG")
    stream = InMemoryRandomAccessStream()
    writer = DataWriter(stream)
    writer.write_bytes(raw.getvalue())
    await writer.store_async()
    writer.detach_stream()
    stream.seek(0)
    decoder = await BitmapDecoder.create_async(stream)
    bitmap = await decoder.get_software_bitmap_async()
    result = await reader.recognize_async(bitmap)
    return "\n".join(line.text for line in result.lines)[:6000]


def capture():
    from PIL import ImageGrab

    text = asyncio.run(recognize(ImageGrab.grab()))
    if not text.strip():
        raise ValueError("No readable text on the primary screen.")
    return text
