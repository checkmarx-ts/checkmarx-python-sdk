"""Offline tests (no CxOne needed): lenient DTO parsing and 2xx status handling."""
import glob
import importlib
import os
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest

from CheckmarxPythonSDK.CxOne.KeycloakAPI import IdentityProvidersApi, GroupsApi
from CheckmarxPythonSDK.CxOne.KeycloakAPI.dto.IdentityProviderRepresentation import (
    IdentityProviderRepresentation,
)
from CheckmarxPythonSDK.CxOne.KeycloakAPI.dto.IdentityProviderMapperRepresentation import (
    IdentityProviderMapperRepresentation,
)
import CheckmarxPythonSDK.CxOne.KeycloakAPI.dto as dto_pkg


def _api(cls, status):
    api = cls.__new__(cls)
    api.base_url = "http://x"
    api.api_client = MagicMock()
    api.api_client.call_api.return_value = SimpleNamespace(status_code=status, json=lambda: {})
    return api


def test_idp_from_dict_ignores_unknown_fields():
    idp = IdentityProviderRepresentation.from_dict(
        {"alias": "saml", "providerId": "saml", "types": ["sso"], "brandNewField": 1}
    )
    assert idp.alias == "saml"


def test_all_keycloak_dtos_ignore_unknown_fields():
    pkg_dir = os.path.dirname(dto_pkg.__file__)
    tried = 0
    for path in glob.glob(os.path.join(pkg_dir, "*.py")):
        name = os.path.basename(path)[:-3]
        if name == "__init__":
            continue
        cls = getattr(importlib.import_module(f"{dto_pkg.__name__}.{name}"), name, None)
        if cls is None or not hasattr(cls, "__dataclass_fields__"):
            continue
        try:
            cls.from_dict({"someFieldFromANewerKeycloak": 1})
        except ValueError:
            pass  # legitimately missing a required field; that is not an unknown-field failure
        except TypeError as exc:
            assert "unexpected keyword" not in str(exc), f"{name}: {exc}"
        tried += 1
    assert tried > 50


@pytest.mark.parametrize("status", [200, 201, 204])
def test_post_mappers_success_for_any_2xx(status):
    api = _api(IdentityProvidersApi, status)
    assert api.post_mappers("r", "saml", IdentityProviderMapperRepresentation(name="m")) is True


@pytest.mark.parametrize("method,args", [
    ("post_instances", ("r", IdentityProviderRepresentation(alias="a"))),
    ("put_instance", ("r", "a", IdentityProviderRepresentation(alias="a"))),
    ("delete_instance", ("r", "a")),
])
def test_idp_mutations_true_on_201_204(method, args):
    for status in (201, 204):
        assert getattr(_api(IdentityProvidersApi, status), method)(*args) is True
