# parser_credit_report.py
import re
import json
from pdfminer.high_level import extract_text

# === helper utils ===
def load_pdf_text(path: str) -> str:
    # extract whole PDF text (pdf has text layer)
    return extract_text(path)

def section_between(text: str, start_kw: str, end_kw: str = None):
    # returns text between first occurrence of start_kw and end_kw (if provided)
    s = re.search(re.escape(start_kw), text, re.I)
    if not s:
        return ""
    start = s.end()
    if end_kw:
        e = re.search(re.escape(end_kw), text[start:], re.I)
        if not e:
            return text[start:].strip()
        return text[start:start+e.start()].strip()
    else:
        return text[start:].strip()

def find_all_account_blocks(accounts_text: str):
    # split using occurrences of "Account Info" or "Account Name" as delimiter
    # Keep the delimiter by splitting on positions of "Account Info" then grouping
    parts = re.split(r'(?=Account Info|Account Name)', accounts_text, flags=re.I)
    # filter empty
    return [p.strip() for p in parts if p.strip()]

# parse common key: "Account Name ...", "Account Number ...", etc.
def extract_field(block: str, field_label: str, allow_multiline=False):
    # find field_label followed by content until newline or double newline
    pattern = rf"{re.escape(field_label)}\s*[:]?\s*(.+)"
    m = re.search(pattern, block, flags=re.I)
    if not m:
        return None
    val = m.group(1).strip()
    # if there are additional lines belonging to the same field (like multi-line address),
    # we keep only the first line here to be conservative.
    if not allow_multiline:
        val = val.splitlines()[0].strip()
    return val

def extract_money(value: str):
    if not value:
        return None
    v = re.sub(r'[^\d\.\-]', '', value)
    try:
        return float(v) if v else None
    except:
        return None

# Payment / balance history extraction (simple table parser)
def parse_balance_table(block: str):
    # This tries to find repeated lines like "Jul 2025 $1,672 $0 $0 on 3/11/2024"
    table = []
    for m in re.finditer(r'([A-Za-z]{3,9}\s+\d{4})\s+\$?([\d,]+)\s+\$?([\d,.-]+)?\s+\$?([\d,.-]+)?', block):
        date_str = m.group(1).strip()
        bal = m.group(2).replace(',', '').strip()
        sched = m.group(3).replace(',', '').strip() if m.group(3) else ""
        paid = m.group(4).replace(',', '').strip() if m.group(4) else ""
        table.append({"date": date_str, "balance": extract_money(bal), "scheduled_payment": extract_money(sched) if sched else None, "paid": extract_money(paid) if paid else None})
    return table

# === Personal info parsers ===
def parse_names(section_text: str):
    # names appear as lines; we collect lines until next heading
    lines = [l.strip() for l in section_text.splitlines() if l.strip()]
    # take first chunk of lines (stop if we hit addresses/employers)
    names = []
    for l in lines:
        if re.search(r'address|employers|accounts', l, re.I):
            break
        # filter lines that look like "Name ID" or small capitals
        if re.search(r'Name ID', l, re.I):
            continue
        # uppercase names likely valid
        if len(l) > 2 and re.search(r'[A-Za-z]', l):
            names.append(l)
    return names

def parse_addresses(section_text: str):
    # addresses often are blocks like "PO BOX 165\nGROVE HILL AL, 36451-0165"
    addr_blocks = []
    lines = [l.rstrip() for l in section_text.splitlines()]
    current = []
    for l in lines:
        if not l.strip():
            if current:
                addr_blocks.append(' '.join([x.strip() for x in current if x.strip()]))
                current = []
            continue
        # address id lines contain "Address ID" - break addresses there
        if 'Address ID' in l:
            if current:
                addr_blocks.append(' '.join([x.strip() for x in current if x.strip()]))
                current = []
            continue
        current.append(l)
    if current:
        addr_blocks.append(' '.join([x.strip() for x in current if x.strip()]))
    return addr_blocks

# === Account parser ===
def parse_account_block(block: str):
    acc = {}
    # grab main fields (conservative approach)
    acc['account_name'] = extract_field(block, "Account Name") or extract_field(block, "Account")
    acc['account_number'] = extract_field(block, "Account Number")
    acc['account_type'] = extract_field(block, "Account Type")
    acc['responsibility'] = extract_field(block, "Responsibility")
    acc['date_opened'] = extract_field(block, "Date Opened")
    acc['status'] = extract_field(block, "Status")
    acc['status_updated'] = extract_field(block, "Status Updated")
    acc['balance'] = extract_money(extract_field(block, "Balance"))
    acc['balance_updated'] = extract_field(block, "Balance Updated")
    acc['credit_limit'] = extract_money(extract_field(block, "Credit Limit"))
    acc['highest_balance'] = extract_money(extract_field(block, "Highest Balance"))
    acc['original_balance'] = extract_money(extract_field(block, "Original Balance"))
    acc['on_record_until'] = extract_field(block, "On Record Until")
    acc['payment_history_lines'] = parse_balance_table(block)
    acc['raw_block'] = block.strip()[:5000]  # keep a trimmed raw snippet
    return acc

