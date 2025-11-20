from fastapi import FastAPI, UploadFile, File, Form
from extract_text_from_pdf import extract_pdf_text_from_bytes
from ocr_processing import ocr_pdf_from_bytes
from aadhaar_extractor import extract_aadhaar_details 

app = FastAPI(title="Bank Statement Analyzer")

@app.post("/analyze-bank")
async def analyze_bank_statement(
    file: UploadFile = File(...),
    password: str | None = Form(default=None)
):
    pdf_bytes = await file.read()

    # Step 1 — extract text via pdfminer
    result = extract_pdf_text_from_bytes(pdf_bytes, password)

    extracted_text = result["text"]

    # Step 2 — if no text, try OCR
    if extracted_text.strip() == "":
        ocr_text = ocr_pdf_from_bytes(pdf_bytes)
        extracted_text = ocr_text

    return {
        "filename": file.filename,
        "has_text_layer": extracted_text != "",
        "preview": extracted_text[:500],
        "meta": {
            "encrypted": result["is_encrypted"],
            "needs_password": result["needs_password"],
            "password_valid": result["password_valid"],
            "error": result["error"]
        }
    }


@app.post("/extract-aadhaar")
async def extract_aadhaar(file: UploadFile = File(...)):
    pdf_bytes = await file.read()

    # Step 1: Try pdfminer first
    result = extract_pdf_text_from_bytes(pdf_bytes)
    text = result["text"]

    # Step 2: If no text -> OCR fallback
    if not text.strip():
        text = ocr_pdf_from_bytes(pdf_bytes)

    # Step 3: Extract structured Aadhaar fields
    details = extract_aadhaar_details(text)

    return {
        "filename": file.filename,
        "structured_data": details,
        "raw_text_preview": text[:300]
    }