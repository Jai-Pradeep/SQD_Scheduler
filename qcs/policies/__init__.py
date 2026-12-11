"""Policy registry by module name: get_policy("fixed", **params) imports qcs.policies.fixed and builds its POLICY.

To add a policy, create qcs/policies/<name>.py defining a class and `POLICY = ThatClass`. No edits to this file needed.
"""
from __future__ import annotations

import importlib

from qcs.types import Policy


def get_policy(name: str, **params) -> Policy:
    module = importlib.import_module(f"qcs.policies.{name}")
    policy = module.POLICY(**params)
    if not isinstance(policy, Policy):
        raise TypeError(f"qcs.policies.{name}.POLICY does not implement the Policy protocol")
    return policy
