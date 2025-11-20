import re

def clean_text(text: str) -> str:
    text = text.replace("\f", " ")
    text = re.sub(r"\s+", " ", text)
    return text.strip()


def extract_aadhaar_details(text: str) -> dict:
    text = clean_text(text)

    # ------------------------------------
    # Aadhaar Number
    # ------------------------------------
    aadhaar = None
    num_match = re.search(r"\b(\d{4}\s?\d{4}\s?\d{4})\b", text)
    if num_match:
        aadhaar = num_match.group(1).replace(" ", "")

    # ------------------------------------
    # Name Extraction
    # Aadhaar Formatting:
    # Government of India
    # <NAME>
    # DOB...
    # ------------------------------------
    name = None
    name_match = re.search(r"Government of India (.*?) (DOB|YoB|YOB|YoH|Y0B|YOH)", text, re.I)
    if name_match:
        name = name_match.group(1).strip()

    # ------------------------------------
    # DOB Extraction
    # ------------------------------------
    dob = None
    dob_match = re.search(r"(DOB|YoB|YOB|DoB|D0B)[:\s]*([0-9]{2}/[0-9]{2}/[0-9]{4})", text, re.I)
    if dob_match:
        dob = dob_match.group(2)

    # ------------------------------------
    # Gender
    # ------------------------------------
    gender = None
    gender_match = re.search(r"\b(MALE|FEMALE|TRANSGENDER)\b", text, re.I)
    if gender_match:
        gender = gender_match.group(1).upper()

    # ------------------------------------
    # Address Extraction
    # Capture only between "Address:" and pin code
    # ------------------------------------
    address = None

    # Find the PIN code (last 6-digit number typically)
    pin_match = re.search(r"\b(\d{6})\b", text)
    pincode = pin_match.group(1) if pin_match else None

    if "Address" in text:
        # Try capturing text after "Address:"
        addr_match = re.search(r"Address[:\s]*(.*)", text, re.I)
        if addr_match:
            temp = addr_match.group(1)

            # Stop at PIN code
            if pincode:
                end = temp.find(pincode)
                if end != -1:
                    temp = temp[:end + len(pincode)]

            # Clean trailing junk like "1947", random OCR chars
            temp = re.sub(r"[^\w\s,.-]", " ", temp)
            temp = re.sub(r"\s+", " ", temp)

            address = temp.strip()

    return {
        "aadhaar_number": aadhaar,
        "name": name,
        "dob": dob,
        "gender": gender,
        "address": address,
    }
