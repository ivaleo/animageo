"""Registry ops/v1: records, signature hashes, INDEX.json, implementations."""
import copy
import json
import math
import shutil
import subprocess
import sys

import pytest

from animageo import native
from animageo.native.kernel.checks import CHECKS
from animageo.native.kernel.ops import IMPLEMENTATIONS
from animageo.native.registry import (
    build_index,
    registry,
    registry_problems,
    signature,
    signature_hash,
    write_index,
)
from tests.native.conftest import NATIVE_DIR, REPO_ROOT, SCENES_DIR, DocBuilder, num, ref

OPS_DIR = NATIVE_DIR / 'ops' / 'v1'

L0_OPS = {
    'point.free', 'segment.by_points', 'line.by_points', 'circle.center_point',
    'point.midpoint', 'intersect.line_line', 'polygon.by_points',
}
L1_OPS = {'ray.by_points', 'intersect.line_circle', 'intersect.circle_circle', 'intersect.other_than',
          'point.on_path'}
L2A1_OPS = {'point.projection', 'line.parallel', 'line.perpendicular', 'line.perpendicular_bisector',
            'line.angle_bisector', 'vector.by_points', 'circle.center_radius', 'circle.three_points',
            'number.free'}
L2A2_OPS = {'angle.by_points', 'mark.equal_segments', 'mark.equal_angles', 'mark.right_angle', 'circle.incircle'}
L2A4_OPS = {
    'point.divide', 'point.center', 'point.closest', 'point.at_distance', 'polygon.vertex',
    'line.angle_bisectors_of_lines', 'line.external_bisector', 'ray.at_angle', 'ray.by_vector',
    'line.tangents_from_point', 'line.tangent_at', 'segment.from_point_length', 'segment.midline',
    'polyline.by_points', 'circle.diameter', 'circle.center_segment', 'circle.excircle',
    'arc.center_two_points', 'arc.three_points', 'arc.semicircle', 'arc.on_circle',
    'sector.center_two_points', 'sector.from_angle', 'sector.three_points', 'sector.on_circle',
    'polygon.regular', 'polygon.regular_center', 'polygon.parallelogram', 'polygon.centroid',
    'intersect.line_sector',
}
L2A5_OPS = {
    'angle.between_lines', 'angle.between_vectors', 'angle.by_size', 'number.angle', 'number.expression',
    'measure.length', 'measure.distance', 'measure.area', 'measure.perimeter', 'measure.angle',
    'measure.radius', 'measure.circumference', 'measure.polygon_angles',
    'transform.translate', 'transform.rotate', 'transform.reflect_line', 'transform.reflect_point',
    'transform.dilate', 'text.free', 'intersect.nearest',
}
L3A1_OPS = {'triangle.altitude', 'triangle.median', 'triangle.bisector', 'triangle.centroid',
            'triangle.incenter', 'triangle.circumcenter', 'triangle.orthocenter', 'triangle.excenters',
            'locus.of_point'}
# Registry 1.6 (wave G2): functions y = f(x)
G2_FUNCTION_OPS = {'function.expr', 'function.root', 'function.extremum', 'intersect.function_function',
                   'intersect.function_line', 'point.on_function'}
# Registry 1.6 (wave G2): conics
G2_CONIC_OPS = {'conic.ellipse_foci_point', 'conic.hyperbola_foci_point', 'conic.parabola_focus_directrix',
                'conic.five_points', 'conic.equation', 'conic.center', 'conic.foci', 'conic.vertices',
                'conic.axes', 'intersect.line_conic'}
G2_OPS = G2_FUNCTION_OPS | G2_CONIC_OPS
SCHOOL_B_OPS = {'line.common_tangents', 'sector.segment', 'triangle.cevian', 'circle.nine_point', 'line.euler'}
# Registry 1.8: common points of conics; the parallel mark
MEET_OPS = {'intersect.conic_conic', 'intersect.function_conic'}
MARK_18_OPS = {'mark.parallel'}
REGION_OPS = {'function.area_between', 'region.by_boundary'}
EXPRESSION_OPS = {'point.expression', 'vector.expression', 'line.equation'}      # registry 1.10
LOCUS_OPS = {'point.on_locus'}      # registry 1.10
FUNCTION_ANALYSIS_OPS = {'function.roots_polynomial', 'function.extrema_polynomial', 'function.value',
                         'function.root_near', 'function.root_interval', 'function.roots_interval',
                         'function.extrema_interval'}
TANGENCY_OPS = {'line.tangent_function_at', 'line.slope', 'line.tangent_conic_at',
                'line.tangents_from_point_conic', 'line.tangents_parallel_conic'}
CONIC_ELEMENTS_OPS = {'conic.from_circle', 'conic.directrices', 'conic.asymptotes',
                      'line.polar_conic', 'line.conjugate_diameter'}
GGB_OPS = {'point.on_ggb_product', 'locus.distance_product_ggb',
           'image.by_corners', 'circle.three_points_ggb', 'function.from_graph', 'function.dilate_ggb',
           'point.on_ggb_locus', 'point.on_ggb_conic', 'intersect.ggb_ray_arc', 'polygon.regular_ggb',
           'point.on_ggb_line', 'point.at_parameter', 'number.bounded', 'number.bounded_angle'}
