import re
from periodictable import formula as chemform

_CHARGE_SUFFIX_RE = re.compile(r'[+-]+\d*$')
_REDOX_SUFFIX_RE = re.compile(r'\(-?\d+\)$')


def _normalize_formula(formula):
    cleaned = _CHARGE_SUFFIX_RE.sub('', formula)
    return _REDOX_SUFFIX_RE.sub('', cleaned)


def convert_units(formula, amount, from_units='mol', to_units='mmol'):

    if from_units == to_units:
        return amount

    if from_units == 'mol':
        if to_units == 'mmol':
            return amount * 1e3
        if to_units == 'mg':
            return chemform(_normalize_formula(formula)).mass * amount * 1e3
        if to_units == 'ug':
            return chemform(_normalize_formula(formula)).mass * amount * 1e6

    if from_units == 'mmol':
        if to_units == 'mol':
            return amount * 1e-3
        if to_units == 'mg':
            return chemform(_normalize_formula(formula)).mass * amount
        if to_units == 'ug':
            return chemform(_normalize_formula(formula)).mass * amount * 1e3

    if from_units == 'mg':
        if to_units == 'mol':
            return amount / chemform(_normalize_formula(formula)).mass * 1e-3
        if to_units == 'mmol':
            return amount / chemform(_normalize_formula(formula)).mass
        if to_units == 'ug':
            return amount * 1e3

    if from_units == 'ug':  # micrograms
        if to_units == 'mol':
            return amount / chemform(_normalize_formula(formula)).mass * 1e-6
        if to_units == 'mmol':
            return amount / chemform(_normalize_formula(formula)).mass * 1e-3
        if to_units == 'mg':
            return amount * 1e-3

    raise ValueError(f"Unsupported unit conversion: {from_units!r} -> {to_units!r}")

