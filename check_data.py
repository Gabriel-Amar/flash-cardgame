import json
with open('quiz_data.js', encoding='utf-8') as f:
    content = f.read()
start = content.index('[')
data = json.loads(content[start:-2])  # strip trailing ;\n
for q in data:
    if q.get('question_images'):
        print("Q", q["question_number"])
        print("  q_imgs:", q["question_images"])
        print("  e_imgs:", q["explanation_images"])
        break
