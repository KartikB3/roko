from app.banks import match_bank
from app.validators import find_upi, fmt_inr, validate_phone, validate_upi, validate_utr


def test_utr():
    assert validate_utr("412789032561") == (True, None)
    assert validate_utr("41278903256") == (False, "len:11")


def test_phone():
    assert validate_phone("+91 98765 43210")[0]
    assert validate_phone("09876543210")[0]
    assert validate_phone("5876543210") == (False, "prefix")
    assert validate_phone("98765") == (False, "len:5")


def test_upi():
    assert validate_upi("refund.help@ybl")[0]
    assert not validate_upi("refund.help")[0]
    assert find_upi("paise refund dot help at the rate ybl par gaye") == "refund.help@ybl"
    assert find_upi("refund.help@ybl") == "refund.help@ybl"


def test_inr_grouping():
    assert fmt_inr(240000) == "2,40,000"
    assert fmt_inr(48000) == "48,000"
    assert fmt_inr(999) == "999"
    assert fmt_inr(12500000) == "1,25,00,000"


def test_banks():
    assert match_bank("mere state bank wale account se") == "SBI"
    assert match_bank("एचडीएफसी बैंक") == "HDFC"
    assert match_bank("माझ्या स्टेट बँक खात्यातून") == "SBI"
    assert match_bank("icicl bank") == "ICICI"
    assert match_bank("bank of baroda") == "BOB"
    assert match_bank("PhonePe se bheja") is None
