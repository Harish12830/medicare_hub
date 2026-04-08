"""
test_ai_features.py — Smoke-test all 6 AI endpoints
Run: python test_ai_features.py
Assumes your FastAPI server is running at http://localhost:8000
"""

import json
import httpx

BASE = "http://localhost:8000/api/ai"

def section(title):
    print(f"\n{'='*60}")
    print(f"  {title}")
    print('='*60)

def show(resp):
    try:
        data = resp.json()
        print(json.dumps(data, indent=2)[:800])  # first 800 chars
    except Exception:
        print(resp.text[:400])

# ── Health check ─────────────────────────────────────────────────────────────
section("HEALTH CHECK")
r = httpx.get(f"{BASE}/health")
show(r)

# ── Feature 1: AI Chat ────────────────────────────────────────────────────────
section("FEATURE 1: AI ASSISTANT CHAT")
r = httpx.post(
    f"{BASE}/chat",
    json={"message": "Which equipment is currently available and where is it located?"},
    cookies={"session": ""}  # Add session cookie if needed
)
show(r)

# ── Feature 2: Maintenance Forecast ──────────────────────────────────────────
section("FEATURE 2: PREDICTIVE MAINTENANCE FORECAST")
r = httpx.get(f"{BASE}/maintenance-forecast")
show(r)

# ── Feature 3: Booking Suggestions ───────────────────────────────────────────
section("FEATURE 3: SMART BOOKING SUGGESTIONS")
r = httpx.post(
    f"{BASE}/booking-suggestions",
    json={
        "equipment_ids": [1],
        "date": "2025-12-01",
        "start_time": "09:00",
        "end_time": "11:00",
        "purpose": "Post-op patient monitoring",
        "priority": "High"
    }
)
show(r)

# ── Feature 4: Anomaly Detection ─────────────────────────────────────────────
section("FEATURE 4: ANOMALY DETECTION")
r = httpx.get(f"{BASE}/anomaly-detection")
show(r)

# ── Feature 5: Report Generation ─────────────────────────────────────────────
section("FEATURE 5: AUTO REPORT GENERATION (last 30 days)")
r = httpx.get(f"{BASE}/generate-report?period_days=30", timeout=60.0)
show(r)

# ── Feature 6: Priority Scorer (new booking) ──────────────────────────────────
section("FEATURE 6: AI PRIORITY SCORER")
r = httpx.post(
    f"{BASE}/score-booking-priority",
    json={
        "purpose": "Emergency cardiac monitoring for ICU patient",
        "priority": "Critical",
        "equipment_ids": [1],
        "doctor_specialty": "Cardiology",
        "start_time": "08:00",
        "end_time": "12:00",
        "date": "2025-12-01"
    }
)
show(r)

print("\n✓ All tests complete.")
