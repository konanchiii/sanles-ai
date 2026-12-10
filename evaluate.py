"""Compare both methods on the same frozen synthetic test set."""
import csv
import json
import statistics
import time
from sklearn.metrics import accuracy_score, f1_score
from baseline import ROOT, faq_answer
from chatbot import ai_answer, load_model

def main():
    rows = list(csv.DictReader((ROOT / 'data' / 'intent_questions.csv').open(encoding='utf-8')))
    tests = [r for r in rows if r['split'] == 'test']
    load_model()  # Exclude disk loading from response timing.
    expected = [r['label'] for r in tests]
    labels = sorted(set(expected))
    summary, log = {}, []
    for name, function in [('rules', faq_answer), ('ai', ai_answer)]:
        predictions, times = [], []
        for row in tests:
            start = time.perf_counter()
            result = function(row['text'])
            elapsed = (time.perf_counter() - start) * 1000
            prediction = result['id'] or 'UNKNOWN'
            predictions.append(prediction)
            times.append(elapsed)
            log.append({'method': name, 'question': row['text'], 'expected': row['label'],
                        'actual': prediction, 'correct': prediction == row['label'],
                        'confidence': result.get('confidence', ''), 'response_ms': round(elapsed, 3),
                        'answer': result['answer']})
        known = [i for i, r in enumerate(tests) if r['label'] != 'UNKNOWN']
        unknown = [i for i, r in enumerate(tests) if r['label'] == 'UNKNOWN']
        answered = [i for i, p in enumerate(predictions) if p != 'UNKNOWN']
        summary[name] = {
            'correct': sum(a == b for a, b in zip(expected, predictions)), 'total': len(tests),
            'accuracy': accuracy_score(expected, predictions),
            'macro_f1': f1_score(expected, predictions, labels=labels, average='macro', zero_division=0),
            'known_correct': sum(predictions[i] == expected[i] for i in known), 'known_total': len(known),
            'unknown_rejected': sum(predictions[i] == 'UNKNOWN' for i in unknown), 'unknown_total': len(unknown),
            'answered': len(answered),
            'wrong_answers': sum(predictions[i] != expected[i] for i in answered),
            'mean_response_ms': statistics.mean(times)}
    out = ROOT / 'evidence'
    out.mkdir(exist_ok=True)
    with (out / 'comparison.csv').open('w', encoding='utf-8-sig', newline='') as file:
        writer = csv.DictWriter(file, fieldnames=list(log[0]))
        writer.writeheader()
        writer.writerows(log)
    result = {'dataset': '186 synthetic questions: 120 train, 26 validation, 40 test',
              'limitations': 'Small AI-authored test set, not real customers. Shared author and topic vocabulary may bias results. Timings are one local run, excluding model load. Test data was not fitted or used for thresholds.',
              'metrics': summary}
    (out / 'comparison_summary.json').write_text(json.dumps(result, indent=2), encoding='utf-8')
    print(json.dumps(summary, indent=2))
    print('Saved evidence/comparison.csv and evidence/comparison_summary.json')

if __name__ == '__main__':
    main()
