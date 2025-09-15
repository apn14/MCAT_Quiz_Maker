import json
import re
import html
import tkinter as tk
from tkinter import filedialog, messagebox, scrolledtext

QUESTION_PATTERN = re.compile(r'^\s*(\d+)\.\s*(.*)')
OPTION_PATTERN = re.compile(r'^\s*([A-H])\.\s*(.*)')
ANSWER_PATTERN = re.compile(r'^\s*(\d+)\.\s*([A-H])\s*$')


def parse_quiz_text(raw_text: str):
    """Parse pasted MCQ text into structured quiz data."""
    if not raw_text or not raw_text.strip():
        raise ValueError("Input is empty. Paste the quiz text before converting.")

    lines = [line.rstrip() for line in raw_text.splitlines()]

    answer_key_index = None
    for idx, line in enumerate(lines):
        if line.strip().lower() == "answer key":
            answer_key_index = idx
            break
    if answer_key_index is None:
        raise ValueError("Could not find an 'Answer Key' section in the pasted text.")

    question_lines = lines[:answer_key_index]
    answer_lines = lines[answer_key_index + 1 :]

    questions = []
    current_number = None
    question_parts = []
    options = []

    def finalize_current():
        nonlocal current_number, question_parts, options
        if current_number is None:
            return
        if not options:
            raise ValueError(f"Question {current_number} is missing answer choices.")
        question_text = " ".join(part.strip() for part in question_parts if part.strip()).strip()
        option_map = {letter: text for letter, text in options}
        ordered_options = [f"{letter}. {text}" for letter, text in options]
        questions.append(
            {
                "number": current_number,
                "text": question_text,
                "options": ordered_options,
                "option_map": option_map,
            }
        )
        current_number = None
        question_parts = []
        options = []

    for line in question_lines:
        stripped = line.strip()
        if not stripped:
            continue
        question_match = QUESTION_PATTERN.match(line)
        if question_match:
            finalize_current()
            current_number = int(question_match.group(1))
            first_segment = question_match.group(2).strip()
            question_parts = [first_segment] if first_segment else []
            options = []
            continue
        if current_number is None:
            continue
        option_match = OPTION_PATTERN.match(line)
        if option_match:
            letter = option_match.group(1)
            text = option_match.group(2).strip()
            options.append((letter, text))
            continue
        if options:
            prior_letter, prior_text = options[-1]
            joiner = " " if prior_text else ""
            options[-1] = (prior_letter, f"{prior_text}{joiner}{stripped}")
        else:
            question_parts.append(stripped)

    finalize_current()

    if not questions:
        raise ValueError("No questions were found before the answer key.")

    answers = {}
    for line in answer_lines:
        stripped = line.strip()
        if not stripped:
            continue
        match = ANSWER_PATTERN.match(stripped)
        if not match:
            raise ValueError(f"Could not parse answer key line: '{line}'")
        number = int(match.group(1))
        letter = match.group(2)
        answers[number] = letter

    quiz_data = []
    for question in questions:
        number = question["number"]
        if number not in answers:
            raise ValueError(f"No answer found for question {number} in the answer key.")
        answer_letter = answers[number]
        if answer_letter not in question["option_map"]:
            raise ValueError(
                f"Answer '{answer_letter}' for question {number} does not match any option."
            )
        quiz_data.append(
            {
                "q": question["text"],
                "options": question["options"],
                "answer": answer_letter,
            }
        )

    return quiz_data


