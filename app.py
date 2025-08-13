# app.py  (minimal API that runs your tester bot)
import os, json, time, glob, subprocess
from flask import Flask, request, jsonify
from flask_cors import CORS

app = Flask(__name__)
CORS(app, resources={r"/scan": {"origins": "*"}})  # ok for testing; lock down later

def newest_txt(within_seconds=600):
    """Pick the newest .txt file created/updated recently (last 10 min by default)."""
    candidates = []
    now = time.time()
    for pattern in ["*.txt", "reports/**/*.txt"]:
        for path in glob.glob(pattern, recursive=True):
            try:
                mtime = os.path.getmtime(path)
                if now - mtime <= within_seconds:
                    candidates.append((mtime, path))
            except Exception:
                pass
    if not candidates:
        return None
    candidates.sort(reverse=True)
    return candidates[0][1]  # newest path

@app.post("/scan")
def scan():
    data = request.get_json() or {}
    url = (data.get("url") or "").strip()
    if not url or not url.startswith(("http://", "https://")):
        return jsonify({"error": "Please send JSON like {\"url\":\"https://example.com\"}"}), 400

    try:
        # IMPORTANT: tester_masterbot.py should accept just the URL (no "scan" arg)
        proc = subprocess.run(
            ["python", "tester_masterbot.py", url],
            capture_output=True, text=True, timeout=420
        )
    except subprocess.TimeoutExpired:
        return jsonify({"error": "Scan timed out"}), 504
    except FileNotFoundError:
        return jsonify({"error": "tester_masterbot.py not found next to app.py"}), 500

    # Find the report the bot just saved (we only return formatted text, not raw JSON)
    report_path = newest_txt(within_seconds=900)
    if not report_path:
        # If your bot prints the report to stdout instead of saving a file,
        # fall back to returning the tail of stdout so you see *something*.
        return jsonify({
            "summary_text": (proc.stdout or "No report file found."),
            "filename": "audit_report.txt"
        })

    try:
        with open(report_path, "r", encoding="utf-8") as f:
            summary_text = f.read()
    except Exception as e:
        return jsonify({"error": f"Report found but could not be read: {e}"}), 500

    return jsonify({
        "summary_text": summary_text,
        "filename": os.path.basename(report_path) or "audit_report.txt"
    })

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 8080))
    app.run(host="0.0.0.0", port=port)
