from flask import Flask, request, jsonify
import requests
from flask_cors import CORS
import re
from openai import OpenAI
import os
from dotenv import load_dotenv



app = Flask(__name__)
CORS(app)
client = OpenAI(api_key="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")



# Replace with your actual YouTube API Key
YOUTUBE_API_KEY = "AIzaSyCWg9_IyHxqw5Ev19bjRk8RE77YvX_3skc"

@app.route("/get_video")
def get_video():
    user_input = request.args.get("topic", "").strip().lower()
    lang_code = request.args.get("lang", "").strip().lower()

    if not user_input:
        return jsonify({"error": "Topic is required"}), 400

    # Map language codes to names for title matching
    lang_map = {
        "te": "telugu",
        "hi": "hindi",
        "en": "english"
    }
    target_lang_name = lang_map.get(lang_code, "")

    # 1️⃣ Search YouTube with the language name in the query
    search_url = "https://www.googleapis.com/youtube/v3/search"
    search_params = {
        "part": "snippet",
        "q": f"{user_input} {target_lang_name}",
        "type": "video",
        "maxResults": 25,
        "key": YOUTUBE_API_KEY
    }

    try:
        search_res = requests.get(search_url, params=search_params).json()
        items = search_res.get("items", [])
    except Exception:
        return jsonify({"error": "Failed to connect to YouTube API"}), 500

    candidates = []

    for item in items:
        vid = item["id"].get("videoId")
        if not vid:
            continue

        title = item["snippet"]["title"].lower()

        # ✅ STRICT REQUIREMENT: Language name must be in the title
        # This prevents English videos from appearing when Telugu is selected
        if lang_code != "en":
            if not re.search(rf"\b{target_lang_name}\b", title):
                continue


        # 2️⃣ Get Video Stats for Ranking
        stats_url = "https://www.googleapis.com/youtube/v3/videos"
        stats_params = {
            "part": "statistics",
            "id": vid,
            "key": YOUTUBE_API_KEY
        }

        stats_res = requests.get(stats_url, params=stats_params).json()
        if not stats_res.get("items"):
            continue

        stats = stats_res["items"][0]["statistics"]
        views = int(stats.get("viewCount", 0))
        likes = int(stats.get("likeCount", 0))

        # 3️⃣ Engagement Score Formula
        # We weigh likes heavily to ensure quality
        score = (likes * 10) + (views / 100)

        candidates.append({
            "video_id": vid,
            "title": item["snippet"]["title"],
            "score": score,
            "stats": {"views": views, "likes": likes}
        })

    if not candidates:
        return jsonify({"error": f"No videos found with '{target_lang_name}' in the title"}), 404

    # 4️⃣ Pick the video with the highest score
    best = max(candidates, key=lambda x: x["score"])

    return jsonify({
        "video_url": f"https://www.youtube.com/watch?v={best['video_id']}",
        "title": best["title"],
        "stats": best["stats"]
    })
@app.route("/ask_ai", methods=["POST"])
def ask_ai():
    data = request.json
    question = data.get("question", "").strip()

    if not question:
        return jsonify({"error": "Question is required"}), 400

    try:
        response = client.responses.create(
            model="gpt-4.1-mini",
            input=(
                "You are an educational AI assistant.\n"
                "Answer briefly using bullet points.\n"
                "Highlight important lines.\n\n"
                f"Question: {question}"
            )
        )

        answer = response.output[0].content[0].text
        return jsonify({"answer": answer})

    except Exception as e:
        print("AI ERROR:", e)
        return jsonify({"error": "AI service failed"}), 500

     
# ✅ ADD HERE
@app.route("/generate_quiz", methods=["POST"])
def generate_quiz():
    data = request.json
    topic = data.get("topic", "").strip()

    if not topic:
        return jsonify({"error": "Topic is required"}), 400

    try:
        response = client.responses.create(
            model="gpt-4.1-mini",
            input=(
                "Create ONE simple multiple-choice question for beginners.\n"
                "Topic: " + topic + "\n\n"
                "Rules:\n"
                "- Provide 4 options (A, B, C, D)\n"
                "- Clearly mention the correct answer letter\n"
                "- Give a short explanation\n\n"
                "Format:\n"
                "Question:\n"
                "A)\nB)\nC)\nD)\n"
                "Correct Answer:\n"
                "Explanation:"
            )
        )

        
        quiz_text = response.output[0].content[0].text
        return jsonify({"quiz": quiz_text})

    except Exception as e:
        print("QUIZ ERROR:", e)
        return jsonify({"error": "Quiz generation failed"}), 500


if __name__ == "__main__":
    app.run(debug=True, port=5000)