def build_quiz_html(title: str, quiz_data):
    data_json = json.dumps(quiz_data, indent=2)
    display_title = title.strip() or "Quiz"
    escaped_title = html.escape(display_title)
    title_json = json.dumps(display_title)
    return f"""<!DOCTYPE html>
<html lang=\"en\">
<head>
  <meta charset=\"UTF-8\">
  <title>{escaped_title}</title>
  <style>
    body {{ font-family: Arial, sans-serif; margin: 20px; background: #f3f6fa; }}
    .quiz-container {{ max-width: 760px; margin: auto; background: #fff; padding: 24px; border-radius: 10px; box-shadow: 0 4px 24px rgba(0, 0, 0, 0.1); }}
    h1 {{ text-align: center; margin-bottom: 16px; color: #1e4c7a; }}
    h2 {{ margin-bottom: 12px; color: #123452; }}
    .options label {{ display: block; margin: 8px 0; padding: 8px; border-radius: 6px; border: 1px solid transparent; transition: background 0.2s, border 0.2s; }}
    .options label:hover {{ background: #eef4fb; border: 1px solid #cfe0f5; }}
    button {{ margin-top: 18px; padding: 10px 22px; border: none; border-radius: 6px; background: #1e88e5; color: white; font-size: 16px; cursor: pointer; }}
    button:disabled {{ background: #aac8eb; cursor: default; }}
    .feedback {{ margin-top: 12px; font-weight: bold; min-height: 24px; }}
    .hidden {{ display: none; }}
  </style>
</head>
<body>
  <div class=\"quiz-container\">
    <h1 id=\"quiz-title\"></h1>
    <h2 id=\"question\"></h2>
    <div class=\"options\" id=\"options\"></div>
    <button id=\"submit\">Submit</button>
    <div class=\"feedback\" id=\"feedback\"></div>
    <button id=\"next\" class=\"hidden\">Next</button>
    <h3 id=\"score\" class=\"hidden\"></h3>
  </div>

  <script>
    const quizTitle = {title_json};
    const quizData = {data_json};

    document.getElementById('quiz-title').textContent = quizTitle;

    let currentQ = 0;
    let score = 0;

    const questionEl = document.getElementById('question');
    const optionsEl = document.getElementById('options');
    const submitBtn = document.getElementById('submit');
    const feedbackEl = document.getElementById('feedback');
    const nextBtn = document.getElementById('next');
    const scoreEl = document.getElementById('score');

    function loadQuestion() {{
      const q = quizData[currentQ];
      questionEl.textContent = `${{currentQ + 1}}. ${{q.q}}`;
      optionsEl.innerHTML = '';
      q.options.forEach(optionText => {{
        const label = document.createElement('label');
        const value = optionText.split('.')[0];
        label.innerHTML = `<input type=\"radio\" name=\"answer\" value=\"${{value}}\"> ${{optionText}}`;
        optionsEl.appendChild(label);
      }});
      feedbackEl.textContent = '';
      submitBtn.disabled = false;
      submitBtn.classList.remove('hidden');
      nextBtn.classList.add('hidden');
    }}

    submitBtn.addEventListener('click', () => {{
      const selected = document.querySelector("input[name='answer']:checked");
      if (!selected) {{
        alert('Please select an option.');
        return;
      }}
      submitBtn.disabled = true;
      const correct = quizData[currentQ].answer;
      if (selected.value === correct) {{
        feedbackEl.textContent = 'Correct!';
        feedbackEl.style.color = '#1b5e20';
        score += 1;
      }} else {{
        feedbackEl.textContent = `Incorrect. Correct answer: ${{correct}}`;
        feedbackEl.style.color = '#b71c1c';
      }}
      nextBtn.classList.remove('hidden');
    }});

    nextBtn.addEventListener('click', () => {{
      currentQ += 1;
      if (currentQ < quizData.length) {{
        loadQuestion();
      }} else {{
        questionEl.textContent = 'Quiz Finished!';
        optionsEl.innerHTML = '';
        feedbackEl.textContent = '';
        submitBtn.classList.add('hidden');
        nextBtn.classList.add('hidden');
        scoreEl.classList.remove('hidden');
        scoreEl.textContent = `Your Score: ${{score}} / ${{quizData.length}}`;
      }}
    }});

    loadQuestion();
  </script>
</body>
</html>
"""


class QuizBuilderApp:
    def __init__(self):
        self.root = tk.Tk()
        self.root.title("Quiz HTML Generator")
        self.root.geometry("800x700")

        title_frame = tk.Frame(self.root)
        title_frame.pack(fill=tk.X, padx=10, pady=10)

        tk.Label(title_frame, text="Quiz Title:").pack(side=tk.LEFT)
        self.title_var = tk.StringVar(value="Biology Quiz")
        tk.Entry(title_frame, textvariable=self.title_var, width=40).pack(side=tk.LEFT, padx=8)

        instructions = (
            "Paste the multiple choice questions followed by an Answer Key (e.g., '1. A').\n"
            "Click 'Generate Quiz' to save a playable HTML file."
        )
        tk.Label(self.root, text=instructions, justify=tk.LEFT, fg="#1e4c7a").pack(anchor="w", padx=12)

        self.text_input = scrolledtext.ScrolledText(self.root, wrap=tk.WORD, font=("Segoe UI", 11))
        self.text_input.pack(fill=tk.BOTH, expand=True, padx=12, pady=8)

        button_frame = tk.Frame(self.root)
        button_frame.pack(fill=tk.X, padx=12, pady=10)

        tk.Button(button_frame, text="Generate Quiz", command=self.generate_quiz).pack(side=tk.LEFT)
        tk.Button(button_frame, text="Clear", command=self.clear_text).pack(side=tk.LEFT, padx=8)

    def clear_text(self):
        self.text_input.delete("1.0", tk.END)

    def generate_quiz(self):
        raw_text = self.text_input.get("1.0", tk.END)
        try:
            quiz_data = parse_quiz_text(raw_text)
        except ValueError as exc:
            messagebox.showerror("Parsing Error", str(exc))
            return

        file_path = filedialog.asksaveasfilename(
            defaultextension=".html",
            filetypes=[("HTML Files", "*.html"), ("All Files", "*.*")],
            initialfile="quiz.html",
            title="Save Quiz HTML"
        )
        if not file_path:
            return

        title = self.title_var.get()
        html_content = build_quiz_html(title, quiz_data)
        try:
            with open(file_path, "w", encoding="utf-8") as f:
                f.write(html_content)
        except OSError as exc:
            messagebox.showerror("File Error", f"Could not save file: {exc}")
            return

        messagebox.showinfo("Success", f"Quiz saved to {file_path}")

    def run(self):
        self.root.mainloop()


def main():
    app = QuizBuilderApp()
    app.run()


if __name__ == "__main__":
    main()
