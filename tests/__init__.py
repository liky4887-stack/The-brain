# Makes `tests` an importable package so cross-test imports
# (e.g. `from tests.test_bom_explosion import ...`) resolve under
# plain `pytest` as well as `python -m pytest`. See README.
