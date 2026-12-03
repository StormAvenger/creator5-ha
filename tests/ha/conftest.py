"""Run real Home Assistant lifecycle code; replace only printer I/O."""

import pytest


@pytest.fixture(autouse=True)
def custom_integrations(enable_custom_integrations):
    """Enable loading this repository's integration in the HA fixture."""


def _sectioned(form, **values):
    """Options-form input: put each field in its section; omitted fields keep defaults."""
    result = {}
    for key, section in form["data_schema"].schema.items():
        names = {str(field) for field in section.schema.schema}
        result[str(key)] = {name: values.pop(name) for name in list(values) if name in names}
    assert not values, f"Not on the options form: {values}"
    return result


@pytest.fixture
def sectioned():
    return _sectioned
