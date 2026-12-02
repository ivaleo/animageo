def test_style_import_fixtures_are_current_and_match_classic_paint():
    from animageo.native.style_import_fixtures import check_fixtures

    assert check_fixtures() == []


def test_mark_import_fixture_publishes_a_rendered_ray_phase_vector_and_manual_color():
    from animageo.native.marks_import_fixtures import build_fixture

    fixture = build_fixture('f18e58a8-07a0-4b24-b68a-353f0311b347')
    assert fixture['format'] == 'animageo-ggb-mark-import-parity/v1'
    faithful = next(case['expect'] for case in fixture['cases'] if case['id'] == 'faithful')
    ray = faithful['markedRay']
    assert ray['renderedDash']['offsetPx'] == 0.955555556
    assert ray['paint']['stroke']['dash']['drawn']['offsetPx'] == ray['renderedDash']['offsetPx']
    arrow = faithful['markedVector']['paint']['arrow']
    assert arrow['lengthPx'] > 0 and arrow['widthPx'] > 0
    for target in fixture['manualMark']['expect'].values():
        assert target['decoration']['color'] == '#9743a2'
        assert target['stroke']['color'] == '#204060'
