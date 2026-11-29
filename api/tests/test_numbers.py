"""Spoken amounts, digits and times in Hindi, Marathi and English."""
from datetime import datetime, timedelta

import pytest

from app.flow import IST
from app.numbers import digit_string, parse_amount, parse_time

NOW = datetime(2026, 11, 30, 18, 40, tzinfo=IST)


@pytest.mark.parametrize("text,amount", [
    ("mere SBI account se 48,000 kat gaye", 48000),
    ("अड़तालीस हज़ार रुपये कट गए", 48000),
    ("2 lakh 40 hazaar", 240000),
    ("डेढ़ लाख", 150000),
    ("साढ़े तीन लाख रुपये", 350000),
    ("सवा लाख", 125000),
    ("पच्चीस हजार पांच सौ", 25500),
    ("माझ्या खात्यातून पंचवीस हजार रुपये गेले", 25000),
    ("Fifty thousand rupees went from my account", 50000),
    ("two thousand five hundred", 2500),
    ("₹ 1,25,000", 125000),
    ("Rs 4500", 4500),
    ("1.25 lakh", 125000),
    ("6:10 baje 48000 gaye", 48000),
])
def test_amounts(text, amount):
    assert parse_amount(text) == amount


@pytest.mark.parametrize("text", ["mere 9876543210 number par call aaya", "UTR 412789032561", "5 minute pehle", "haan"])
def test_not_amounts(text):
    assert parse_amount(text) is None


@pytest.mark.parametrize("text,digits", [
    ("चार एक दो सात आठ नौ शून्य तीन दो पांच छह एक", "412789032561"),
    ("412 789 032 561", "412789032561"),
    ("double five nine eight", "5598"),
    ("nau aath saat chhah", "9876"),
    ("४१२७", "4127"),
])
def test_digits(text, digits):
    assert digit_string(text) == digits


@pytest.mark.parametrize("text,delta", [
    ("aadha ghanta pehle", timedelta(minutes=30)),
    ("दस मिनट पहले", timedelta(minutes=10)),
    ("दहा मिनिटांपूर्वी", timedelta(minutes=10)),
    ("about twenty minutes ago", timedelta(minutes=20)),
    ("2 ghante pehle", timedelta(hours=2)),
    ("abhi abhi", timedelta(minutes=2)),
])
def test_relative_times(text, delta):
    assert parse_time(text, NOW) == NOW - delta


def test_clock_times():
    assert parse_time("6:10 baje", NOW) == NOW.replace(hour=18, minute=10)
    assert parse_time("शाम 6 बजे", NOW) == NOW.replace(hour=18, minute=0)
    assert parse_time("सुबह 10 बजे", NOW) == NOW.replace(hour=10, minute=0)
    assert parse_time("kal raat 9:40 baje", NOW) == (NOW - timedelta(days=1)).replace(hour=21, minute=40)
