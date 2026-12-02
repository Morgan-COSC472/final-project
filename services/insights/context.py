"""Bounded, explicit model context supplied by the engineer."""
import math


def validate_context(context):
    if context is None:
        return {}
    if not isinstance(context, dict) or set(context)-{'algorithm', 'hyperparameters', 'errors', 'datasetInfo'}:
        raise ValueError('modelContext must contain only algorithm, hyperparameters, errors, and datasetInfo')
    for key, maximum in [('algorithm', 100), ('datasetInfo', 2000)]:
        if key in context and (not isinstance(context[key], str) or len(context[key]) > maximum):
            raise ValueError(f'modelContext.{key} must be a string of at most {maximum} characters')
    params = context.get('hyperparameters', {})
    if not isinstance(params, dict) or len(params) > 30:
        raise ValueError('hyperparameters must be an object with at most 30 settings')
    for key, value in params.items():
        if not isinstance(key, str) or not key or len(key) > 100:
            raise ValueError('Hyperparameter names must contain 1–100 characters')
        if value is not None and not isinstance(value, (str, bool, int, float)):
            raise ValueError('Hyperparameter values must be scalar values')
        if isinstance(value, str) and len(value) > 300:
            raise ValueError('Hyperparameter strings may contain at most 300 characters')
        if isinstance(value, (int, float)) and not isinstance(value, bool):
            try:
                finite = math.isfinite(value)
            except (OverflowError, TypeError):
                finite = False
            if not finite:
                raise ValueError('Hyperparameter numbers must be finite')
    errors = context.get('errors', [])
    if not isinstance(errors, list) or len(errors) > 10 or any(not isinstance(e, str) or len(e) > 2000 for e in errors):
        raise ValueError('errors must contain at most 10 messages of at most 2000 characters each')
    return context
