# Contributing

A good parser change starts with a short log that demonstrates a wrong result.

## Reproduce a failure

1. Replace private paths, tokens, hostnames and identifying data with placeholders. Keep the line breaks and runner annotations that trigger the behavior.
2. Run `gha-log-parser --from-log-file sample.log --pretty`. Include the incorrect field and the value you expected in your report.
3. Add a regression test in `tests/test_parser.py`. Use `tests/test_cli.py` for command-line behavior and `tests/test_github_api.py` for mocked GitHub responses.

Keep tests offline. The test suite needs no live credentials or failed workflow runs.

## Check a change

Use Python 3.10 or later in a virtual environment at the repository root.

```sh
python -m pip install -e ".[dev]"
python -m pytest -q
python -m pylint gh_actions_log_parser tests
gha-log-parser --from-log-file examples/failed-job.log --pretty
```

The last command should match [examples/summary.json](examples/summary.json). If the output contract changes, explain the effect on downstream scripts in the pull request and update the example and README together.
