import os
import math
from pathlib import Path

from flask import Flask, jsonify, request
from werkzeug.exceptions import HTTPException

from store import DEFAULT_BUCKET_SECONDS, MetricStore, parse_timestamp


def error_response(status, code, message):
    return jsonify({"error": {"code": code, "message": message}}), status


def create_app(store=None):
    app = Flask(__name__)
    app.config['MAX_CONTENT_LENGTH'] = 1024 * 1024
    app.config["metric_store"] = store if store is not None else MetricStore(
        os.environ.get('MONITORING_DATABASE', str(Path(__file__).parent / 'var/metrics.sqlite3')))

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

    @app.post("/metrics")
    def post_metric():
        body = request.get_json(silent=True)
        if not isinstance(body, dict):
            return error_response(400, "bad_request", "Request body must be a JSON object")

        model_id = body.get("modelId")
        version_id = body.get("versionId")
        name = body.get("name")
        value = body.get("value")
        if not model_id or not isinstance(model_id, str):
            return error_response(400, "bad_request", "modelId is required")
        if not version_id or not isinstance(version_id, str):
            return error_response(400, "bad_request", "versionId is required")
        if not name or not isinstance(name, str):
            return error_response(400, "bad_request", "name is required")
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            return error_response(400, "bad_request", "value must be a number")

        try:
            if not math.isfinite(value):
                raise ValueError('value must be finite')
        except (OverflowError, ValueError):
            return error_response(400, 'bad_request', 'value must be finite')

        try:
            timestamp = parse_timestamp(body["timestamp"]) if body.get("timestamp") else None
        except ValueError as exc:
            return error_response(400, "bad_request", str(exc))
        if timestamp is None:
            from datetime import datetime, timezone
            timestamp = datetime.now(timezone.utc)

        record = app.config["metric_store"].add(model_id, version_id, name, value, timestamp)
        return jsonify(record), 201

    @app.get("/models/<model_id>/metrics")
    def get_metrics(model_id):
        store = app.config["metric_store"]

        bucket_raw = request.args.get("bucket")
        if bucket_raw is None:
            bucket_seconds = DEFAULT_BUCKET_SECONDS
        else:
            try:
                bucket_seconds = int(bucket_raw)
            except ValueError:
                return error_response(400, "bad_request", "bucket must be a positive integer of seconds")
            if bucket_seconds <= 0:
                return error_response(400, "bad_request", "bucket must be a positive integer of seconds")

        try:
            start = parse_timestamp(request.args["from"]) if request.args.get("from") else None
            end = parse_timestamp(request.args["to"]) if request.args.get("to") else None
        except ValueError as exc:
            return error_response(400, "bad_request", str(exc))
        if start and end and start >= end:
            return error_response(400, "bad_request", "from must be earlier than to")

        result = store.query(
            model_id,
            version_id=request.args.get("versionId"),
            name=request.args.get("name"),
            start=start,
            end=end,
            bucket_seconds=bucket_seconds,
        )
        return jsonify(result)

    return app


app = create_app()

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", "5002")))
