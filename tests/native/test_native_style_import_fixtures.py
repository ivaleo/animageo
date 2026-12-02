def test_style_import_fixtures_are_current_and_match_classic_paint():
    from animageo.native.style_import_fixtures import check_fixtures

    assert check_fixtures() == []
