from flexitools_core import langs


def test_norm_takes_codes_and_regional_forms_to_iso_639_3():
    assert langs.norm("nl") == "nld" and langs.norm("NLD") == "nld" and langs.norm(" fr ") == "fra"
    assert langs.norm("fr-FR") == "fra" and langs.norm("pt_BR") == "por"
    assert langs.norm("la") == "lat" and langs.norm("lat") == "lat"
    assert langs.norm("xyz") == "xyz" and langs.norm(None) is None and langs.norm("") is None


def test_iso1_and_name():
    assert langs.iso1("deu") == "de" and langs.iso1("german") is None             # names need the fuller table
    assert langs.iso1("xyz") is None and langs.name("xyz") == "xyz"


def test_a_fuller_table_adds_codes_and_names_without_reading_a_file():
    langs.use_rows([{"iso_639_3": "nld", "iso_639_1": "nl", "iso_639_2": "dut", "primary_name": "Dutch", "variants": ["Nederlands"]}])
    try:
        assert langs.norm("dut") == "nld" and langs.norm("Dutch") == "nld" and langs.norm("nederlands") == "nld"
        assert langs.name("nl") == "Dutch" and langs.norm("fr") == "fra"                      # the built-in codes stay
    finally:
        langs.use_rows([])
    assert langs.norm("dut") == "dut"
