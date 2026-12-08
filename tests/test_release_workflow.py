"""The release workflow is the only path to PyPI. These checks keep its safety properties from
being weakened by accident: no stored secrets, pinned actions, and a real upload only for a
version tag, behind the protected "pypi" environment."""
import os
import re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def workflow():
    with open(os.path.join(ROOT, ".github", "workflows", "release.yml"), encoding="utf-8") as f:
        return f.read()


def jobs():
    """{job name: text of the job}, split on the two-space-indented job keys."""
    body = workflow().split("\njobs:\n", 1)[1]
    parts = re.split(r"^  ([\w-]+):\n", body, flags=re.M)
    return dict(zip(parts[1::2], parts[2::2]))


def test_every_action_is_pinned_to_a_commit():
    uses = re.findall(r"uses:\s*(\S+)", workflow())
    assert len(uses) >= 8
    assert not [u for u in uses if not re.fullmatch(r"[\w./-]+@[0-9a-f]{40}", u)]


def test_no_stored_credentials():
    text = workflow()
    assert "secrets." not in text and "password" not in text.replace("No API token or password exists", "")
    assert "__token__" not in text


def test_default_permissions_are_read_only():
    head = workflow().split("\njobs:\n", 1)[0]
    assert re.search(r"^permissions:\n  contents: read\n", head, re.M)
    assert "write" not in head


def test_write_permissions_are_limited_to_the_jobs_that_need_them():
    expected = {"testpypi": ["id-token"],                                  # prove identity to TestPyPI
                "pypi": ["id-token"],                                      # prove identity to PyPI
                "github-release": ["contents", "id-token", "attestations"]}  # draft release, sign provenance
    for name, text in jobs().items():
        writes = re.findall(r"^\s+([\w-]+): write", text, re.M)
        assert writes == expected.get(name, []), name


def test_github_releases_are_only_drafted_and_only_after_an_upload():
    job = jobs()["github-release"]
    assert "needs.pypi.result == 'success' || needs.testpypi.result == 'success'" in job
    assert re.search(r"needs: \[build, pypi, testpypi\]", job)
    creates = re.findall(r"gh release create.*?(?=\n\s+(?:gh |grep |- name|$))", job, re.S)
    assert len(creates) == 2 and all("--draft" in c for c in creates)       # the maintainer publishes
    assert "--verify-tag" in creates[0] and "if: github.ref_type == 'tag'" in job
    assert "RELEASE_NOTES.md " not in job.replace("--notes-file assets/RELEASE_NOTES.md ", "")   # notes are text, not a file
    assert "gh release delete" in job.split("Rehearsal")[1]                 # rehearsal drafts are removed
    assert re.search(r'gh attestation verify "\$f" --repo "\$GITHUB_REPOSITORY" --source-ref "\$GITHUB_REF" \\\n'
                     r'\s+--signer-workflow "\$GITHUB_REPOSITORY/.github/workflows/release.yml"', job)


def test_real_upload_needs_a_version_tag_tests_and_the_protected_environment():
    job = jobs()["pypi"]
    assert "if: github.event_name == 'push' && github.ref_type == 'tag'" in job
    assert re.search(r"needs: \[test, build\]", job)
    assert re.search(r"environment:\n\s+name: pypi\b", job)
    assert "repository-url" not in job                       # the default index: the real PyPI
    build = jobs()["build"]
    assert '"$GITHUB_REF_NAME" != "v$VERSION"' in build and "git merge-base --is-ancestor" in build


def test_rehearsals_never_reach_the_real_index():
    job = jobs()["testpypi"]
    assert "if: github.ref_type != 'tag' && github.event_name != 'pull_request'" in job
    assert re.search(r"environment:\n\s+name: testpypi\b", job)
    assert "repository-url: https://test.pypi.org/legacy/" in job
    assert ".dev$((" in jobs()["build"]                      # rehearsal uploads are .devN versions


def test_triggers():
    head = workflow().split("\njobs:\n", 1)[0]
    assert re.search(r'^on:\n  pull_request:\n  workflow_dispatch:\n    inputs:\n      signed_tag:\n(?:        .*\n)+'
                     r'  push:\n    tags: \["v\*"\]\n', head, re.M)
    assert "branches" not in head and "pull_request_target" not in head and "schedule" not in head
