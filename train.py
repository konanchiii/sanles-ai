"""Run once after changing the training questions."""
import csv
import hashlib
import json
import platform
from collections import Counter
from datetime import datetime, timezone
import joblib
import sklearn
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from catalog import ROOT, normalise, read_json
from chatbot import predict_topic

DATA = ROOT / 'data' / 'intent_questions.csv'

def main():
    rows = list(csv.DictReader(DATA.open(encoding='utf-8')))
    labels = {r['id'] for r in read_json('faqs_mk.json')}
    seen = set()
    for row in rows:
        if row['split'] not in {'train', 'validation', 'test'}:
            raise ValueError('Unknown split')
        if row['label'] not in labels | {'UNKNOWN'}:
            raise ValueError('Unknown FAQ label')
        key = normalise(row['text'])
        if key in seen:
            raise ValueError('Duplicate question: ' + row['text'])
        seen.add(key)
    train = [r for r in rows if r['split'] == 'train']
    validation = [r for r in rows if r['split'] == 'validation']
    if {r['label'] for r in train} != labels:
        raise ValueError('Training data must cover every FAQ topic')
    # Small letter groups help with spelling variations.
    vectorizer = TfidfVectorizer(analyzer='char_wb', ngram_range=(3, 5), sublinear_tf=True)
    x = vectorizer.fit_transform([normalise(r['text']) for r in train])
    classifier = LogisticRegression(C=8.0, max_iter=1000, random_state=42)
    classifier.fit(x, [r['label'] for r in train])
    bundle = {'vectorizer': vectorizer, 'classifier': classifier, 'threshold': 0.0, 'margin': 0.0}
    best = None
    trials = []
    # Choose cutoffs on validation only, never on test results.
    for threshold in [0.25, 0.35, 0.45, 0.55, 0.65]:
        for margin in [0.05, 0.10, 0.20]:
            bundle.update(threshold=threshold, margin=margin)
            predictions = [predict_topic(bundle, r['text'])[0] for r in validation]
            correct = sum(p == r['label'] for p, r in zip(predictions, validation))
            false_answers = sum(p != 'UNKNOWN' and r['label'] == 'UNKNOWN' for p, r in zip(predictions, validation))
            trials.append({'threshold': threshold, 'margin': margin, 'correct': correct,
                           'false_answers_on_unknown': false_answers})
            rank = (correct, -false_answers, threshold, margin)
            if best is None or rank > best:
                best = rank
    bundle.update(threshold=best[2], margin=best[3])
    (ROOT / 'models').mkdir(exist_ok=True)
    (ROOT / 'evidence').mkdir(exist_ok=True)
    joblib.dump(bundle, ROOT / 'models' / 'intent_model.joblib')
    log = {'created_utc': datetime.now(timezone.utc).isoformat(),
           'python': platform.python_version(), 'sklearn': sklearn.__version__,
           'data_sha256': hashlib.sha256(DATA.read_bytes()).hexdigest(),
           'data_origin': 'Synthetic, AI-assisted examples. No customer messages or personal data.',
           'splits': dict(Counter(r['split'] for r in rows)),
           'training_per_topic': dict(Counter(r['label'] for r in train)),
           'features': 'TF-IDF char_wb 3-5, sublinear_tf=True',
           'classifier': 'LogisticRegression C=8, max_iter=1000, random_state=42',
           'threshold': bundle['threshold'], 'margin': bundle['margin'],
           'validation_correct': best[0], 'validation_total': len(validation), 'trials': trials}
    (ROOT / 'evidence' / 'model_log.json').write_text(json.dumps(log, indent=2, ensure_ascii=False), encoding='utf-8')
    print(f"Trained on {len(train)} questions across {len(labels)} topics.")
    print(f"Validation: {best[0]}/{len(validation)}. Threshold: {best[2]}, margin: {best[3]}.")
    print('Saved models/intent_model.joblib and evidence/model_log.json')
    print('Restart app.py after training.')

if __name__ == '__main__':
    main()
