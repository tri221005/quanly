import asyncio
import io
import sys

import winrt.windows.media.ocr as ocr
import winrt.windows.graphics.imaging as imaging
import winrt.windows.storage.streams as streams
import winrt.windows.globalization as globalization

async def extract_text(image_bytes: bytes):
    try:
        # Create an InMemoryRandomAccessStream from bytes
        stream = streams.InMemoryRandomAccessStream()
        writer = streams.DataWriter(stream)
        writer.write_bytes(image_bytes)
        await writer.store_async()
        await writer.flush_async()
        
        # Move to the beginning of the stream
        stream.seek(0)
        
        # Create BitmapDecoder
        decoder = await imaging.BitmapDecoder.create_async(stream)
        software_bitmap = await decoder.get_software_bitmap_async()
        
        # Setup OCR
        lang = globalization.Language("vi-VN")
        if not ocr.OcrEngine.is_language_supported(lang):
            lang = globalization.Language("en-US")
            
        engine = ocr.OcrEngine.try_create_from_language(lang)
        if not engine:
            return "OCR Engine creation failed"
            
        # Recognize text
        result = await engine.recognize_async(software_bitmap)
        
        return result.text
    except Exception as e:
        return f"Error: {e}"

async def main():
    # just create a dummy image to test if the API fails or throws
    from PIL import Image
    img = Image.new('RGB', (100, 30), color = (73, 109, 137))
    from PIL import ImageDraw, ImageFont
    d = ImageDraw.Draw(img)
    d.text((10,10), "Hello World", fill=(255,255,0))
    buf = io.BytesIO()
    img.save(buf, format='PNG')
    
    text = await extract_text(buf.getvalue())
    print("Extracted:", text)

if __name__ == "__main__":
    asyncio.run(main())
