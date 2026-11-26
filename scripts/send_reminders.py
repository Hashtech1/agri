"""Send farm reminders by email and SMS. Run once a day from cron, a systemd timer or a Docker job:

    0 7 * * *  cd /path/to/agri && python scripts/send_reminders.py

It does not load the AI models, so it starts in a second. Use --force to run even if reminders already
went out today. The web app can also do this itself: set REMINDER_SCHEDULER=1 in .env.
"""
import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from backend.config import Config  # noqa: E402
from backend.services.dblayer import build_db_layer  # noqa: E402
from backend.services.mailer import Mailer  # noqa: E402
from backend.services.reminders import ReminderService  # noqa: E402
from backend.services.sms import SmsSender  # noqa: E402
from backend.services.timeutil import local_today  # noqa: E402


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--force", action="store_true", help="run even if reminders already went out today")
    args = ap.parse_args()
    layer = build_db_layer(Config)
    service = ReminderService(Config, layer, Mailer(Config), SmsSender(Config))
    if args.force or layer.settings.claim_daily("reminders_last_run", local_today(Config.TIMEZONE).isoformat()):
        print(json.dumps(service.run(), indent=2))
    else:
        print("Reminders already went out today. Use --force to run again.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
