# Reminders by email and SMS

Farmers get one short digest per day listing tasks that are due soon or overdue and harvests due within a week.
Each reminder is sent **at most once per channel**, and never if the farmer already read it in the portal.

## What farmers control
My profile > Reminders: email on/off and SMS on/off (SMS needs a phone number). New accounts have email on; SMS turns on at sign-up only if a phone number was given.
Reminders are written in the farmer's language (English or Kinyarwanda).

## What administrators control (Admin Console > Settings, super administrator)
Reminders on/off, email allowed, SMS allowed, most SMS per farmer per day, and how many days before a task to remind.

## Email
Uses the SMTP settings in `.env` (`SMTP_HOST`, `SMTP_PORT`, `SMTP_USER`, `SMTP_PASSWORD`, `MAIL_FROM`). Without `SMTP_HOST` nothing is sent and nothing is marked as sent, so reminders go out once you configure it.

## SMS (Africa's Talking, which supports Rwanda)
1. Create an Africa's Talking account, then an API key. Register a sender ID if you want your own name on the message.
2. In `.env`: `SMS_PROVIDER=africastalking`, `AT_USERNAME=<your username>`, `AT_API_KEY=<key>` (use username `sandbox` to test).
3. In the Admin Console, Settings: allow SMS reminders.
Rwandan numbers can be typed as `0788 123 456`, `788123456` or `+250 788 123 456`; they are converted automatically.
Use `SMS_PROVIDER=log` to see the messages in the server log without sending anything.
SMS sending was tested here with a simulated provider only. Test with the sandbox before going live.

## Running it
Pick one:
- **Cron (recommended):** `0 7 * * * cd /path/to/agri && python scripts/send_reminders.py`
- **Inside the web app:** set `REMINDER_SCHEDULER=1` (and `REMINDER_HOUR`). The first worker to start each day claims the run through the database, so several workers or servers never send twice.
- **By hand:** Admin Console > Settings > "Send reminders now".

`python scripts/send_reminders.py --force` runs even if today's run already happened. It does not load the AI models.

## Good to know
- Failed sends are retried on the next run. Only successful sends are recorded.
- A farmer's SMS count per day is limited by the setting above, so a bug or a busy day cannot flood them.
- Reminders look only at tasks and harvest dates. Weather alerts are not sent.
