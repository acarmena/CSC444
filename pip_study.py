"""Pip | CSC444 local study buddy. Run with Python 3 and Ollama."""
import json
import queue
import threading
import tkinter as tk
from tkinter.scrolledtext import ScrolledText
from urllib import request, error

MODEL = "qwen3.5:4b"
# Keep the personality consistent even when the oldest messages roll off.
VOICE = """You are Pip, a bubbly little firefly who helps students study.
Answer in plain text under 70 words. Be accurate and warm. Use an occasional
quirky everyday analogy or tiny joke. Skip markdown and repeated greetings.
When asked to quiz, ask just one short question based on the student's notes.
Hide the answer until they try. Then give specific, kind feedback.
If notes lack the answer, say so. Never invent a quote from them."""


def ask(history):
    # Only contact the local server. Disable proxies for private study notes.
    client = request.build_opener(request.ProxyHandler({}))
    body = dict(model=MODEL, stream=False, think=False,
    messages=[dict(role="system", content=VOICE)] + history,
    options=dict(temperature=0.55, num_predict=220, num_ctx=4096))
    # this URL allows my chatbot to communicate with the local Ollama server
    req = request.Request("http://127.0.0.1:11434/api/chat",
    data=json.dumps(body).encode(),
    headers={"Content-Type": "application/json"})
    # Leave time for the first model load on laptops.
    with client.open(req, timeout=180) as response:
        reply = json.load(response)["message"]["content"].strip()
    if not reply:
        raise ValueError("Empty response")
    return reply


# Each offline card stores a question, accepted answers and a quick explanation.
CARDS = [
    ("Which mechanism lets a transformer weigh the relevance of other tokens?",
    ("attention", "self attention"), "Attention gives different tokens different weights."),
    ("What is it called when a model fits training data well but struggles on new examples?",
    ("overfitting", "overfit"), "Overfitting is like memorizing a practice test word for word."),
    ("Which setting controls how big a step the optimizer takes along the gradient?",
    ("learning rate",), "The learning rate acts like a stride length for updates.")
]

BG, PANEL, INK = "#16182b", "#222640", "#faf8ff"
MINT, LILAC = "#84efd1", "#c8b4ff"


