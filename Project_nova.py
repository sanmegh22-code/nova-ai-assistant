# ================= IMPORTS =================
import speech_recognition as sr
import pyttsx3
import pywhatkit
import wikipedia
import datetime
import tkinter as tk
import threading
import sqlite3
import pyjokes
import os

from sklearn.feature_extraction.text import CountVectorizer
from sklearn.linear_model import LogisticRegression

from openai import OpenAI

# 🔐 Use environment variable instead of hardcoding
client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))
# ================= MEMORY =================
from pathlib import Path

DB_PATH = Path.home() / "assistant_memory.db"
conn = sqlite3.connect(DB_PATH)
cursor = conn.cursor()

cursor.execute("""
CREATE TABLE IF NOT EXISTS memory (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user TEXT,
    assistant TEXT
)
""")
conn.commit()


def save_memory(user, assistant):
    cursor.execute("INSERT INTO memory (user, assistant) VALUES (?, ?)", (user, assistant))
    conn.commit()


def get_last_memory():
    cursor.execute("SELECT user, assistant FROM memory ORDER BY id DESC LIMIT 3")
    return cursor.fetchall()


# ================= ML MODEL =================
training_data = [
    ("play music", "music"),
    ("play song", "music"),
    ("start youtube", "music"),

    ("what time is it", "time"),
    ("tell me time", "time"),

    ("tell me a joke", "joke"),
    ("make me laugh", "joke"),

    ("open notepad", "open"),
    ("open calculator", "open"),
]

texts = [x[0] for x in training_data]
labels = [x[1] for x in training_data]

vectorizer = CountVectorizer()
X = vectorizer.fit_transform(texts)

model = LogisticRegression()
model.fit(X, labels)


def predict_intent(command):
    try:
        return model.predict(vectorizer.transform([command]))[0]
    except:
        return "unknown"


# ================= VOICE =================
engine = pyttsx3.init()

def speak(text):
    output_box.insert(tk.END, f"🤖 {text}\n")
    output_box.see(tk.END)  # auto scroll

    def run():
        engine.say(text)
        engine.runAndWait()

    threading.Thread(target=run).start()


def take_command():
    listener = sr.Recognizer()
    try:
        with sr.Microphone() as source:
            output_box.insert(tk.END, "🎤 Listening...\n")
            output_box.see(tk.END)

            audio = listener.listen(source, timeout=5)
            command = listener.recognize_google(audio).lower()

            output_box.insert(tk.END, f"👤 {command}\n")
            output_box.see(tk.END)

            return command

    except Exception as e:
        output_box.insert(tk.END, "❌ Could not hear properly\n")
        output_box.see(tk.END)
        return ""


# ================= GPT =================
def ask_gpt(prompt):
    try:
        memory = get_last_memory()
        context = "\n".join([f"User: {u}\nAssistant: {a}" for u, a in memory])

        response = client.chat.completions.create(
            model="gpt-4o-mini",
            messages=[
                {"role": "system", "content": "You are a smart voice assistant."},
                {"role": "user", "content": context + "\nUser: " + prompt}
            ]
        )

        return response.choices[0].message.content

    except Exception as e:
        return "AI connection failed"


# ================= COMMAND =================
def handle_command(command):
    intent = predict_intent(command)

    if intent == "music":
        speak("Playing on YouTube")
        pywhatkit.playonyt(command)

    elif intent == "time":
        speak(datetime.datetime.now().strftime("%H:%M"))

    elif intent == "joke":
        speak(pyjokes.get_joke())

    elif intent == "open":
        if "notepad" in command:
            os.system("notepad")
        elif "calculator" in command:
            os.system("calc")

    else:
        reply = ask_gpt(command)
        speak(reply)
        save_memory(command, reply)


# ================= LOOP =================
listening = False

def start_listening():
    global listening
    listening = True
    speak("Assistant activated")

    def loop():
        while listening:
            cmd = take_command()
            if cmd:
                handle_command(cmd)

    threading.Thread(target=loop, daemon=True).start()


def stop_listening():
    global listening
    listening = False
    speak("Assistant stopped")


# ================= UI =================
root = tk.Tk()
root.title("JARVIS")
root.geometry("600x450")
root.configure(bg="black")

output_box = tk.Text(root, bg="black", fg="#00ff88", font=("Consolas", 10))
output_box.pack(fill=tk.BOTH, expand=True)

btn_frame = tk.Frame(root, bg="black")
btn_frame.pack()

tk.Button(btn_frame, text="▶ Start", command=start_listening, bg="#00ff88").pack(side=tk.LEFT, padx=10)
tk.Button(btn_frame, text="⏹ Stop", command=stop_listening, bg="red").pack(side=tk.LEFT, padx=10)

root.mainloop()