ALL_OPS = GGB_OPS | CONIC_ELEMENTS_OPS | TANGENCY_OPS | FUNCTION_ANALYSIS_OPS | LOCUS_OPS | EXPRESSION_OPS | REGION_OPS | MEET_OPS | MARK_18_OPS | SCHOOL_B_OPS | L0_OPS | L1_OPS | L2A1_OPS | L2A2_OPS | L2A4_OPS | L2A5_OPS | L3A1_OPS | G2_OPS
# Registries 1.1–1.7 extend 1.0: earlier operations keep their signatures.
# Registry 1.6 is frozen since 1.11.0rc5; new school operations go to 1.7.
L0_HASHES = {
    'circle.center_point': 'sha256:f3b2e070e9310312708009adfc04cfd7411128d482a4b7522f7320af35ca9810',
    'intersect.line_line': 'sha256:be74b127f909906e8dfe346f7ad79043e483defde31d0aac29628ae550f925d2',
    'line.by_points': 'sha256:fcebec1d748517206963944a677642a99ed3277715db0b080587c3f92d4f1b6a',
    'point.free': 'sha256:8b74a96e3fc44081f156f70c28fd7ff0a313aa75c844bcf33a64077d8715bb63',
    'point.midpoint': 'sha256:487dfc5d3ce9f32ebae3ee47bfc7a5d5127675a88b55c996af6b8133f028ade7',
    'polygon.by_points': 'sha256:4108d41bea24861a3d178199e4f71555531690b60bc98da2328da512209ea272',
    'segment.by_points': 'sha256:be1a52a14b19e85053b0533d3dd3d8a0b12a43b1f5969fafcbe12c79988dcc0d',
}
L1_HASHES = {
    'intersect.circle_circle': 'sha256:aaf9cd94fe4397efd5334ab77080571b7bec01cd314cc8ee25ff781cbdbfb657',
    'intersect.line_circle': 'sha256:f02f846a64efd9254acce5e15862bd73b76e1da86dd91851d65720ef0cbdb8c8',
    'intersect.other_than': 'sha256:2f4d6797ee18797329eccd116a221f147f701ae15d6da0892528cb553b9700cd',
    'point.on_path': 'sha256:6be50eade341c6f39273693152fcb25f733d8875492505670e76c12b38916a72',
    'ray.by_points': 'sha256:799d3583f4263ffd7c7c9c71236851e44764de7e5136e02284c49fb4898bfa80',
}
L2A1_HASHES = {
    'circle.center_radius': 'sha256:c3cf41fefb5b9675a41b3eb39298640a6651d988efef6865edd85f6462746349',
    'circle.three_points': 'sha256:143575451176f3a78d933062a88a75fa09836dab57dfedcc5c4d759a8d4b484b',
    'line.angle_bisector': 'sha256:6ffd1703f1ee29ee4fb8c79821f0fec0ffe843603ddbcbc1e62b96e1d1bdc611',
    'line.parallel': 'sha256:accc08e8e25d6d93e61db4b712bf57d6c04040f795e331cde964388b3824ad08',
    'line.perpendicular': 'sha256:31a8254ebc3e153ebf3ec03ca88a34b0f172ecadb6ca75458dda8b49a7da7c21',
    'line.perpendicular_bisector': 'sha256:9483c6abef4e1451223fc437f8fb971b767b2b71e0a9f9bdfc63f7d605da8d4b',
    'number.free': 'sha256:1b23a21461be5d9d3b96461a10823bfc46c347a8bc7da320cffa91e36bca6f2a',
    'point.projection': 'sha256:d335c0ed75eeb527edd741676e32473b0fc8e3a23b4a46a36a8575f2f2d1bba5',
    'vector.by_points': 'sha256:7f2f4e4551fe968c3a7714fe613de1fc65218c5ad6dbc65e911f37d8e05aef11',
}
L2A2_HASHES = {
    'angle.by_points': 'sha256:6cff8a588d81eec06ee2b49dfdd3fd97f810f09a77d47ee7538efd69d8e19dd9',
    'circle.incircle': 'sha256:34708fea4fe868318bd751e18738c0e9281810946593126bfca83f0ab0a47ee6',
    'mark.equal_angles': 'sha256:15ac3c04805733999d86b498aba04faeb02ca31705673802ea5f312016c9c2e3',
    'mark.equal_segments': 'sha256:5ba6180e0246c4dc70cf392096184e1427760c4d9a39b6bb5842e3ddd4de668a',
    'mark.right_angle': 'sha256:22f1e524869af7e1d61fa1e6481c78e08b9c2094cbafaa8b4f41d899eec89915',
}
REGISTRY_1_4_HASHES = {     # frozen at 1.8.1: 1.4 records keep their signatures
    'angle.between_lines': 'sha256:49c323bdc7ada36c6509d2670557366148fe31536756072c4183dce14c57b477',
    'angle.between_vectors': 'sha256:7d8ff7320a48bbbe7f67a7fc0d8bb0db452df0e13ca934c52ae8aeaef9ab49b0',
    'angle.by_size': 'sha256:f1a36b488adcc0c581a38fb64da94b56df9a93d59864035638606ed7bdc039fd',
    'arc.center_two_points': 'sha256:fe5c2ff513657d24f8d5c23b0350d5fd25a3a3ee99b40e7a51125981d153306c',
    'arc.on_circle': 'sha256:2c1cfcb60333d073d18d3bc2fc73eaef0ce2eef56fe79fafe46eb4dbaaef2f14',
    'arc.semicircle': 'sha256:8bc2859513e8f02f7dee2c714b0fd7fae95c8227fdf895cb3db78577b662109f',
    'arc.three_points': 'sha256:12a2819007e70894b76cf8325598773cafae7520491816dfb746ffaf8b9c6ce3',
    'circle.center_segment': 'sha256:21b82f041d85dfed482669b22866afd82a6f2facc04e4f8bce5c18fd0e5b0e09',
    'circle.diameter': 'sha256:817a9e20bff4b4e28d9e874d2837251143757910216934e664196805ae11acd2',
    'circle.excircle': 'sha256:5be3ce87c71c4854792c68651eb54442966ec7fe3b28048459632b48a8a7995d',
    'intersect.line_sector': 'sha256:ad6efcd2b4fdeda63f3caf448501fc287dbe8b322a2d289b6244db1d7293d268',
    'intersect.nearest': 'sha256:ed8cbe159e5f9027d5c19caee8752dc360a3e7ed7db0ce30a722e182b92d2d31',
    'line.angle_bisectors_of_lines': 'sha256:8a6a02030d83530ee0f45d054a1fd512e3a7310a38520c67f2e3b86f92a0594d',
    'line.external_bisector': 'sha256:1fe1079ea7947fb9f7ab15c6bf323a7ed82f6ff13239b4aae6248c8822f08396',
    'line.tangent_at': 'sha256:8771ad63c25fe30cc2583be47fdb2efeffd06c2d19d639f950f2df3373a62fc4',
    'line.tangents_from_point': 'sha256:a8cdf3c712f75b4d1f523964c08a2539656d6b3e79332ba63995ea9950470d96',
    'measure.angle': 'sha256:e8ff36ab632de7060019fe69dfc281ba8c5cab20044a8d37e86671d69490335a',
    'measure.area': 'sha256:81324352795e06c3eb4fb4982bfe5e1c78145bc3c108a69085512e24836d40c9',
    'measure.circumference': 'sha256:6d9768f2b07d4731cc5a97e4e42b457d1db301e3ce43d3c0f3b1a7aefa3594c3',
    'measure.distance': 'sha256:b0c3e912246fcf3b36af5973475fbd309fd618e27f4800b1d25395ae5dbdd31b',
    'measure.length': 'sha256:71e6c3f9a86a8e38c882cff862f5f3dbb876569d37564638249f7fec3fddccbb',
    'measure.perimeter': 'sha256:1cf84b1d544f82ed7e58f5b40ba168fc649733175267decee9ddd6ddf0e629d1',
    'measure.polygon_angles': 'sha256:6d7a2465d42a5eff438911e19e7a7aaf352a45023a353c8518da7fad046118ba',
    'measure.radius': 'sha256:526084d283c6395fbb56ef37bdb68c8fdd9dbfa6397a7e28a36d1d72c18b493f',
    'number.angle': 'sha256:6417bcd5a01b1a097a59cd8c2aa44625023021db8a73cd495d57f4dbb756d7fa',
    'number.expression': 'sha256:505399eccb4aa57b83b582daf2430cec60b49bbfefe864ef30e6d27f4429fb9f',
    'point.at_distance': 'sha256:502a94cc805fd807497a7b5a5e5b63088dec178422408840a2f754d98c861fa3',
    'point.center': 'sha256:72226b6a4de7942d76e49ef33880d34ffe0c316aa9b787bdbaba3d12a0163935',
    'point.closest': 'sha256:75d52848e5699863005a819907c866fc141483bf50ecc12e42e5b349e88b07c5',
    'point.divide': 'sha256:fff526a27a4a155d9b6b7bf7d215e2f6baa4b37d24388e7c1974d28b7795c658',
    'polygon.centroid': 'sha256:1a703d97f6bd189c8f26c5385f3f11ee41d5a428073953f839d3950dbd7852b9',
    'polygon.parallelogram': 'sha256:9ee1be1cad9009c5c2a8da20e14cff2e71efc5a0f3b60c301ed7fba44943542b',
    'polygon.regular': 'sha256:2c9af541f175d1738c7162459a2941a4ca096647a7b342fc4d585bf4a4b11f8b',
    'polygon.regular_center': 'sha256:39c88056bb4d27c7a26f54b680288d1c06f826b6058bbeee6366a67987556435',
    'polygon.vertex': 'sha256:5d74370516697dfbd62126e6659523a248fe88b874896186cf89ce5f8c48f220',
    'polyline.by_points': 'sha256:8ee4d2f1dc0a83f5ff59a8736f126a236fa76bdc0865298933b6ba565be878f8',
    'ray.at_angle': 'sha256:64d4eb3af97414f105e7e5c8f175879e8ee29f402854167dcc46590883132b97',
    'ray.by_vector': 'sha256:9aa590570a7ee603f99405de5fe4c091cf834393919953c3f1a14d3ce205a564',
    'sector.center_two_points': 'sha256:58986571fdbcd9eddab49953e4a193238c6d8117e2cacef44cf08645db5bdf82',
    'sector.from_angle': 'sha256:af62c00bcc05471271c977be722e4987688cef687c75901a9835b7796bb758e5',
    'sector.on_circle': 'sha256:308f1afd6b02ad3aa4dd3d0cffcbfe1e74babfab0cc45e3011c1f81c1f7dea2a',
    'sector.three_points': 'sha256:2fdda62dfe0677041ed81fef9b2bba3ad8e3e9ffee4ae48428365277fb134cd7',
    'segment.from_point_length': 'sha256:3104127cfff0fa3a18cd94422a8f5ee37437dbf024dd2e3aeac1b9f6d8eb7d88',
    'segment.midline': 'sha256:f9080853fc77c5cc00a537bf594f03c540fc03671e77400a704223f1b336c394',
    'text.free': 'sha256:1ac2a20404ba190ff963202c85848dc3b23aa4890ff43279ab432e9fb7c1715c',
    'transform.dilate': 'sha256:2c469c8abed13e3c25b1494495f263784ae27d5825fa5eae0d7e06a791dc1f4e',
    'transform.reflect_line': 'sha256:bae523d182d4d7d6e304b20fe4042cc2afe9c3f79ee1f4b077f6ac10efec6374',
    'transform.reflect_point': 'sha256:265a56c8c8e12e887db5b35995c0c45027499dbc1574f62c4aab6efaed15f0fc',
    'transform.rotate': 'sha256:d4217dff3414aeeb04e23551a999a3fac706e6a9ed716dd7210bdb922086c1bc',
    'transform.translate': 'sha256:e01e8feba29536aed49dc73897abff38588d4fb4b302abfd1555ef0ee4abc06f',
}
REGISTRY_1_5_HASHES = {     # frozen at registry 1.5
    'locus.of_point': 'sha256:9c8bcc1eb0d5c74546855b4b573922cb44209c0393e3f9b442e78d0851bf4f07',
    'triangle.altitude': 'sha256:89682cb1b93e5cf0e6cc2a3aa65647b7bcdb3b4b0fcbaa8bc02dda1e814e903c',
    'triangle.bisector': 'sha256:8948173089746c28d14855f75f1b0332e82f330380c82100010b134599735a59',
    'triangle.centroid': 'sha256:8886459aed7e1d4522bfedc79a85df4690521eae3b17ced5ca37efa91258a2fa',
    'triangle.circumcenter': 'sha256:91efe1f8a625d0d920ed5fc6967658275a325ef7c274f35ec9c646d23a725686',
    'triangle.excenters': 'sha256:a88f7a6c350cf922c26ab870d4338bfb602f0ffb04ae55dfadbdd5863a49f952',
    'triangle.incenter': 'sha256:e72161477ef4adce85ad95d07f21768abd9e1fa0ae7f7b6749d603c97ce4e643',
    'triangle.median': 'sha256:c425bcddb91881124985940e8d7a0bb4ecf7f9d22e2a8e76d80f6245bd24d21d',
    'triangle.orthocenter': 'sha256:35b4854d8ca761ecd6f92827d0cbc6a3f9a7b4713a21f45488022f519e92e247',
}

