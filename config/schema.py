"""JSON Schema definitions for policy configuration validation."""

POLICY_SCHEMA = {
    "$schema": "http://json-schema.org/draft-07/schema#",
    "type": "object",
    "required": ["departments", "escalation"],
    "additionalProperties": False,
    "properties": {
        "departments": {
            "type": "object",
            "additionalProperties": {
                "type": "object",
                "additionalProperties": {
                    "type": "object",
                    "additionalProperties": False,
                    "patternProperties": {
                        "^(low|medium|high|critical)$": {
                            "type": "object",
                            "required": ["timeout_minutes", "strategy"],
                            "additionalProperties": False,
                            "properties": {
                                "timeout_minutes": {
                                    "type": "integer",
                                    "minimum": 1,
                                    "maximum": 10080,  # max 1 week
                                },
                                "strategy": {
                                    "type": "string",
                                    "enum": ["pass", "suspend", "block"],
                                },
                                "grace_minutes": {
                                    "type": "integer",
                                    "minimum": 0,
                                    "maximum": 1440,
                                },
                                "notify": {
                                    "type": "array",
                                    "items": {
                                        "type": "string",
                                        "enum": ["message_bus", "sms", "email"],
                                    },
                                },
                            },
                        },
                    },
                },
            },
        },
        "escalation": {
            "type": "object",
            "required": ["l1", "l2", "l3"],
            "additionalProperties": False,
            "properties": {
                "l1": {
                    "type": "object",
                    "required": ["role", "notify"],
                    "additionalProperties": False,
                    "properties": {
                        "role": {"type": "string", "minLength": 1},
                        "notify": {
                            "type": "array",
                            "items": {
                                "type": "string",
                                "enum": ["message_bus", "sms", "email"],
                            },
                        },
                    },
                },
                "l2": {
                    "type": "object",
                    "required": ["role", "notify"],
                    "additionalProperties": False,
                    "properties": {
                        "role": {"type": "string", "minLength": 1},
                        "notify": {
                            "type": "array",
                            "items": {
                                "type": "string",
                                "enum": ["message_bus", "sms", "email"],
                            },
                        },
                    },
                },
                "l3": {
                    "type": "object",
                    "required": ["role", "notify"],
                    "additionalProperties": False,
                    "properties": {
                        "role": {"type": "string", "minLength": 1},
                        "notify": {
                            "type": "array",
                            "items": {
                                "type": "string",
                                "enum": ["message_bus", "sms", "email"],
                            },
                        },
                    },
                },
            },
        },
    },
}
