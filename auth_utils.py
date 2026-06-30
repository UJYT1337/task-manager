from werkzeug.security import check_password_hash, generate_password_hash


def hash_password(password):
    return generate_password_hash(password)


def verify_password(stored_hash, password):
    if not stored_hash:
        return False
    if stored_hash.startswith('pbkdf2:') or stored_hash.startswith('scrypt:'):
        return check_password_hash(stored_hash, password)
    return False


def needs_rehash(stored_hash):
    if not stored_hash:
        return True
    return not (
        stored_hash.startswith('pbkdf2:') or stored_hash.startswith('scrypt:')
    )