REGISTRY_1_6_HASHES = {     # frozen at registry 1.6
    'conic.axes': 'sha256:1c96c87965f0ed6de03520a982f968858d30bfbb8bf0e5601704270dbc9cc472',
    'conic.center': 'sha256:61b48ccdcf7d742a1c5e58bd14ebb79320e2491d7b80f3c17b13d9d673dbd535',
    'conic.ellipse_foci_point': 'sha256:36ddcf296139b0c09a72aa3848c4a189206810d4217700cb89d9ab3d0033cf8a',
    'conic.equation': 'sha256:43e4ab0fecb9cf05353a34e1938bba28dada1d5f8bcfc4ff86d41d1af0b7e0e1',
    'conic.five_points': 'sha256:78f40308bd8ff41f3982836e5aa2390d1592e14ab4b4df9923e8d253280b602c',
    'conic.foci': 'sha256:c2ded955091ec752bd1e5d1da31d72410600a5ee5ca3a0a5d325cec778aba7c5',
    'conic.hyperbola_foci_point': 'sha256:557264e57e1eeadf9261dfe9e22d0160fbc847e70a07e73977de2ebe9e0dffba',
    'conic.parabola_focus_directrix': 'sha256:69b9f66775d86c1b90b2545c5cb75d4c2f1b506fecba7c0de2b46c1d15e70621',
    'conic.vertices': 'sha256:66ad2e08a54061894a38d2cd3aba395c571b9c4ddb74d98668e363fb310c87bc',
    'function.expr': 'sha256:333c52964319c9e8e42870a3fd5bec84fe0d8d954f310fc54fcaf26a40e8f60e',
    'function.extremum': 'sha256:b58f29a49f2029587d4fc90b1c39ca23f6f39ace1bff49ec973bb357ae7f0430',
    'function.root': 'sha256:ba26a9c2b7e0ddc3ae2f258b08f940914b2d99a6a0925e64ca7fde806a8fad01',
    'intersect.function_function': 'sha256:989197f22defd4d2563965c73a5ada60e27bdb80430767ef03abbdb77c093830',
    'intersect.function_line': 'sha256:8f3df17ee8795b5fb33a8fd23825da54cec385892b7edf5975ca47ea61dbf4d6',
    'intersect.line_conic': 'sha256:5c8b43984d7edc2e1ab5cdfaff44c00b745b90a00f459e9607e1dc5c5e717bb6',
    'point.on_function': 'sha256:8f5a007b4941c0d2dad142edf43098aba9af98e4401cb6aa56f77440fdb933f9',
}
RECORD_FIELDS = {
    'op', 'status', 'since', 'inputs', 'params', 'outputs', 'branch', 'undefined', 'checks',
    'orientation', 'pathParam', 'stepKind', 'phrases', 'math', 'signatureHash',
}


