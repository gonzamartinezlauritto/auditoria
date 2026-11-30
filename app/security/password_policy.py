
# ==========================================
# POLÍTICA DE CONTRASEÑAS
# ==========================================

MIN_PASSWORD_LENGTH = 8

MAX_PASSWORD_LENGTH = 128


# ==========================================
# VALIDACIÓN DE CONTRASEÑAS
# ==========================================

def is_valid_password(password: str) -> bool:
    """
    Verifica que la contraseña cumpla la política
    básica de longitud, tipo y codificación.

    No modifica ni normaliza la contraseña.
    """

    if not isinstance(password, str):

        return False

    if not (
        MIN_PASSWORD_LENGTH
        <= len(password)
        <= MAX_PASSWORD_LENGTH
    ):

        return False

    try:

        password.encode("utf-8")

    except UnicodeEncodeError:

        return False

    return True
