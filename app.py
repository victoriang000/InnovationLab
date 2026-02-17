#!/usr/bin/env python3
"""
Flask app: responsive site with 50 state checkboxes, Topic fixed to Health Use.
Calls NCSL scraper and returns case number, title, year for display.
"""

import json
from pathlib import Path

from flask import Flask, render_template, request, jsonify

from ncsl_scraper import scrape_health_use_states, US_50_STATES, HAS_SELENIUM, _load_results_from_file
import sys

app = Flask(__name__)


@app.route("/")
def index():
    return render_template("index.html", states=US_50_STATES)


@app.route("/api/last-results")
def api_last_results():
    """Return laws parsed from the saved ncsl_results.html (no scrape). Used when app is opened."""
    results = _load_results_from_file()
    return jsonify({"ok": True, "data": results, "count": len(results)})


@app.route("/api/scrape", methods=["POST"])
def api_scrape():
    """Run scraper for selected states (Topic = Health Use). Returns JSON."""
    data = request.get_json(force=True, silent=True) or {}
    selected = data.get("states") or []
    if not selected:
        selected = US_50_STATES
    # Validate: only allow known state names
    allowed = set(US_50_STATES)
    states = [s for s in selected if s in allowed]
    if not states:
        states = US_50_STATES
    try:
        results = scrape_health_use_states(state_names=states, headless=True)
        return jsonify({"ok": True, "data": results, "count": len(results)})
    except Exception as e:
        return jsonify({"ok": False, "error": str(e), "data": []}), 500


@app.route("/api/states")
def api_states():
    """Return list of 50 US states for checkboxes."""
    return jsonify(US_50_STATES)


if __name__ == "__main__":
    print("Python running this app:", sys.executable)
    print("Selenium available:", HAS_SELENIUM)
    if not HAS_SELENIUM:
        print("  -> Install with:  ", sys.executable, "-m pip install selenium")
    app.run(debug=True, port=5000)