def test_version():
    assert native.__registry_version__ == '1.17'
    assert registry().version == '1.17'
    assert json.loads((OPS_DIR / 'INDEX.json').read_text())['registryVersion'] == '1.17'


def test_ops_and_files():
    reg = registry()
    assert {k for k, v in reg.ops.items() if v['since'] == '1.17'} == GGB_OPS
    assert set(reg.ops) == ALL_OPS | {'text.block'}
    assert set(reg.groups) == {'image', 'point', 'line', 'circle', 'intersect', 'polygon', 'number', 'angle', 'mark',
                               'arc', 'measure', 'transform', 'text', 'triangle', 'locus', 'function', 'conic',
                               'region', 'function_analysis', 'tangency', 'conic_elements'}
    for name in ('_types', '_policies', '_reasons', '_numeric', 'INDEX'):
        assert (OPS_DIR / f'{name}.json').is_file()


def test_l0_records_unchanged():
    reg = registry()
    for op, digest in L0_HASHES.items():
        assert reg.get(op)['signatureHash'] == digest
        assert reg.index['ops'][op] == digest
        assert reg.get(op)['since'] == '1.0'
    for op, digest in L1_HASHES.items():
        assert reg.get(op)['signatureHash'] == digest
        assert reg.index['ops'][op] == digest
        assert reg.get(op)['since'] == '1.1'
    for op, digest in L2A1_HASHES.items():
        assert reg.get(op)['signatureHash'] == digest
        assert reg.index['ops'][op] == digest
        assert reg.get(op)['since'] == '1.2'
    assert set(L2A1_HASHES) == L2A1_OPS
    for op, digest in L2A2_HASHES.items():
        assert reg.get(op)['signatureHash'] == digest
        assert reg.index['ops'][op] == digest
        assert reg.get(op)['since'] == '1.3'
    assert set(L2A2_HASHES) == L2A2_OPS
    assert set(REGISTRY_1_4_HASHES) == L2A4_OPS | L2A5_OPS
    for op, digest in REGISTRY_1_4_HASHES.items():
        assert reg.get(op)['signatureHash'] == digest
        assert reg.index['ops'][op] == digest
        assert reg.get(op)['since'] == '1.4'


def test_registry_1_5_and_1_6_signatures_stay_frozen():
    reg = registry()
    for version, hashes in (('1.5', REGISTRY_1_5_HASHES), ('1.6', REGISTRY_1_6_HASHES)):
        assert {op for op, record in reg.ops.items() if record['since'] == version} == set(hashes)
        for op, digest in hashes.items():
            assert signature_hash(reg.get(op)) == reg.index['ops'][op] == digest
    assert {op for op, record in reg.ops.items() if record['since'] == '1.7'} == SCHOOL_B_OPS
    assert {op for op, record in reg.ops.items() if record['since'] == '1.8'} == MEET_OPS | MARK_18_OPS
    assert {op for op, record in reg.ops.items() if record['since'] == '1.10'} == EXPRESSION_OPS | LOCUS_OPS


@pytest.mark.parametrize('op', sorted(ALL_OPS))
def test_record_fields(op):
    record = registry().get(op)
    assert RECORD_FIELDS <= set(record) <= RECORD_FIELDS | {'free', 'inputSets', 'moduleGroup', 'helper'}
    assert record['status'] == ('beta' if op in ('ray.by_vector', 'angle.between_vectors', 'intersect.nearest')
                                or op in GGB_OPS or op in G2_OPS or op in MEET_OPS or op in MARK_18_OPS or op in REGION_OPS
                                or op in EXPRESSION_OPS or op in LOCUS_OPS or op in FUNCTION_ANALYSIS_OPS or op in TANGENCY_OPS or op in CONIC_ELEMENTS_OPS else 'stable')
    if op not in ('point.on_ggb_product', 'image.by_corners', 'function.from_graph', 'point.on_ggb_locus', 'point.on_ggb_conic', 'point.projection', 'number.free', 'mark.equal_segments', 'mark.equal_angles',
                  'polygon.vertex', 'polygon.regular', 'polygon.regular_ggb', 'polygon.regular_center', 'number.angle',
                  'number.bounded', 'number.bounded_angle', 'text.free', 'function.expr', 'function.root', 'function.extremum',
                  'intersect.function_function', 'intersect.function_line', 'line.common_tangents', 'triangle.cevian',
                  'intersect.function_conic', 'mark.parallel', 'function.area_between',
                  'function.roots_polynomial', 'function.extrema_polynomial',
                  'function.roots_interval', 'function.extrema_interval',
                  'line.tangents_from_point_conic', 'line.tangents_parallel_conic',
                  'conic.directrices', 'conic.asymptotes'):
        assert record['params'] == []
    for param in record['params']:
        assert {'slot', 'type', 'unit', 'text'} <= set(param) <= {'slot', 'type', 'unit', 'optional',
                                                                   'default', 'text'}
        assert param['type'] == ('string' if op == 'line.common_tangents' and param['slot'] == 'kind' else 'number')
    branch = record['branch']
    assert branch is None or (set(branch) >= {'policy', 'slots', 'text'}
                              and branch['policy'] in registry().policies)
    if op in L0_OPS:
        assert branch is None and record['pathParam'] is None
    assert (record['pathParam'] is not None) == (op in ('point.on_path', 'point.on_ggb_line', 'point.on_ggb_conic', 'point.on_ggb_locus', 'point.on_ggb_product'))
    assert record['math'] == f'docs/native/ops/{op}.md'
    assert (REPO_ROOT / record['math']).is_file()
    assert set(record['phrases']) == {'ru'}
    for check in record['checks']:
        assert set(check) == {'id', 'text'}
    for reason in record['undefined']:
        assert reason in registry().reasons