# === Inquiries parser ===
def parse_inquiries(text_section: str):
    inquiries = []
    # find every "Inquired on <date>" and collect the preceding company name (heuristic)
    lines = [l.strip() for l in text_section.splitlines() if l.strip()]
    for i, line in enumerate(lines):
        m = re.search(r'Inquired on\s*([0-9/]{6,10})', line, re.I)
        if m:
            date = m.group(1).strip()
            # previous non-empty line as company
            company = lines[i-1] if i-1 >= 0 else None
            # find following address block (up to 3 lines)
            addr = ' '.join(lines[i+1:i+4]) if i+1 < len(lines) else None
            inquiries.append({"company": company, "inquired_on": date, "address": addr})
    # fallback: any "Inquired on" patterns in the whole text using regex
    if not inquiries:
        for m in re.finditer(r'([A-Z0-9 &,\./-]{5,100})\s+Inquired on\s*([0-9/]{6,10})', text_section, re.I):
            inquiries.append({"company": m.group(1).strip(), "inquired_on": m.group(2).strip(), "address": None})
    return inquiries

# === Main orchestrator ===
def parse_credit_report(pdf_path: str):
    raw = load_pdf_text(pdf_path)
    result = {
        "report_path": pdf_path,
        "summary": {},
        "personal_info": {},
        "accounts": [],
        "inquiries": [],
        "notes": []
    }

    # -- summary (quick numbers if present)
    msum = re.search(r'(\d+)\s+Accounts\s+(\d+)\s+Public Records\s+(\d+)\s+Hard Inquiries', raw, re.I)
    if msum:
        result['summary']['accounts_count'] = int(msum.group(1))
        result['summary']['public_records'] = int(msum.group(2))
        result['summary']['hard_inquiries'] = int(msum.group(3))
    else:
        # fallback: try other summary patterns
        m2 = re.search(r'(\d+)\s+Accounts', raw, re.I)
        if m2:
            result['summary']['accounts_count'] = int(m2.group(1))

    # Personal info sections
    names_section = section_between(raw, "Names", "Addresses")
    addresses_section = section_between(raw, "Addresses", "Employers")
    employers_section = section_between(raw, "Employers", "Accounts")

    result['personal_info']['names'] = parse_names(names_section)
    result['personal_info']['addresses'] = parse_addresses(addresses_section)
    result['personal_info']['employers'] = [l.strip() for l in employers_section.splitlines() if l.strip()][:10]

    # Year of birth / phones
    yob = re.search(r'Year of Birth\s+(\d{4})', raw, re.I)
    if yob:
        result['personal_info']['year_of_birth'] = int(yob.group(1))
    phones = re.findall(r'\(\d{3}\)\s*\d{3}-\d{4}', raw)
    result['personal_info']['phones'] = list(dict.fromkeys(phones))  # unique

    # Accounts section
    accounts_text = section_between(raw, "Accounts", "Hard Inquiries")
    if not accounts_text:
        # sometimes Accounts continues until "Inquiries" or "Public Records"
        accounts_text = section_between(raw, "Accounts", "Inquiries") or section_between(raw, "Accounts", "Hard Inquiries")
    blocks = find_all_account_blocks(accounts_text)
    parsed_accounts = []
    for b in blocks:
        parsed_accounts.append(parse_account_block(b))
    result['accounts'] = parsed_accounts

    # Inquiries
    inquiries_section = section_between(raw, "Hard Inquiries", "Soft Inquiries")
    if not inquiries_section:
        # try alternate
        inquiries_section = section_between(raw, "Hard Inquiries", "Important Messages")
    result['inquiries'] = parse_inquiries(inquiries_section or "")

    # final notes
    result['notes'].append("Parser is a best-effort extractor; please review raw_block for each account for manual verification.")
    return result

# === small CLI ===
if __name__ == "__main__":
    import sys, os
    if len(sys.argv) < 2:
        print("Usage: python parser_credit_report.py <pdf_path>")
        sys.exit(1)
    path = sys.argv[1]
    if not os.path.exists(path):
        print("File not found:", path)
        sys.exit(1)
    out = parse_credit_report(path)
    # print summary + accounts count
    print(json.dumps(out['summary'], indent=2))
    print("Extracted personal names:", out['personal_info'].get('names')[:5])
    print("Accounts extracted:", len(out['accounts']))
    # write output json to file
    out_file = os.path.splitext(os.path.basename(path))[0] + "_parsed.json"
    with open(out_file, "w", encoding="utf-8") as fh:
        json.dump(out, fh, indent=2, ensure_ascii=False)
    print("Saved parsed JSON to", out_file)
