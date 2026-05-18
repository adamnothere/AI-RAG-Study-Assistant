# pdf_utils.py

import pdfplumber
import easyocr
from pdf2image import convert_from_bytes
import numpy as np
import re


def extract_text_from_pdf(uploaded_pdf):
    try:
        with pdfplumber.open(uploaded_pdf) as pdf:
            text = ""
            for page in pdf.pages:
                page_text = page.extract_text()
                if page_text:
                    text += page_text + "\n"
        if text.strip() == "":
            
            text = extract_text_with_ocr(uploaded_pdf)
        return text
    except Exception as e:
        print(f"PDF extraction error: {e}")
        return ""

def extract_text_with_ocr(uploaded_pdf):
    reader = easyocr.Reader(['en'])

    uploaded_pdf.seek(0)

    images = convert_from_bytes(uploaded_pdf.read())

    extracted_text = ""
    for img in images:
        img_array = np.array(img)  
        results = reader.readtext(img_array, detail=0)
        extracted_text += "\n".join(results) + "\n"

    print(extracted_text)
    return extracted_text

def clean_pdf_text(text):
    text = text.lower()  
    text = re.sub(r'\s+', ' ', text)  
    text = re.sub(r'[^\x00-\x7F]+', ' ', text)  
    text = text.strip()  
    return text

def process_pdf_for_chatbot(uploaded_file):
    extracted = extract_text_from_pdf(uploaded_file)  
    cleaned = clean_pdf_text(extracted)
    return cleaned