def test_contract_table():
    """The slot table of the plan (§4): inputs, outputs, reasons, checks."""
    reg = registry()

    def summary(op):
        r = reg.get(op)
        return ([(i['slot'], i['type'], i.get('list', False), i.get('min')) for i in r['inputs']],
                [(o['slot'], o['type'], o.get('repeat')) for o in r['outputs']],
                r['undefined'], [c['id'] for c in r['checks']], r.get('free'))

    assert summary('point.free') == ([], [('point', 'point', None)], [], [], {'kind': 'point'})
    assert summary('segment.by_points') == (
        [('a', 'point', False, None), ('b', 'point', False, None)], [('segment', 'segment', None)],
        ['upstream'], ['ends'], None)
    assert summary('line.by_points') == (
        [('a', 'point', False, None), ('b', 'point', False, None)], [('line', 'line', None)],
        ['coincident_points', 'upstream'], ['through_a', 'through_b'], None)
    assert summary('circle.center_point') == (
        [('center', 'point', False, None), ('through', 'point', False, None)], [('circle', 'circle', None)],
        ['nonpositive_radius', 'upstream'], ['through_on_circle'], None)
    assert summary('point.midpoint') == (
        [('a', 'point', False, None), ('b', 'point', False, None)], [('point', 'point', None)],
        ['upstream'], ['equidistant', 'collinear'], None)
    assert summary('intersect.line_line') == (
        [('first', 'linear', False, None), ('second', 'linear', False, None)], [('point', 'point', None)],
        ['parallel', 'coincident', 'outside_part', 'zero_length', 'upstream'], ['incident_both'], None)
    assert summary('polygon.by_points') == (
        [('vertices', 'point', True, 3)], [('polygon', 'polygon', None), ('side', 'segment', 'vertices')],
        ['upstream'], ['sides_match'], None)
    assert summary('ray.by_points') == (
        [('origin', 'point', False, None), ('through', 'point', False, None)], [('ray', 'ray', None)],
        ['coincident_points', 'upstream'], ['origin', 'through'], None)
    assert reg.get('ray.by_points')['orientation'] == 'origin_to_through'
    two_points = [('first', 'point', None), ('second', 'point', None)]
    assert summary('intersect.line_circle') == (
        [('line', 'linear', False, None), ('circle', 'circular', False, None)], two_points,
        ['no_intersection', 'outside_part', 'zero_length', 'upstream'], ['on_both'], None)
    assert summary('intersect.circle_circle') == (
        [('first', 'circular', False, None), ('second', 'circular', False, None)], two_points,
        ['no_intersection', 'concentric', 'coincident', 'upstream'], ['on_both'], None)
    assert summary('intersect.other_than') == (
        [('first', 'curve', False, None), ('second', 'curve', False, None), ('known', 'point', False, None)],
        [('point', 'point', None)],
        ['branch_absent', 'no_intersection', 'parallel', 'coincident', 'concentric', 'outside_part',
         'zero_length', 'upstream'], ['on_both'], None)
    assert summary('point.on_path') == (
        [('path', 'path', False, None)], [('point', 'point', None)], ['upstream'], ['on_path'],
        {'kind': 'pathParameter'})
    assert reg.get('point.on_path')['pathParam'] == 'carrier/v1'
    branches = {op: reg.get(op)['branch'] for op in L1_OPS}
    assert branches['ray.by_points'] is None
    assert branches['intersect.line_circle']['policy'] == 'line_param_order'
    assert branches['intersect.line_circle']['slots'] == ['first', 'second']
    assert branches['intersect.circle_circle']['policy'] == 'circle_side'
    assert branches['intersect.other_than']['policy'] == 'other_than'
    assert branches['intersect.other_than']['slots'] == ['point']
    assert reg.families == {     # registry 1.4 adds arc, sector, polyline and two families
        'linear': ['line', 'segment', 'ray'],
        'conic_section': ['circle', 'conic'],
        'circular': ['circle', 'arc'],
        'curve': ['line', 'segment', 'ray', 'circle', 'arc', 'conic', 'function'],    # 1.8: conic, function
        'path': ['line', 'segment', 'ray', 'circle', 'polygon', 'arc', 'sector', 'circlesegment', 'polyline',
                 'conic', 'function', 'locus'],                                               # locus since 1.10
        'round': ['circle', 'arc', 'sector', 'circlesegment'],
        'vertexed': ['segment', 'polyline', 'polygon'],
        'measurable': ['segment', 'vector', 'polyline', 'arc'],
        'bounded': ['polygon', 'circle', 'sector', 'circlesegment', 'region'],     # 1.9: region
        'figure': ['point', 'line', 'segment', 'ray', 'circle', 'polygon', 'arc', 'sector', 'circlesegment', 'polyline'],
        'transformable': ['point', 'segment', 'ray', 'line', 'vector', 'circle', 'arc', 'sector', 'circlesegment', 'polygon', 'conic'],
        'insertable': ['number', 'point'],
        'locus_driver': ['point', 'number'],      # registry 1.5
        'conical': ['conic', 'circle', 'arc'],     # registry 1.8
        'straight': ['line', 'segment', 'ray', 'vector'],     # registry 1.8: mark.parallel
        'limit': ['number', 'point'],              # registry 1.9
        'graph_bound': ['function', 'line'],
        'contour': ['polygon', 'circle', 'sector', 'circlesegment'],
        'operand': ['number', 'point', 'vector', 'function'],     # registry 1.10: typed expressions
    }
    assert reg.accepts('linear', 'ray') and not reg.accepts('circular', 'ray')


