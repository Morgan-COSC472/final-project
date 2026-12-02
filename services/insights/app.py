import json
import os

from flask import Flask, jsonify, request
from werkzeug.exceptions import HTTPException

import monitoring_client
import openai_client

SYSTEM_PROMPT = (
    "You are an ML monitoring assistant for a model registry. You receive time-bucketed "
    "metric summaries per model version and a question from an engineer. Explain trends, "
    "and suggest concrete hyperparameter tuning or debugging steps. Always ground your answer "
    "in the metrics provided. Respond ONLY with JSON of the form "
    '{"answer": string, "evidence": [{"metric": string, "versionId": string, "window": string, "detail": string}], '
    '"recommendations": [string]}. If the data is insufficient for a conclusion, say so in "answer" '
    "and return empty evidence and recommendations."
)


def error_response(status, code, message):
    return jsonify({"error": {"code": code, "message": message}}), status


def build_user_prompt(model_id, version_id, summaries, question):
    metrics_json = json.dumps(summaries, indent=2)
    return (
        f"Model: {model_id}\nVersion: {version_id or 'all versions'}\n\n"
        f"Metric summaries (hourly buckets):\n{metrics_json}\n\nQuestion: {question}"
    )


def create_app(ask_json=None, fetch_buckets=None):
    ask_json = ask_json or openai_client.ask_json
    fetch_buckets = fetch_buckets or monitoring_client.fetch_buckets

    app = Flask(__name__)
    app.config['MAX_CONTENT_LENGTH'] = 1024 * 1024

    @app.errorhandler(HTTPException)
    def http_error(exc):
        return error_response(exc.code, exc.name.lower().replace(' ', '_'), exc.description)

    @app.errorhandler(404)
    def not_found(_e):
        return error_response(404, "not_found", "Resource not found")

    @app.errorhandler(405)
    def method_not_allowed(_e):
        return error_response(405, "method_not_allowed", "Method not allowed")

    @app.errorhandler(500)
    def internal_error(_e):
        return error_response(500, "internal_error", "Unexpected server error")

    @app.get("/health")
    def health():
        return jsonify({"status": "ok"})

    @app.post("/insights")
    def insights():
        body = request.get_json(silent=True)
        if not isinstance(body, dict):
            return error_response(400, "bad_request", "Request body must be a JSON object")
        model_id = body.get("modelId")
        version_id = body.get("versionId")
        question = body.get("question")
        if not model_id or not isinstance(model_id, str):
            return error_response(400, "bad_request", "modelId is required")
        if not version_id or not isinstance(version_id, str):
            return error_response(400, "bad_request", "versionId is required")
        if not question or not isinstance(question, str) or not question.strip():
            return error_response(400, "bad_request", "question is required")

        try:
            buckets = fetch_buckets(model_id, version_id=version_id)
        except monitoring_client.MonitoringUnavailable as e:
            return error_response(503, "upstream_unavailable", str(e))

        summaries = monitoring_client.summarize(buckets)
        if not summaries:
            return jsonify({
                "answer": f"Not enough historical metrics for {version_id} to answer that yet. "
                          "Submit metrics for this version first.",
                "evidence": [],
                "recommendations": [],
            })

        if os.environ.get('INSIGHTS_MODE') == 'demo':
            return jsonify({
                'mode': 'demo',
                'answer': 'Demo summary from the monitoring API; no OpenAI request was made. '
                          'These observations alone do not establish the cause of a performance change.',
                'evidence': [{'metric': s['metric'], 'versionId': version_id, 'window': s['window'],
                              'detail': f"First bucket {s['firstMean']:.4f}, latest {s['lastMean']:.4f}, delta {s['delta']:+.4f}; {s['totalCount']} measurements."}
                             for s in summaries],
                'recommendations': ['Compare recent labeled evaluation data with training data before changing hyperparameters.'],
            })

        user_prompt = build_user_prompt(model_id, version_id, summaries, question.strip())
        try:
            result = ask_json(SYSTEM_PROMPT, user_prompt)
        except openai_client.OpenAIError as e:
            return error_response(503, "upstream_unavailable", f"OpenAI request failed: {e}")

        if not isinstance(result, dict) or not isinstance(result.get("answer"), str):
            return error_response(503, "upstream_unavailable", "OpenAI returned an unexpected response shape")

        evidence = result.get("evidence") if isinstance(result.get("evidence"), list) else []
        recommendations = result.get("recommendations") if isinstance(result.get("recommendations"), list) else []
        return jsonify({
            "answer": result["answer"],
            "evidence": evidence,
            "recommendations": [str(r) for r in recommendations],
        })

    return app


app = create_app()

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", "5003")))
