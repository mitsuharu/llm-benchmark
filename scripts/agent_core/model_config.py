"""Resolve role-specific model endpoints without exposing connection secrets."""
import re

from .client import validate_config

ROLES = {
    "single": ("single",),
    "pipeline": ("planner", "coder", "reviewer", "repair"),
    "independent": ("candidate-1", "candidate-2", "candidate-3", "selector"),
}
ALL_ROLES = {role for roles in ROLES.values() for role in roles}
IDENTIFIER = re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]{0,63}")
PUBLIC_FIELDS = ("model", "runtime", "runtime_version", "quantization",
                 "context_length", "temperature", "max_request_tokens", "host_id")


def validate_team_config(config):
    if not isinstance(config, dict):
        raise ValueError("config must be an object")
    if "models" not in config:
        return validate_config(config)
    if set(config) - {"models", "roles", "default_model"}:
        raise ValueError("unknown team configuration keys")
    models, roles = config["models"], config.get("roles", {})
    if not isinstance(models, dict) or not models or not isinstance(roles, dict):
        raise ValueError("invalid models or roles")
    for key, connection in models.items():
        if not isinstance(key,str) or not IDENTIFIER.fullmatch(key):
            raise ValueError("invalid model key")
        validate_config(connection)
    if not isinstance(config.get("default_model"),str) or config["default_model"] not in models:
        raise ValueError("default_model must refer to a model")
    for role, model in roles.items():
        if role not in ALL_ROLES or not isinstance(model,str) or model not in models:
            raise ValueError("invalid role assignment")
    return config


def connection_for_role(config, role):
    if "models" not in config:
        return "default", config
    roles = config.get("roles", {})
    # Repair uses the coder's connection unless deliberately overridden.
    key = roles.get(role)
    if key is None and role == "repair":
        key = roles.get("coder")
    key = key or config["default_model"]
    connection = config["models"][key]
    # Do not forward a shared default secret to independently configured hosts.
    return key, {**connection, "api_key_env": connection.get("api_key_env")}


def public_model(connection):
    return {**{k: connection.get(k) for k in PUBLIC_FIELDS},
            "include_usage":connection.get("include_usage",True)}


def public_configuration(config, orchestrator):
    role_models = {role:connection_for_role(config,role) for role in ROLES[orchestrator]}
    models = {key:public_model(connection) for key,connection in role_models.values()}
    roles = {role:value[0] for role,value in role_models.items()}
    return dict(model=next(iter(models.values())) if len(models)==1 else None,
                models=models, roles=roles, model_configuration_mode="flat" if "models" not in config else "team")