def test_contract_table_l2a1():
    """The slot table of the L2 plan (§3.1): inputs, params, outputs, reasons, checks."""
    reg = registry()

    def summary(op):
        r = reg.get(op)
        return ([(i['slot'], i['type']) for i in r['inputs']],
                [(p['slot'], p.get('unit'), p.get('optional', False), p.get('default')) for p in r['params']],
                [(o['slot'], o['type']) for o in r['outputs']],
                r['undefined'], [c['id'] for c in r['checks']], r.get('free'), r['orientation'])

    pl = [('point', 'point'), ('base', 'linear')]
    assert summary('point.projection') == (
        pl, [('strict', None, True, 0)], [('foot', 'point')],
        ['zero_length', 'outside_part', 'invalid_parameter', 'upstream'], ['on_carrier', 'perpendicular'],
        None, None)
    assert summary('line.parallel') == (
        pl, [], [('line', 'line')], ['zero_length', 'upstream'], ['through_point', 'parallel'], None,
        'carrier_dir')
    assert summary('line.perpendicular') == (
        pl, [], [('line', 'line')], ['zero_length', 'upstream'], ['through_point', 'perpendicular'], None,
        'carrier_dir_ccw90')
    assert summary('line.perpendicular_bisector') == (
        [('a', 'point'), ('b', 'point')], [], [('line', 'line')], ['coincident_points', 'upstream'],
        ['through_midpoint', 'perpendicular'], None, 'ab_ccw90')
    assert summary('line.angle_bisector') == (
        [('a', 'point'), ('vertex', 'point'), ('b', 'point')], [], [('line', 'line')],
        ['coincident_points', 'upstream'], ['through_vertex', 'equal_angles'], None, 'into_angle')
    assert summary('vector.by_points') == (
        [('a', 'point'), ('b', 'point')], [], [('vector', 'vector')], ['upstream'], ['ends'], None, 'a_to_b')
    assert summary('circle.center_radius') == (
        [('center', 'point'), ('radius', 'number')], [], [('circle', 'circle')],
        ['nonpositive_radius', 'upstream'], ['matches'], None, None)
    assert summary('circle.three_points') == (
        [('a', 'point'), ('b', 'point'), ('c', 'point')], [], [('circle', 'circle'), ('center', 'point')],
        ['collinear_points', 'upstream'], ['through_all'], None, None)
    assert summary('number.free') == (
        [], [('min', None, True, None), ('max', None, True, None), ('step', None, True, None)],
        [('number', 'number')], ['invalid_parameter'], [], {'kind': 'number'}, None)
    for op in L2A1_OPS:
        assert reg.get(op)['branch'] is None
        assert reg.get(op)['pathParam'] is None


def test_l2a1_types_and_frames():
    reg = registry()
    assert reg.types['vector']['value'] == {'a': 'length', 'b': 'length', 'length': 'length'}
    assert reg.types['number']['value'] == {'value': 'by_unit'}
    assert reg.number_units == {'scalar': 'scalar', 'length': 'length', 'area': 'area', 'angle': 'scalar',
                                'count': 'scalar'}
    frames = reg.paths['line']['frames']
    assert frames['line.parallel'] == {'origin': 'args.point', 'vector': 'value.dir'}
    for op in L2A1_OPS:          # new ops keep input and output slot names apart (phrases)
        record = reg.get(op)
        assert not {i['slot'] for i in record['inputs'] + record['params']} & {o['slot'] for o in record['outputs']}, op
    assert frames['line.perpendicular'] == {'origin': 'args.point', 'vector': 'value.dir'}
    assert frames['line.perpendicular_bisector'] == {'origin': 'mid(args.a, args.b)', 'vector': 'value.dir'}
    assert frames['line.angle_bisector'] == {'origin': 'args.vertex', 'vector': 'value.dir'}
    for op in frames:
        assert op == '*' or op in reg.ops


def test_contract_table_l2a2():
    """The slot table of the L2 plan (§4.1, registry 1.3)."""
    reg = registry()

    def summary(op):
        r = reg.get(op)
        return ([(i['slot'], i['type'], i.get('list', False), i.get('min')) for i in r['inputs']],
                [(p['slot'], p.get('unit'), p.get('optional', False), p.get('default')) for p in r['params']],
                [(o['slot'], o['type']) for o in r['outputs']],
                r['undefined'], [c['id'] for c in r['checks']], r['orientation'], r['stepKind'])

    avb = [('a', 'point', False, None), ('vertex', 'point', False, None), ('b', 'point', False, None)]
    count = [('count', 'count', True, 1)]
    assert summary('angle.by_points') == (
        avb, [], [('angle', 'angle')], ['coincident_points', 'upstream'], ['sides'], 'ccw_from_a', 'angle')
    assert summary('mark.equal_segments') == (
        [('segments', 'segment', True, 2)], count, [('mark', 'mark')], ['invalid_parameter', 'upstream'],
        ['equal'], None, 'mark')
    assert summary('mark.equal_angles') == (
        [('angles', 'angle', True, 2)], count, [('mark', 'mark')], ['invalid_parameter', 'upstream'],
        ['equal'], None, 'mark')
    assert summary('mark.right_angle') == (
        avb, [], [('mark', 'mark')], ['coincident_points', 'upstream'], ['right'], None, 'mark')
    assert summary('mark.parallel') == (
        [('lines', 'straight', True, 2)], count, [('mark', 'mark')], ['invalid_parameter', 'upstream'],
        ['parallel'], None, 'mark')
    assert summary('circle.incircle') == (
        [('a', 'point', False, None), ('b', 'point', False, None), ('c', 'point', False, None)], [],
        [('circle', 'circle'), ('center', 'point'), ('touch_a', 'point'), ('touch_b', 'point'),
         ('touch_c', 'point')],
        ['collinear_points', 'upstream'], ['tangent_sides'], None, 'incircle')
    for op in L2A2_OPS:
        record = reg.get(op)
        assert record['branch'] is None and record['pathParam'] is None and 'free' not in record
        assert not {i['slot'] for i in record['inputs'] + record['params']} & {o['slot'] for o in record['outputs']}, op


def test_l2a2_types():
    reg = registry()
    assert reg.types['angle']['value'] == {'vertex': 'length', 'a0': 'scalar', 'a1': 'scalar', 'size': 'scalar'}
    assert reg.types['mark']['value'] == {}
    assert reg.mark_kinds == {'equal_segments': 'mark.equal_segments', 'equal_angles': 'mark.equal_angles',
                              'right_angle': 'mark.right_angle', 'parallel': 'mark.parallel'}
    assert 'angle' not in reg.families['path'] and 'mark' not in reg.families['path']
    from animageo.native.kernel.values import compare_values

    def tol(kind):
        return {'length': 1e-9, 'scalar': 1e-9}[kind]

    a = {'vertex': [0.0, 0.0], 'a0': 0.0, 'a1': 1.0, 'size': 1.0}
    assert compare_values(reg.types['angle'], a, dict(a, a0=1e-12), tol) == []
    assert compare_values(reg.types['angle'], a, dict(a, size=1.1), tol)
    m = {'kind': 'equal_segments', 'count': 1}
    assert compare_values(reg.types['mark'], m, dict(m), tol) == []
    assert compare_values(reg.types['mark'], m, dict(m, count=2), tol) == ["value.count: expected 1, got 2"]
    assert compare_values(reg.types['mark'], m, dict(m, kind='equal_angles'), tol)


