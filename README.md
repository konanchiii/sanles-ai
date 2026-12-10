# Sanles — simple local showroom

## Start on Mac
Open this folder in VS Code. In Terminal run:

```bash
python3 -m venv .venv
source .venv/bin/activate
python3 -m pip install -r requirements.txt
python3 app.py
```

Open http://127.0.0.1:8000 . Stop with Control+C. On later runs activate the environment and run `python3 app.py`. The first start trains the FAQ model automatically. No API key or paid AI subscription is needed.

## Five application files
- app.py: starts the local server and connects the page to the chatbot.
- chatbot.py: predicts FAQ topics, remembers product filters and returns saved answers/products.
- catalog.py: reads the product data and refreshes the public Sanles catalog every 15 minutes while the app runs.
- train.py: trains the FAQ classifier; run again after editing training questions, then restart the app.
- web/index.html: the whole page: layout, colours, product cards and chat window.

## Data
- data/faqs_mk.json: approved questions and answers. Edit answers here.
- data/intent_questions.csv: synthetic questions with train/validation/test splits.
- data/catalog.json: saved real public product listings, prices and image links.
- data/catalog_meta.json: date and source of the snapshot.
- data/products.json: original small sample; supplies curated measurements and fallback products.

Prices are refreshed from the public website. Manual changes to catalog.json are overwritten by the next successful refresh. Unknown widths are excluded when a width filter is requested. Website photos require internet. Failed refreshes retain the saved prices; they are not guaranteed live prices or stock.

## What is AI?
Character TF-IDF plus Logistic Regression learns FAQ topics from 120 synthetic examples. It retrieves an approved answer; it does not generate new advice. Product filtering, budget calculations, conversation state and safety guards are ordinary programmed rules. The system cannot answer every customer question.

## Course comparison
baseline.py preserves the original rules; evaluate.py compares those rules with the trained FAQ model on the same 40 synthetic held-out questions.

```bash
python3 evaluate.py
```

The checked results were 21/40 for rules and 28/40 for the model. The model answered more known questions correctly, but rejected only 4/10 unknown questions versus 9/10 for rules. These are component results, not the accuracy of the whole shopping assistant. This small AI-assisted dataset is not independent real-customer validation. Raw results are saved under evidence/.

## Demonstration
1. Open the chat and type: Плакари до 8000 денари
2. Follow up: само бел
3. Follow up: до 100 см
4. Select Прашај за овој on a product, then type Цена.
5. Ask Колку чини доставата?
6. Ask Каде е мојата нарачка? to show the limitation and contact option.

## Scope and privacy
Local student prototype, not deployed on sanles.mk. No orders, payments, cart writes, Meta integration or image analysis. Contact opens a contact option; it does not send chat history. Conversation state stays in the open browser tab. No customer dataset is included. Do not enter personal order details. A production installation needs the website company's cooperation and a production hosting/security setup; the included Python server is for local demonstration.

## Provenance
This simplified version reorganises the existing Sanles project with ChatGPT assistance. A small GitHub FAQ example was reviewed for structure (https://github.com/sohaibbuilds/FAQ-Chatbot); no source code was copied from it. Keep an honest AI-use and personal-contribution declaration for the course.

## Verification limits
Training and held-out comparison ran successfully in the development environment. Automated HTTP and workflow checks are supplied separately. The visual interface still needs a browser check on your Mac before presenting.
