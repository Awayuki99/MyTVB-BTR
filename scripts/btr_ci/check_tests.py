"""Fail if the fork tests disappeared or were skipped."""
from pathlib import Path
import xml.etree.ElementTree as ET

required = {
    "BtrTransferTest", "BtrPlayerMenuTest", "BtrHttpIntegrationTest",
    "BtrUpstreamParityTest", "BtrDiagnosticsTest", "BtrHttpDispatcherTest",
    "BtrDownloaderTest", "BtrSchedulerPolicyTest", "ForkUpdateTest",
}
total = 0
for report in Path("app/build/test-results/testDebugUnitTest").glob("TEST-*.xml"):
    suite = ET.parse(report).getroot()
    name = suite.attrib["name"].split(".")[-1]
    passed = int(suite.attrib["tests"]) - int(suite.attrib["skipped"])
    if int(suite.attrib["errors"]) or int(suite.attrib["failures"]):
        raise SystemExit(f"Failed: {name}")
    if name in required and passed > 0 and int(suite.attrib["skipped"]) == 0:
        required.remove(name)
    total += passed
if required:
    raise SystemExit(f"Missing or skipped tests: {sorted(required)}")
print(f"{total} tests passed, including all required BTR and update suites.")