def test_registry_problems_catch_bad_mark_kinds(tmp_path):
    copy_dir = tmp_path / 'v1'
    shutil.copytree(OPS_DIR, copy_dir)
    types = json.loads((copy_dir / '_types.json').read_text())
    types['markKinds']['arrow'] = 'mark.arrow'
    types['markKinds']['angle'] = 'angle.by_points'
    (copy_dir / '_types.json').write_text(json.dumps(types))
    from animageo.native.registry import _load
    problems = registry_problems(_load(copy_dir))
    assert "mark kind 'arrow': 'mark.arrow' is not an operation with a mark output" in problems
    assert "mark kind 'angle': 'angle.by_points' is not an operation with a mark output" in problems


def test_registry_problems_catch_bad_params(tmp_path):
    copy_dir = tmp_path / 'v1'
    shutil.copytree(OPS_DIR, copy_dir)
    point = json.loads((copy_dir / 'point.json').read_text())
    projection = next(r for r in point if r['op'] == 'point.projection')
    projection['params'][0]['type'] = 'point'
    del projection['params'][0]['optional']
    (copy_dir / 'point.json').write_text(json.dumps(point))
    number = json.loads((copy_dir / 'number.json').read_text())
    number[0]['params'][0]['default'] = 'low'
    number[0]['params'][1]['optional'] = False          # a required param without a default is fine
    (copy_dir / 'number.json').write_text(json.dumps(number))
    from animageo.native.registry import _load
    problems = registry_problems(_load(copy_dir))
    assert "point.projection: param 'strict' must have type 'number' or 'string'" in problems
    assert "point.projection: param 'strict' is required and has a default" in problems
    assert "number.free: param 'min' default must be a number" in problems
    assert not any("'max'" in p for p in problems)
    assert any(p.startswith('INDEX.json') for p in problems)


def test_types_and_policies_catalogs():
    reg = registry()
    assert reg.types['ray']['value'] == {'origin': 'length', 'dir': 'scalar'}
    assert set(reg.policies) == {'valid_ray_order', 'single', 'line_param_order', 'circle_side', 'other_than',
                                 'tangent_side', 'bisector_kind', 'vertex_index', 'sector_sides', 'nearest_to',
                                 'roots_ascending', 'conic_axis_order', 'first_curve_order', 'distinct_roots_ascending',
                                 'polar_contacts_descending', 'oriented_conic_support', 'conic_directrix_order',
                                 'conic_asymptote_order', 'conic_normal_ccw', 'conic_asymptote_frame'}
    assert set(reg.paths) == set(reg.families['path'])
    kinds = {'segment': 'affine', 'line': 'affine', 'ray': 'affine', 'circle': 'angle', 'polygon': 'perimeter',
             'arc': 'arc', 'sector': 'sector', 'circlesegment': 'circlesegment', 'polyline': 'polyline',
             'conic': 'conic', 'function': 'graph', 'locus': 'locus'}     # registry 1.10
    assert {t: reg.paths[t]['kind'] for t in reg.paths} == kinds
    assert reg.paths['segment']['default'] == 0.5 and reg.paths['line']['default'] == 0.5
    assert reg.paths['circle']['default'] == math.pi / 4
    for type_, entry in reg.paths.items():
        lo, hi = entry['min'], entry['max']
        assert lo is None or entry['default'] >= lo
        assert not isinstance(hi, (int, float)) or entry['default'] <= hi
        if entry['kind'] == 'affine':
            assert '*' in entry['frames']
            for frame in entry['frames'].values():
                assert set(frame) == {'origin', 'vector'}


def test_registry_problems_catch_bad_catalogs(tmp_path):
    copy_dir = tmp_path / 'v1'
    shutil.copytree(OPS_DIR, copy_dir)
    types = json.loads((copy_dir / '_types.json').read_text())
    types['families']['path'].append('spiral')
    del types['paths']['ray']
    (copy_dir / '_types.json').write_text(json.dumps(types))
    line = json.loads((copy_dir / 'line.json').read_text())
    next(r for r in line if r['op'] == 'ray.by_points')['since'] = '1.18'
    (copy_dir / 'line.json').write_text(json.dumps(line))
    from animageo.native.registry import _load
    problems = registry_problems(_load(copy_dir))
    assert "family 'path': unknown type 'spiral'" in problems
    assert "path type 'ray' has no entry in _types.json paths" in problems
    assert any(p.startswith("ray.by_points: since '1.18'") for p in problems)


def test_implementations_both_ways():
    reg = registry()
    assert set(IMPLEMENTATIONS) == set(reg.ops)
    declared = {(op, c['id']) for op, r in reg.ops.items() for c in r['checks']}
    assert set(CHECKS) == declared


def test_signature_hash_is_stable():
    record = registry().get('point.midpoint')
    assert signature(record) == {
        'op': 'point.midpoint',
        'inputs': [{'slot': 'a', 'type': 'point', 'list': False, 'min': None},
                   {'slot': 'b', 'type': 'point', 'list': False, 'min': None}],
        'params': [],
        'outputs': [{'slot': 'point', 'type': 'point', 'repeat': None}],
        'free': None, 'branch': None, 'orientation': None, 'pathParam': None,
    }
    assert signature_hash(record) == record['signatureHash']
    # descriptive fields are outside the hash
    changed = dict(record, phrases={'ru': 'другое'}, checks=[], status='beta', math='x.md')
    assert signature_hash(changed) == record['signatureHash']
    assert signature_hash(dict(record, orientation='a_to_b')) != record['signatureHash']
    # explicit defaults hash like omitted ones
    explicit = dict(record, inputs=[dict(i, list=False) for i in record['inputs']])
    assert signature_hash(explicit) == record['signatureHash']


def test_index_is_up_to_date():
    assert registry_problems() == []
    assert registry().index == build_index()
    assert write_index(check=True) == []


def test_write_index_refreshes_a_copy(tmp_path):
    copy_dir = tmp_path / 'v1'
    shutil.copytree(OPS_DIR, copy_dir)
    point = json.loads((copy_dir / 'point.json').read_text())
    point[0]['signatureHash'] = 'sha256:stale'
    point[0]['outputs'][0]['slot'] = 'p'
    (copy_dir / 'point.json').write_text(json.dumps(point, ensure_ascii=False, indent=2) + '\n')
    assert write_index(copy_dir, check=True) == ['point.json', 'INDEX.json']
    assert write_index(copy_dir) == ['point.json', 'INDEX.json']
    assert write_index(copy_dir, check=True) == []
    index = json.loads((copy_dir / 'INDEX.json').read_text())
    assert index['ops']['point.free'] != registry().index['ops']['point.free']
    assert index['ops']['point.midpoint'] == registry().index['ops']['point.midpoint']


def test_cli_registry_index_check():
    proc = subprocess.run([sys.executable, '-m', 'animageo.native', 'registry', 'index', '--check'],
                          cwd=REPO_ROOT, capture_output=True, text=True, timeout=120)
    assert proc.returncode == 0, proc.stdout + proc.stderr
    assert 'up to date' in proc.stdout


