from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from typing import List, Optional
import os
from dotenv import load_dotenv
import requests

load_dotenv()

app = FastAPI(title="Quotation Microservice")

# ------------------ Data Models ------------------
class Client(BaseModel):
    name: str
    contact: str
    lang: Optional[str] = "en"

class Item(BaseModel):
    sku: str
    qty: int
    unit_cost: float
    margin_pct: float

class QuoteRequest(BaseModel):
    client: Client
    currency: str
    items: List[Item]
    delivery_terms: str
    notes: Optional[str] = ""

# ------------------ Helper Functions ------------------
def calculate_totals(items: List[Item]):
    lines = []
    grand_total = 0.0
    for i in items:
        unit_price = i.unit_cost * (1 + i.margin_pct / 100)
        line_total = round(unit_price * i.qty, 2)
        lines.append({
            "sku": i.sku,
            "qty": i.qty,
            "unit_price": round(unit_price, 2),
            "line_total": line_total
        })
        grand_total += line_total
    return lines, round(grand_total, 2)

def generate_email_draft(client_name, total, currency, delivery, notes):
    api_key = os.getenv("OPENAI_API_KEY") or os.getenv("GROQ_API_KEY")
    model = os.getenv("MODEL_NAME", "gpt-4o-mini")
    if not api_key:
        # Mock LLM response
        return {
            "en": f"Dear {client_name},\nThank you for your inquiry. Total quotation: {currency} {total}.",
            "ar": f"عميلنا العزيز {client_name}، نشكركم على استفساركم. المجموع الإجمالي: {currency} {total}."
        }

    # Choose API base
    if "GROQ_API_KEY" in os.environ:
        url = "https://api.groq.com/openai/v1/chat/completions"
        headers = {"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"}
        body = {
            "model": model,
            "messages": [
                {"role": "system", "content": "You are a bilingual sales assistant."},
                {"role": "user", "content": f"Create a short quotation email in English and Arabic for client {client_name}, total {currency} {total}, delivery {delivery}, notes: {notes}"}
            ]
        }
        r = requests.post(url, headers=headers, json=body)
        text = r.json()["choices"][0]["message"]["content"]
        return {"en": text.split("Arabic:")[0].strip(),
                "ar": text.split("Arabic:")[-1].strip() if "Arabic:" in text else "N/A"}

    else:
        from openai import OpenAI
        client = OpenAI(api_key=api_key)
        chat = client.chat.completions.create(
            model=model,
            messages=[
                {"role": "system", "content": "You are a bilingual sales assistant."},
                {"role": "user", "content": f"Create a short quotation email in English and Arabic for client {client_name}, total {currency} {total}, delivery {delivery}, notes: {notes}"}
            ],
        )
        text = chat.choices[0].message.content
        return {"en": text.split("Arabic:")[0].strip(),
                "ar": text.split("Arabic:")[-1].strip() if "Arabic:" in text else "N/A"}

# ------------------ API Route ------------------
@app.post("/quote")
def create_quote(data: QuoteRequest):
    try:
        lines, grand_total = calculate_totals(data.items)
        email_draft = generate_email_draft(
            data.client.name,
            grand_total,
            data.currency,
            data.delivery_terms,
            data.notes
        )
        return {
            "lines": lines,
            "grand_total": grand_total,
            "currency": data.currency,
            "email_draft": email_draft
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
 