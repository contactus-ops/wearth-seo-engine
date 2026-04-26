"""
WEARTH SEO ENGINE — Flask API
Deploy this on Railway alongside the compositor.
n8n calls POST /generate-article every week → article published to Shopify automatically.
"""

from flask import Flask, request, jsonify
import os, json, threading
from seo_engine import run_seo_engine, ARTICLE_BRIEFS

app = Flask(__name__)

@app.route("/health", methods=["GET"])
def health():
    return jsonify({"status": "ok", "articles_configured": len(ARTICLE_BRIEFS)})

@app.route("/generate-article", methods=["POST"])
def generate_article_endpoint():
    """
    Called by n8n weekly.
    Optional body: { "dry_run": true, "index": 0 }
    """
    data = request.json or {}
    dry_run = data.get("dry_run", False)
    index = data.get("index", None)

    # Check API key
    if not os.environ.get("ANTHROPIC_API_KEY"):
        return jsonify({"error": "ANTHROPIC_API_KEY not set"}), 500

    # Run in background thread so we don't timeout
    result = {"status": "started"}

    def run():
        try:
            r = run_seo_engine(dry_run=dry_run, article_index=index)
            result["status"] = "complete"
            result["article"] = str(r)
        except Exception as e:
            result["status"] = "error"
            result["error"] = str(e)

    t = threading.Thread(target=run)
    t.start()
    t.join(timeout=60)  # Wait up to 60s

    return jsonify(result)

@app.route("/status", methods=["GET"])
def status():
    """Show which articles have been published."""
    log_file = "/app/published_articles.json"
    try:
        with open(log_file) as f:
            published = json.load(f)
    except FileNotFoundError:
        published = []

    remaining = [b for b in ARTICLE_BRIEFS
                 if b["slug"] not in [p["slug"] for p in published]]

    return jsonify({
        "published": len(published),
        "remaining": len(remaining),
        "published_articles": published,
        "next_up": remaining[0]["title"] if remaining else "All complete"
    })

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 5000)))