def test_numeric_catalog():
    numeric = registry().numeric
    assert numeric['tolerances'] == {
        'decide': {'length': 1e-10, 'scalar': 1e-10},
        'check': {'passed': 1e-9, 'failed': 1e-6},
        'parity': {'length': 1e-9, 'area': 1e-9, 'scalar': 1e-9},
    }
    assert numeric['generator']['decisionMargin'] == 1000
    assert numeric['defaultBounds'] == [-10, -10, 10, 10]


def test_reasons_catalog_states():
    reasons = registry().reasons
    assert reasons['upstream']['state'] == 'inherited'
    assert {reasons[r]['state'] for r in ('unknown_op', 'newer_registry')} == {'unsupported'}
    assert {reasons[r]['state'] for r in ('schema', 'dangling_ref', 'cycle', 'type_mismatch', 'internal')} == {'error'}
    for op in registry().ops.values():
        for reason in op['undefined']:
            if reason == 'unsupported_signature':          # registry 1.5: locus.of_point
                assert reasons[reason]['state'] == 'unsupported'
                continue
            assert reasons[reason]['state'] in ('undefined', 'inherited')


# ── number literals in a family slot (registry 1.9) ──────────────────────

def test_number_literal_families():
    reg = registry()
    assert reg.number_literal_since == {'limit': '1.9'}
    assert reg.takes_number_literal('number', '1.0') and reg.takes_number_literal('number', None)
    assert reg.takes_number_literal('limit', '1.9') and reg.takes_number_literal('limit', '1.11')
    assert not reg.takes_number_literal('limit', '1.8')
    assert not reg.takes_number_literal('limit', None)
    for family in ('locus_driver', 'insertable'):          # a family with number, not listed
        assert 'number' in reg.families[family]
        assert not reg.takes_number_literal(family, '1.9')


def test_registry_problems_catch_bad_number_literal_families(tmp_path):
    copy_dir = tmp_path / 'v1'
    shutil.copytree(OPS_DIR, copy_dir)
    types = json.loads((copy_dir / '_types.json').read_text())
    types['numberLiteralSince'] = {'limit': '1.18', 'curve': '1.9', 'spiral': '1.9'}
    (copy_dir / '_types.json').write_text(json.dumps(types))
    from animageo.native.registry import _load
    problems = registry_problems(_load(copy_dir))
    assert "numberLiteralSince 'limit': since '1.18' is not a registry version" in problems
    assert "numberLiteralSince 'curve': the family has no member 'number'" in problems
    assert "numberLiteralSince 'spiral': the family has no member 'number'" in problems


def _locus_with_literal_mover(version):
    doc = json.loads((SCENES_DIR / 'locus_number.json').read_text())['document']
    doc['operationRegistryVersion'] = version
    doc['operations']['op_g']['args']['mover'] = {'kind': 'number', 'value': 1}
    return doc


@pytest.mark.parametrize('version', ['1.5', '1.9'])
def test_locus_mover_takes_no_number_literal(version):
    # locus_driver holds number but is no literal family: as before registry 1.9
    doc = _locus_with_literal_mover(version)
    issues = [i for i in native.validate(doc) if i.severity == 'error']
    assert [(i.code, i.path) for i in issues] == [('type_mismatch', '/operations/op_g/args/mover')]
    rec = native.evaluate(doc).elements['g']
    assert (rec['state'], rec['reason']) == ('error', 'type_mismatch'), rec


def _area_with_literal_limits(version):
    d = DocBuilder('area_literal', registry_version=version)
    d.op('op_f', 'function.expr', {'expr': {'kind': 'expr', 'ast': {'var': 'x'}},
                                   'refs': {'kind': 'list', 'items': []}}, [('function', 'f', 'function')])
    d.op('op_S', 'function.area_between', {'first': ref('f'), 'a': num(0), 'b': num(2)},
         [('region', 'S', 'region')])
    return d.doc


def test_limit_literal_needs_registry_1_9():
    rec = native.evaluate(_area_with_literal_limits('1.9')).elements['S']
    assert rec['state'] == 'defined' and rec['value']['area'] == pytest.approx(2.0, abs=1e-12)
    assert not [i for i in native.validate(_area_with_literal_limits('1.9')) if i.severity == 'error']
    doc = _area_with_literal_limits('1.8')                 # a literal in a limit slot: as before 1.9
    codes = sorted((i.code, i.path) for i in native.validate(doc) if i.severity == 'error')
    assert codes == [('needs_newer_registry', '/operations/op_S/op'),
                     ('type_mismatch', '/operations/op_S/args/a'),
                     ('type_mismatch', '/operations/op_S/args/b')]
    rec = native.evaluate(doc).elements['S']
    assert (rec['state'], rec['reason']) == ('error', 'type_mismatch'), rec


# ── typed expression slots (registry 1.10) ───────────────────────────────

def test_result_enters_the_signature_only_when_set():
    from animageo.native.registry import signature, signature_hash
    record = copy.deepcopy(registry().get('number.expression'))
    plain = signature_hash(record)
    assert 'result' not in signature(record)['inputs'][0]
    record['inputs'][0]['result'] = 'vec'
    assert signature(record)['inputs'][0]['result'] == 'vec'
    assert signature_hash(record) != plain
    record['inputs'][0]['result'] = None              # absent and null alike: the old hash
    assert signature_hash(record) == plain


def test_registry_problems_catch_bad_results(tmp_path):
    copy_dir = tmp_path / 'v1'
    shutil.copytree(OPS_DIR, copy_dir)
    number = json.loads((copy_dir / 'number.json').read_text())
    record = next(r for r in number if r['op'] == 'number.expression')
    record['inputs'][0]['result'] = 'matrix'
    record['inputs'][1]['result'] = 'num'
    function = json.loads((copy_dir / 'function.json').read_text())
    next(r for r in function if r['op'] == 'function.expr')['inputs'][0]['result'] = 'num'
    (copy_dir / 'number.json').write_text(json.dumps(number))
    (copy_dir / 'function.json').write_text(json.dumps(function))
    from animageo.native.registry import _load
    problems = registry_problems(_load(copy_dir))
    assert "number.expression: input 'expr' has the result 'matrix' (one of num, vec)" in problems
    assert "number.expression: input 'refs' has a result but is not an expr slot" in problems
    assert "function.expr: input 'expr' has both vars and a result" in problems


def test_registry_signatures_through_1_10_stay_frozen():
    frozen = json.loads((NATIVE_DIR.parents[1] / 'tests/native/registry_frozen_1_10.json').read_text())['ops']
    reg = registry()
    assert {op for op, record in reg.ops.items() if tuple(map(int, record['since'].split('.'))) <= (1, 10)} == set(frozen)
    for op, digest in frozen.items():
        assert signature_hash(reg.get(op)) == reg.index['ops'][op] == digest
