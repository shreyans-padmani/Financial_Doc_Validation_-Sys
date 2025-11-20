from pdfminer.high_level import extract_text
import pikepdf
from io import BytesIO

def extract_pdf_text_from_bytes(pdf_bytes: bytes, password: str = None) -> dict:
    """
    Extract text from a PDF from bytes (without saving)
    """
    file_stream = BytesIO(pdf_bytes)

    # 1) Check encryption
    try:
        if password:
            pdf = pikepdf.open(file_stream, password=password)
        else:
            pdf = pikepdf.open(file_stream)
        pdf.close()
    except pikepdf._qpdf.PasswordError:
        return {
            "text": "",
            "is_encrypted": True,
            "needs_password": True,
            "password_valid": False,
            "error": "Incorrect or missing password"
        }
    except Exception as e:
        return {
            "text": "",
            "is_encrypted": True,
            "needs_password": False,
            "password_valid": False,
            "error": str(e)
        }

    # 2) Extract text
    try:
        file_stream.seek(0)
        text = extract_text(file_stream)
        return {
            "text": text.strip(),
            "is_encrypted": False,
            "needs_password": False,
            "password_valid": True,
            "error": None
        }
    except Exception as e:
        return {
            "text": "",
            "is_encrypted": False,
            "needs_password": False,
            "password_valid": True,
            "error": f"Text extraction failed: {str(e)}"
        }
