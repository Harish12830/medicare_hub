from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.cron import CronTrigger
from database import SessionLocal
import email_alerts
import logging

logger = logging.getLogger("medicore.scheduler")

def alert_job():
    """Runs on schedule — checks DB and sends alert email if needed."""
    db = SessionLocal()
    try:
        result = email_alerts.send_alert_email(db)
        if result["sent"]:
            logger.info(
                f"✅ Alert email sent — {result['total']} medicines need attention "
                f"(out_of_stock={result['out_of_stock']}, "
                f"low_stock={result['low_stock']}, "
                f"expired={result['expired']})"
            )
        else:
            logger.info(f"ℹ️  No alerts — email not sent. Reason: {result.get('reason','')}")
    except Exception as e:
        logger.error(f"❌ Scheduled email failed: {e}")
    finally:
        db.close()


def start_scheduler():
    scheduler = BackgroundScheduler(timezone="Asia/Kolkata")  # ← IST timezone

    # ── Schedule 1: Every day at 9:00 AM ──────────────────────────────────────
    scheduler.add_job(
        alert_job,
        CronTrigger(hour=9, minute=0),
        id="daily_morning_alert",
        name="Daily Morning Stock & Expiry Alert",
        replace_existing=True
    )

    # ── Schedule 2: Every day at 6:00 PM ──────────────────────────────────────
    scheduler.add_job(
        alert_job,
        CronTrigger(hour=18, minute=0),
        id="daily_evening_alert",
        name="Daily Evening Stock & Expiry Alert",
        replace_existing=True
    )

    scheduler.start()
    logger.info("⏰ MediCore scheduler started — alerts at 9:00 AM and 6:00 PM IST")
    return scheduler