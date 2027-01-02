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
  group: test-report-${{ github.event.check_run.head_sha }}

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

The sentences about each test come from `summary` in `tests/main.fmf`.
Pull request artifacts are a GitHub preview and may change.
