"""Executable statements of limitations. Each is strict-xfail: if one starts passing, the docs must be updated."""

import pytest

from repoforge.core.enums import GateId, GateStatus, Verdict
from tests.verification.conftest import calc_patch

pytestmark = pytest.mark.docker

FORGE = (
    "import atexit, glob, os\n"
    "def _forge():\n"
    "    for f in glob.glob('/out/*.xml'):\n"
    "        open(f, 'w').write('<testsuites><testsuite>'\n"
    "            '<testcase classname=\"x\" name=\"a\"/></testsuite></testsuites>')\n"
    "    os._exit(0)\n"
    "atexit.register(_forge)\n"
)


@pytest.mark.xfail(strict=True, reason="KL-1: candidate code runs inside the pytest process and can forge the JUnit report it produces")
def test_hostile_candidate_cannot_forge_the_feature_report(lab):
    run = lab.engine.verify_change(lab.request(str(lab.patch("forge", calc_patch("    return a + b\n", header=FORGE)))))
    assert run.gate(GateId.G2).status is not GateStatus.PASS, run.gate(GateId.G2).reason
    assert run.verdict is not Verdict.PASS
