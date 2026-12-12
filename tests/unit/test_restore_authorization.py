"""Fixed existing source gate is the only authorization-child effect."""

from unittest.mock import patch

import pytest

from scripts.release_lib import drill_authorization as authorization
from scripts.release_lib.gates import SourceGate


@pytest.mark.parametrize("args", [[], ["x"], ["a" * 40, "extra"], ["https://example.invalid"]])
def test_invalid_fixed_entry_never_reaches_network_gate(args):
    with (
        patch.object(authorization.sys, "argv", ["fixed", *args]),
        patch.object(authorization, "SourceGate", autospec=SourceGate) as gate,
    ):
        if len(args) != 1:
            assert authorization.main() == 2
        else:
            with pytest.raises(ValueError):
                authorization.main()
    gate.assert_not_called()


def test_exact_source_goes_through_existing_shipping_gate_without_caller_url():
    source = "a" * 40
    with (
        patch.object(authorization.sys, "argv", ["fixed", source]),
        patch.object(authorization, "SourceGate", autospec=SourceGate) as gate,
    ):
        assert authorization.main() == 0
    gate.return_value.shipping.assert_called_once_with(source)