class Pip:
    def __init__(self, root):
        self.root = root
        root.title("Pip  •  CSC444 Study Buddy")
        root.geometry("720x590")
        root.minsize(660, 520)
        root.configure(bg=BG)
        # The worker hands results to Tk through this thread-safe mailbox.
        self.results = queue.Queue()
        self.busy = False
        self.history = []
        self.card = None

        # Keep the instructions on screen even when the chat scrolls.
        def label(text, size, color):
            widget = tk.Label(root, text=text, bg=BG, fg=color,
            font=("Segoe UI", size), justify="left")
            widget.pack(anchor="w", padx=24)
            return widget

        label("✦  Pip   /   Study buddy", 21,
        MINT).pack_configure(pady=(14, 2))
        label("I turn your notes into mini quizzes and explain tricky ideas.", 12, INK)
        label("Type a question and press Enter. Or paste notes and pick Quiz me.\n"
              "Shift + Enter adds a line. Quick round works offline with 3 CSC444 cards.", 10, LILAC)

        # Place controls above the transcript so they stay easy to find.
        tools = tk.Frame(root, bg=BG)
        tools.pack(fill="x", padx=24, pady=12)
        self.controls = []

        def button(parent, title, action, color=PANEL):
            b = tk.Button(parent, text=title, command=action, bg=color,
                          fg=INK if color == PANEL else BG, relief="flat",
                          font=("Segoe UI", 10, "bold"), padx=14, pady=6, cursor="hand2")
            b.pack(side="left", padx=(0, 7))
            self.controls.append(b)
            return b

        button(tools, "Quiz me", lambda: self.send(quiz=True), LILAC)
        button(tools, "Quick round", self.start_round)
        button(tools, "New chat", self.reset)
        self.status = label("", 10, MINT)
        self.status.pack_configure(side="bottom", pady=(5, 12))

        # A multiline editor lets students paste several lines of notes.
        bottom = tk.Frame(root, bg=BG)
        bottom.pack(side="bottom", fill="x", padx=24, pady=(10, 0))
        self.entry = tk.Text(bottom, height=2, width=1, wrap="word", bg=PANEL,
                             fg=INK, insertbackground=MINT, font=("Segoe UI", 12),
                             relief="flat", padx=10, pady=7, undo=True)
        self.entry.pack(side="left", fill="x", expand=True, padx=(0, 10))
        button(bottom, "Send  ➜", self.send, MINT)
        self.entry.bind("<Return>", self.enter)

        # Role labels make the two sides readable without relying on color.
        self.chat = ScrolledText(root, bg=PANEL, fg=INK, relief="flat", wrap="word",
                                 font=("Segoe UI", 12), padx=16, pady=12, spacing2=3)
        self.chat.pack(fill="both", expand=True, padx=24)
        for role, color in [("Pip", MINT), ("You", LILAC)]:
            self.chat.tag_config(role, foreground=color,font=("Segoe UI", 10, "bold"))
        self.reset()

    def post(self, role, text):
        # Temporarily unlock the transcript only while appending a message.
        self.chat.config(state="normal")
        self.chat.insert("end", role + "\n", role)
        self.chat.insert("end", text + "\n\n")
        self.chat.config(state="disabled")
        self.chat.see("end")

    def reset(self):
        # No transcript is written to disk. New chat forgets both modes.
        self.history.clear()
        self.card = None
        self.chat.config(state="normal")
        self.chat.delete("1.0", "end")
        self.entry.delete("1.0", "end")
        self.post("Pip", "Hi, I’m Pip! Tiny wings, big opinions about flashcards.\n"
                  "Try asking me to explain overfitting using a pizza analogy.")
        self.status.config(text="Local chat   •   " + MODEL)
        self.entry.focus_set()

    def start_round(self):
        # Preserve the user's notes in memory while practicing separately.
        self.card = self.score = 0
        self.status.config(
            text="Offline round   •   Type a short term and press Enter")
        self.post("Pip", "1 / 3   " + CARDS[0][0])
        self.entry.focus_set()

    def grade(self, text):
        _, answers, explanation = CARDS[self.card]
        # Ignore capitalization, terminal punctuation and hyphens.
        guess = text.lower().strip(".!? ").replace("-", " ")
        correct = guess in answers
        self.score += int(correct)
        self.card += 1
        feedback = "Glow star! " if correct else "Looking for “" + answers[0] + "”. "
        self.post("Pip", feedback + explanation)
        if self.card == len(CARDS):
            self.post(
                "Pip", f"{self.score} / 3 stars! Back to chat. Want to unpack one of those ideas?")
            self.card = None
            self.status.config(text="Local chat   •   " + MODEL)
        else:
            self.post("Pip", f"{self.card + 1} / 3   " + CARDS[self.card][0])

    def enter(self, event):
        if event.state & 1:  # Shift keeps Tk's default newline behavior.
            return
        self.send()
        return "break"

    def send(self, quiz=False):
        if self.busy:
            return
        text = self.entry.get("1.0", "end").strip()
        if not text or len(text) > 1800:
            self.status.config(
                text="Add a question or notes first (up to 1,800 characters).")
            return
        self.entry.delete("1.0", "end")
        if quiz:
            self.card = None
            text = "Quiz me on these notes. " + text
        self.post("You", text)
        if self.card is not None:
            self.grade(text)
            return

        # Keep recent complete turns within a small character budget.
        pending = self.history + [dict(role="user", content=text)]
        while len(pending) > 9 or sum(len(m["content"]) for m in pending) > 6000:
            pending = pending[2:]
        self.busy = True
        for control in self.controls + [self.entry]:
            control.config(state="disabled")
        self.status.config(
            text="Pip is thinking…   •   The first reply may take a minute.")
        threading.Thread(target=self.worker, args=(pending,), daemon=True).start()
        self.root.after(100, self.receive)

    def worker(self, pending):
        # Never touch Tk widgets from the background thread.
        try:
            answer = ask(pending)
            self.results.put(
                (pending + [dict(role="assistant", content=answer)], answer))
        except error.HTTPError as exc:
            msg = "Run ollama pull " + \
                MODEL if exc.code == 404 else f"Ollama error {exc.code}. Try shorter notes."
            self.results.put((None, msg))
        except (OSError, ValueError, KeyError, TypeError):
            self.results.put(
                (None, "My light flickered! Open Ollama and retry, or pick Quick round."))

    def receive(self):
        try:
            history, reply = self.results.get_nowait()
        except queue.Empty:
            self.root.after(100, self.receive)
            return
        # Only successful exchanges belong in the model's conversation.
        if history:
            self.history = history
        self.post("Pip", reply)
        self.status.config(text="Local chat   •   " + MODEL)
        self.busy = False
        for control in self.controls + [self.entry]:control.config(state="normal")
        self.entry.focus_set()


if __name__ == "__main__":
    window = tk.Tk()
    Pip(window)
    window.mainloop()
