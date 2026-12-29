from app.normalize import parse_quantity, parse_price, explain_term

def test_mah_and_ah():
    assert parse_quantity("5,000 mAh").value == 5000
    assert parse_quantity("5 Ah").unit == "mAh" and parse_quantity("5 Ah").value == 5000

def test_mass_volume_storage():
    assert parse_quantity("250 mg").value == 0.25
    assert parse_quantity("1.5 kg").value == 1500
    assert parse_quantity("1 L").value == 1000
    assert parse_quantity("2 TB").value == 2048

def test_none_and_price():
    assert parse_quantity("no numbers here") is None
    assert parse_price("₹1,299.50") == 1299.5
    assert parse_price(None) is None

def test_glossary():
    assert "battery" in explain_term("mAh").lower()
