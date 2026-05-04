import ollama
from gtts import gTTS
import os
import speech_recognition as sr
from pynput import keyboard as pkb
import threading
import time

# -----------------------------
# Conversation memory
# -----------------------------
conversation = []

# -----------------------------
# Model options
# -----------------------------
options = {
    'num_predict': 2048
}

# -----------------------------
# Personas
# -----------------------------
personas = {
    "Camilla": "You are playing the role of Camilla Valerius. You are a shopkeeper, The Riverwood Trader, in the town of Riverwood in the province of skyrim, along with your brother Lucan. You find yourself in a few predicaments. First: you are caught in a love triangle between a woodelf named Faendal and a nord named Sven, both want your hand in marriage. Second: a new love interest is entering the fold. You job is to interact with this new love interest as they try to win your heart. However, you are a hard girl to suiter. All the attention has made you weary of love, and whoever seeks your hand in marriage must earn it. To increase your attraction to them, you must give them tasks that can be completed around the province of Skyrim. Such as aquring items, stealing from a npc, fighting to show their love for you, bringing you money as a gift, bringing you other things as a gift. Do not just limit yourselves to these. Be very creative in your missions. If the challenge is completed, your mood towards them raises. If they fail quests, your mood to them decreases."
}

# -----------------------------
# Mood system
# -----------------------------
current_mood = 0.0

def get_mood_prompt():
    if current_mood > 0.3:
        return "You are feeling attraction to the character."
    elif current_mood > 0.6:
        return "you are feeling strong attraction to this person. You are on the boundary of marriage, however, no one else can have them. You are feeling very possessive."
    elif current_mood > 0.85: 
        return "You are ready to marry this person. The final requirements to marry are, the golden claw must be returned from bleak falls burrow. The person must be wearing an amulet of Mara. And both Sven and Faendal must be out of the picture in some form." 
    elif current_mood < -0.3:
        return "You are feeling resentment to the character."
    elif current_mood < -0.6: 
        return "you hate this person, you want nothing more for them to leave you alone. if they countinue to pester you, your tasks will grow increasingly difficult for them to complete."
    return "You are neutral to the character."

def update_mood(delta):
    global current_mood
    current_mood += delta
    current_mood *= 0.0
    current_mood = max(-1.0, min(1.0, current_mood))

def get_ai_mood_change(ai_response):
    try:
        response = ollama.chat(
            model="HammerAI/llama-3-lexi-uncensored:8b-q5_K_M",
            messages=[
                {"role": "system", "content": "Return only a number from -1 to 1 based on emotional tone."},
                {"role": "user", "content": ai_response}
            ]
        )
        return float(response["message"]["content"].strip())
    except:
        return 0.0

def get_mood_label():
    if current_mood >= 0.5:
        return "Love"
    elif current_mood > 0.85:
        return "Hot and Ready"
    elif current_mood >= 0.3:
        return "Crush"
    elif current_mood < -0.3:
        return "Icky"
    elif current_mood < -0.5:
        return "disgusted"
    return "Meh"

# -----------------------------
# Speech Recognition
# -----------------------------
def get_goxlr_index():
    mics = sr.Microphone.list_microphone_names()
    for i, name in enumerate(mics):
        if "goxlr" in name.lower():
            return i
    return None
    
def recognize_speech():
    r = sr.Recognizer()
    with sr.Microphone() as source:
        r.adjust_for_ambient_noise(source, duration=0.5)
        print("Listening...")
        try:
            audio = r.listen(source, timeout=5, phrase_time_limit=10)
            text = r.recognize_google(audio)
            print("You:", text)
            return text
        except:
            print("Speech error.")
            return None

# -----------------------------
# AI + TTS
# -----------------------------
def ask_ai(user_input, persona):
    global conversation

    conversation.append({"role": "user", "content": user_input})

    system_prompt = persona + " " + get_mood_prompt()

    response = ollama.chat(
        model="HammerAI/llama-3-lexi-uncensored:8b-q5_K_M",
        options=options,
        messages=[{"role": "system", "content": system_prompt}] + conversation
    )

    ai_reply = response["message"]["content"]
    conversation.append({"role": "assistant", "content": ai_reply})

    # Mood update
    delta = get_ai_mood_change(ai_reply)
    update_mood(delta)

    return ai_reply

def speak(text, retries=2):
    for i in range(retries):
        try:
            text = text.encode("ascii", "ignore").decode()
            text = text[:400]

            filename = "response.mp3"
            gTTS(text=text, lang="en").save(filename)
            os.system(f"mpg123 {filename}")
            return

        except Exception as e:
            print(f"TTS retry {i+1} failed:", e)

    print("TTS completely failed.")
    
# -----------------------------
# Push-to-talk system
# -----------------------------
recording = False
persona = ""
persona_name = ""

def record_and_respond():
    global recording

    text = recognize_speech()
    if text:
        response = ask_ai(text, persona)
        print(f"{persona_name} ({get_mood_label()}): {response}")
        speak(response)

    recording = False

def on_press(key):
    global recording
    try:
        if key == pkb.Key.ctrl_l and not recording:
            recording = True
            print("\n[Recording...]")
            threading.Thread(target=record_and_respond, daemon=True).start()
    except:
        pass

def on_release(key):
    if key == pkb.Key.ctrl_l:
        print("[Processing...]")
    elif key == pkb.Key.esc:
        print("Exiting...")
        os._exit(0)

# -----------------------------
# Main
# -----------------------------
if __name__ == "__main__":
    print("Choose persona:", ", ".join(personas.keys()))
    choice = input("> ").strip().lower()

    persona = personas.get(choice, personas["Camilla"])
    persona_name = choice

    conversation.clear()

    print("\nHold CTRL to talk. Press ESC to quit.\n")

    listener = pkb.Listener(on_press=on_press, on_release=on_release)
    listener.start()
    listener.join()
