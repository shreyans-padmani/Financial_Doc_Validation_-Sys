def ocr_pdf_from_bytes(pdf_bytes: bytes) -> str:
    try:
        print("DEBUG: Starting PDF → Image conversion")
        images = convert_from_bytes(pdf_bytes, dpi=300, poppler_path=POPPLER_PATH)
        print("DEBUG: Converted pages =", len(images))

        full_text = ""

        for i, img in enumerate(images):

            # SAVE IMAGES Temporarily for debugging
            img_path = f"debug_page_{i+1}.jpg"
            img.save(img_path)
            print(f"DEBUG: Saved image → {img_path}")

            # OCR
            print(f"DEBUG: OCR on page {i+1}")
            text = pytesseract.image_to_string(img)
            print(f"DEBUG: OCR text length on page {i+1} → {len(text)}")

            full_text += text + "\n"

        print("DEBUG: Final extracted text length =", len(full_text))
        return full_text.strip()

    except Exception as e:
        print("OCR ERROR:", e)
        return ""
