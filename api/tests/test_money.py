"""Money already gone: reading the bank's alert, RBI's liability clock, and the letters."""
from datetime import date, datetime

from app import money
from app.db import IST

NOW = datetime(2026, 12, 12, 19, 5, tzinfo=IST)   # a Saturday (the 2nd of the month), evening


def test_reads_an_axis_upi_debit_alert():
    a = money.read_debit("Rs 15,000.00 debited from A/c XX4821 on 12-12-26 18:40 by UPI to fraud.pay@ybl. "
                         "UPI Ref 634512345678. Not you? Call 18001035577 -Axis Bank", NOW)
    assert a["amount_inr"] == 15000 and a["account_end"] == "4821" and a["payee_upi"] == "fraud.pay@ybl"
    assert a["ref"] == "634512345678" and a["bank_id"] == "axis" and a["channel"] == "UPI"
    assert a["when"].startswith("2026-12-12T18:40")


def test_reads_a_card_spend_and_a_month_name():
    a = money.read_debit("INR 2,499 spent on HDFC Bank Card x1234 at AMAZON on 11-Dec-26 at 9:15 PM", NOW)
    assert a["amount_inr"] == 2499 and a["account_end"] == "1234" and a["channel"] == "card"
    assert a["when"].startswith("2026-12-11T21:15")


def test_a_credit_or_a_chat_is_not_a_debit():
    assert money.read_debit("Rs 500 credited to your a/c XX4321 by UPI -ICICI Bank", NOW) is None
    assert money.read_debit("mere account se paise chale gaye", NOW) is None


def test_working_days_skip_sundays_and_second_and_fourth_saturdays():
    # Fri 11 Dec 2026 -> Sat 12 (2nd Saturday, off), Sun 13 (off), Mon 14 = 1 working day
    assert money.working_days_between(date(2026, 12, 11), date(2026, 12, 14)) == 1
    assert money.add_working_days(date(2026, 12, 11), 3) == date(2026, 12, 16)


def test_liability_bands():
    assert money.liability(datetime(2026, 12, 12, 18, 40, tzinfo=IST), NOW)["band"] == "zero"
    assert money.liability(datetime(2026, 12, 4, 10, 0, tzinfo=IST), NOW)["band"] == "limited"
    late = money.liability(datetime(2026, 11, 20, 10, 0, tzinfo=IST), NOW)
    assert late["band"] == "policy" and late["source"].startswith("https://rbi.org.in")
    assert "OTP" in late["caveat"]


def test_letters_carry_the_facts():
    d = {"amount_inr": 15000, "ref": "634512345678", "payee_upi": "fraud.pay@ybl", "account_end": "4821",
         "debit_when_text": "12 Dec 2026 at about 18:40"}
    letter = money.dispute_letter(d, "Axis Bank", "Kartik", NOW)
    assert "Rs 15,000" in letter and "634512345678" in letter and "10 working days" in letter and "ending 4821" in letter
    om = money.ombudsman_draft(d, "Axis Bank", "Kartik", NOW.date())
    assert "11 Jan 2027" in om and "cms.rbi.org.in" in om
