"""One device-bound WebAuthn credential per disposable workspace identity."""

import hashlib
import json
import secrets

from .access import DEFAULTS, active, log
from .common import Failure, require

ERROR = "Security key verification failed"


def setup(db):
    db.execute(
        "CREATE TABLE security_keys(name TEXT PRIMARY KEY, credential BLOB, counter INTEGER, recovery BLOB)"
    )
    db.execute(
        "CREATE TABLE challenges(ticket BLOB PRIMARY KEY, name TEXT, purpose TEXT, sid TEXT, expires INTEGER, state TEXT)"
    )


def digest(value):
    return hashlib.sha256(value.encode()).digest()


def enrolled(db, name):
    return db.execute(
        "SELECT credential,counter,recovery FROM security_keys WHERE name=?", (name,)
    ).fetchone()


def ceremony(db, body, now, origin, raw, action):
    from fido2.server import Fido2Server, reject_cross_origin
    from fido2.webauthn import (
        AttestedCredentialData,
        AuthenticationResponse,
        AuthenticatorAttachment,
        PublicKeyCredentialRpEntity,
        PublicKeyCredentialUserEntity,
        UserVerificationRequirement,
    )

    from .sessions import check_password, derive, session, start_session

    server = Fido2Server(
        PublicKeyCredentialRpEntity(id="localhost", name="KeyPlover lab"),
        verify_origin=lambda value: value == origin,
        verify_top_origin=reject_cross_origin,
    )
    server.timeout = 60000
    db.execute("DELETE FROM challenges WHERE expires<=?", (now,))
    if action == "key-begin":
        purpose = body.get("purpose")
        require(purpose in ("enroll", "signin", "recover", "reset"), ERROR)
        sid = ""
        if purpose == "enroll":
            sid, name, _ = session(db, raw, now)
            require(sid == body.get("session") and name == body.get("name"), ERROR)
        name = check_password(db, body, now, purpose)
        key = enrolled(db, name)
        require((key is None) == (purpose == "enroll"), ERROR)
        uv = UserVerificationRequirement.REQUIRED
        if purpose in ("signin", "reset"):
            options, state = server.authenticate_begin(
                credentials=[AttestedCredentialData(key[0])], user_verification=uv
            )
        else:
            options, state = server.register_begin(
                PublicKeyCredentialUserEntity(
                    id=secrets.token_bytes(32), name=name, display_name=name
                ),
                credentials=[AttestedCredentialData(key[0])] if key else [],
                user_verification=uv,
                authenticator_attachment=AuthenticatorAttachment.CROSS_PLATFORM,
            )
        ticket = secrets.token_urlsafe(32)
        db.execute("DELETE FROM challenges WHERE name=? AND purpose=?", (name, purpose))
        db.execute(
            "INSERT INTO challenges VALUES(?,?,?,?,?,?)",
            (digest(ticket), name, purpose, sid, now + 60, json.dumps(state)),
        )
        return {"ticket": ticket, **dict(options)}, None

    ticket = body.get("ticket")
    require(isinstance(ticket, str), ERROR)
    row = db.execute(
        "DELETE FROM challenges WHERE ticket=? RETURNING name,purpose,sid,state",
        (digest(ticket),),
    ).fetchone()
    require(row, ERROR)
    name, purpose, sid, state = row
    require(active(db, name, DEFAULTS[name]), ERROR)
    if sid:
        require(
            session(db, raw, now)[:2] == (sid, name) and body.get("session") == sid,
            ERROR,
        )
    key = enrolled(db, name)
    require((key is None) == (purpose == "enroll"), ERROR)
    try:
        response = body["credential"]
        require(response.get("authenticatorAttachment") == "cross-platform", ERROR)
        if purpose in ("signin", "reset"):
            assertion = AuthenticationResponse.from_dict(response)
            server.authenticate_complete(
                json.loads(state), [AttestedCredentialData(key[0])], assertion
            )
            auth = assertion.response.authenticator_data
            require(
                not auth.is_backup_eligible()
                and not auth.is_backed_up()
                and (auth.counter > key[1] or auth.counter == key[1] == 0),
                ERROR,
            )
        else:
            auth = server.register_complete(json.loads(state), response)
            require(
                auth.credential_data
                and not auth.is_backup_eligible()
                and not auth.is_backed_up(),
                ERROR,
            )
            if key:
                require(
                    auth.credential_data.credential_id
                    != AttestedCredentialData(key[0]).credential_id,
                    ERROR,
                )
    except Exception:  # noqa: BLE001 - malformed authenticator input fails closed
        raise Failure(ERROR) from None
    if purpose in ("signin", "reset"):
        db.execute(
            "UPDATE security_keys SET counter=? WHERE name=?", (auth.counter, name)
        )
        if purpose == "signin":
            cookie = start_session(db, name, now, raw)
            log(db, name, "key-signin", "allowed")
            return {}, cookie
        password = body.get("newPassword")
        require(isinstance(password, str) and 16 <= len(password) <= 128, ERROR)
        salt = secrets.token_bytes(16)
        db.execute(
            "UPDATE login SET salt=?,password=? WHERE name=?",
            (salt, derive(password, salt), name),
        )
    code = secrets.token_urlsafe(24)
    if purpose == "reset":
        db.execute(
            "UPDATE security_keys SET recovery=? WHERE name=?", (digest(code), name)
        )
    else:
        db.execute(
            "INSERT OR REPLACE INTO security_keys VALUES(?,?,?,?)",
            (name, bytes(auth.credential_data), auth.counter, digest(code)),
        )
    db.execute("DELETE FROM sessions WHERE name=?", (name,))
    db.execute("DELETE FROM challenges WHERE name=?", (name,))
    log(db, name, "key-" + purpose, "allowed")
    return {"recovery": code}, ""
