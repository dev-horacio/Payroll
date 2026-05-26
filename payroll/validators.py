import re
from django.core.exceptions import ValidationError


def _compute_rut_dv(rut_digits: str) -> str:
    reversed_digits = reversed(rut_digits)
    factor = 2
    total = 0
    for digit in reversed_digits:
        total += int(digit) * factor
        factor = factor + 1 if factor < 7 else 2
    remainder = 11 - (total % 11)
    if remainder == 11:
        return '0'
    if remainder == 10:
        return 'k'
    return str(remainder)


def validate_rut(value: str):
    clean = value.replace('.', '').replace('-', '').strip().lower()
    if len(clean) < 2:
        raise ValidationError('RUT inválido.')
    rut_digits, dv = clean[:-1], clean[-1]
    if not rut_digits.isdigit():
        raise ValidationError('RUT inválido: la parte numérica debe contener solo dígitos.')
    if _compute_rut_dv(rut_digits) != dv:
        raise ValidationError(f'RUT inválido: dígito verificador incorrecto.')


class LetterAndNumberValidator:
    """Password must contain at least one letter and one digit."""

    def validate(self, password, user=None):
        if not re.search(r'[a-zA-Z]', password):
            raise ValidationError(
                'La contraseña debe contener al menos una letra.',
                code='password_no_letter',
            )
        if not re.search(r'\d', password):
            raise ValidationError(
                'La contraseña debe contener al menos un número.',
                code='password_no_number',
            )

    def get_help_text(self):
        return 'La contraseña debe contener al menos una letra y un número.'
