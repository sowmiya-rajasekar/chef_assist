import os
from flask import Flask, request, jsonify, session, render_template
from dotenv import load_dotenv
from google import genai
from google.genai import types

from chatbot_config import SYSTEM_PROMPT

# IMPORTANT: override=True -> .env file key wins over any system-level
# GOOGLE_API_KEY env var (common cause of 401 UNAUTHENTICATED errors).
load_dotenv(override=True)

app = Flask(__name__)
app.secret_key = os.environ.get("FLASK_SECRET_KEY", "chef-assistant-secret-key")

API_KEY = os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY")
MODEL_NAME = "gemini-3.6-flash"

client = genai.Client(api_key=API_KEY, vertexai=False)


@app.route("/")
def index():
    session.setdefault("history", [])
    return render_template("index.html")


@app.route("/chat", methods=["POST"])
def chat():
    data = request.get_json(silent=True) or {}
    user_message = (data.get("message") or "").strip()

    if not user_message:
        return jsonify({"error": "Empty message"}), 400

    history = session.get("history", [])

    # Build contents for Gemini: previous turns + new user turn
    contents = []
    for turn in history:
        contents.append(
            types.Content(role=turn["role"], parts=[types.Part(text=turn["text"])])
        )
    contents.append(types.Content(role="user", parts=[types.Part(text=user_message)]))

    try:
        response = client.models.generate_content(
            model=MODEL_NAME,
            contents=contents,
            config=types.GenerateContentConfig(
                system_instruction=SYSTEM_PROMPT,
                temperature=0.7,
            ),
        )
        bot_reply = response.text or "Sorry, I couldn't cook up a response. Try again?"
    except Exception as e:
        print("Gemini API error:", e)
        return jsonify({"error": "Something went wrong talking to Chef Assistant AI."}), 500

    # Update session history
    history.append({"role": "user", "text": user_message})
    history.append({"role": "model", "text": bot_reply})
    session["history"] = history[-20:]  # keep last 20 turns to limit size

    return jsonify({"reply": bot_reply})


@app.route("/clear", methods=["POST"])
def clear_chat():
    session["history"] = []
    return jsonify({"status": "cleared"})


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    app.run(host="0.0.0.0", port=port, debug=True)
