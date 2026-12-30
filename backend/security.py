import hashlib
import secrets
import hmac


# Create a secure password hash

def hash_password(password):

    salt = secrets.token_bytes(16)

    password_hash = hashlib.scrypt(

        password.encode("utf-8"),

        salt=salt,

        n=2**17,

        r=8,

        p=1,

        maxmem=256 * 1024 * 1024,

        dklen=64

    )


    return (
        f"scrypt${salt.hex()}${password_hash.hex()}"
    )


# Verify a password during login

def verify_password(password, stored_hash):

    try:

        algorithm, salt, expected_hash = stored_hash.split("$")

        if algorithm != "scrypt":
            return False


        calculated_hash = hashlib.scrypt(

            password.encode("utf-8"),

            salt=bytes.fromhex(salt),

            n=2**17,

            r=8,

            p=1,

            maxmem=256 * 1024 * 1024,

            dklen=64

        )


        return hmac.compare_digest(

            calculated_hash,

            bytes.fromhex(expected_hash)

        )


    except (ValueError, TypeError):

        return False