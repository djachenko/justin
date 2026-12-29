# VK page checks

The `VK page contract` workflow checks the observed structure of event settings once a week and can also be started manually. It opens pages for reading and does not create events or invitation links. It checks the current page inventory, the priority block, comment controls, and the age restriction and RSS forms. A failure can mean that VK changed its interface, the session expired, or VK is unavailable. The test output identifies the failing check.

To enable the workflow, configure these repository settings in GitHub Actions:

- Variable `VK_TEST_EVENT_ID` — the numeric ID of an existing event accessible to the test account.
- Secret `VK_TEST_COOKIES` — a JSON array of Selenium-compatible cookies for an authenticated `vk.ru` session. Each entry must contain `name` and `value`. `domain`, `path`, `secure`, `httpOnly`, `expiry`, and `sameSite` are optional. Supply only cookies needed for the test account and keep them secret.

The runner is disposable. A session can expire or be rejected by VK when used from a different machine, even if its cookies are valid locally. In that case the secret needs to be renewed and the workflow rerun. Missing credentials fail the job. No page snapshots or browser profiles are uploaded as artifacts.

The workflow runs after it reaches the repository's default branch. For a local read-only run with an existing browser session, set `VK_TEST_EVENT_ID` and run:

```sh
python -m pytest -o addopts= --timeout=600 -q --tb=short --show-capture=no \
  tests/browser/test_selector_contract.py::test_settings_inventory_matches_catalog \
  tests/browser/test_selector_contract.py::TestObservedPageContracts \
  tests/browser/test_selector_contract.py::TestExtraStructure
```
