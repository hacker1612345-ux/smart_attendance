from flask import Blueprint, jsonify, request
from flask_login import current_user, login_required

from services.chart_explanation import explain_chart
from services.chatbot_service import (
    SUGGESTED_QUESTIONS,
    WELCOME_MESSAGE,
    answer_chat_query,
)

chatbot_bp = Blueprint("chatbot", __name__, url_prefix="/api/chat")


@chatbot_bp.route("", methods=["POST"])
@login_required
def chat():
    data = request.get_json(silent=True) or {}
    message = (data.get("message") or "").strip()
    if not message:
        return jsonify({"error": "Message cannot be empty."}), 400

    result = answer_chat_query(message, current_user)
    return jsonify(result), 200


@chatbot_bp.route("/explain-chart", methods=["POST"])
@login_required
def explain_chart_endpoint():
    data = request.get_json(silent=True) or {}
    chart_id = (data.get("chart_id") or "").strip()
    if not chart_id:
        return jsonify({"error": "chart_id is required."}), 400

    result = explain_chart(chart_id, current_user)
    return jsonify(result), 200


@chatbot_bp.route("/suggestions", methods=["GET"])
@login_required
def suggestions():
    return jsonify(
        {
            "welcome_message": WELCOME_MESSAGE,
            "suggestions": SUGGESTED_QUESTIONS,
        }
    ), 200
