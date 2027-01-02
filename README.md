# Packit test report

A GitHub Action that turns the [Packit](https://packit.dev) builds and tests of a
pull request into one page, in the pull request's Artifacts tab: what broke, where,
what was tested, and a link to each log.

Add `.github/workflows/test-report.yml` to the default branch:

```yaml
name: Test report

on:
  check_run:
    types: [completed]

permissions:
  checks: read
  contents: read
  pull-requests: write

concurrency:
  group: test-report-${{ github.event.check_run.app.slug }}-${{ github.event.check_run.head_sha }}

jobs:
  publish:
    if: github.event.check_run.app.slug == 'packit-as-a-service'
    runs-on: ubuntu-latest
    timeout-minutes: 10
    steps:
      - uses: wehagy/packit-test-report@COMMIT
```

The workflow always runs from the default branch, never from the pull request. Its
result is not a check of the pull request, so it cannot hold a merge.

## What it reads

| In your repository | On the page |
|---|---|
| Packit jobs `copr_build` and `tests` for pull requests | the machines, and whether each one passed |
| [beakerlib](https://github.com/beakerlib/beakerlib) phases (`rlPhaseStartTest "Window"`) | the steps of a test. A test without phases is shown as one step |
| `summary` of each test in `tests/main.fmf` | the sentence about the test |
| `rlLogWarning "SKIP: the reason"` in a phase | the step is shown as skipped, not as passed |
| `rlFileSubmit window.png` | the screenshots, in the order the log names them. They are shown as they are: trim them in the test |
| a `tests` job with `identifier: fedora-review` that leaves a `review.json` | the Fedora packaging rules |

Everything is optional except the Packit jobs.

## When there is no new page

An answer that cannot be read or understood stops the workflow, and the pull request
keeps its previous page: no page is better than a wrong one. The page names its commit
and time. If a service was down, run the failed workflow again.

## Changing it

`collect.py` reads GitHub, Packit and Testing Farm and writes one JSON, which it explains
at the top. `render.py` turns that JSON into the page, without network. `publish.sh` joins
them and publishes. Nothing to install: Python's standard library, `gh` and `jq`.

```sh
python3 -m unittest discover tests
```

Pull request artifacts are a GitHub preview and may change.
