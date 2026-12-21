from hashlib import scrypt, sha256
from hmac import compare_digest
import secrets
from typing import Annotated, Literal
from uuid import uuid4

from psycopg.types.json import Jsonb
from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator

Item = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)]
Terms = Annotated[list[Item], Field(max_length=60)]
Login = Annotated[str, StringConstraints(strip_whitespace=True, to_lower=True,
                                         pattern=r'^[a-zA-Z0-9._@+-]{3,120}$')]


class Strict(BaseModel):
    model_config = ConfigDict(extra='forbid', strict=True)


class Profile(Strict):
    name: Item
    years: int = Field(default=0, ge=0, le=90)
    leadership: int = Field(default=0, ge=0, le=90)
    skills: Terms = []
    roles: Terms = []
    industries: Terms = []
    functions: Terms = []
    locations: Terms = []
    arrangements: list[Literal['Remote','Hybrid','On-site']] = Field(default=[], max_length=3)
    min_lpa: int = Field(default=0, ge=0, le=10000)
    max_lpa: int = Field(default=0, ge=0, le=10000)
    include_undisclosed: bool = True

    @model_validator(mode='after')
    def ranges(self):
        if self.leadership > self.years or self.min_lpa > self.max_lpa:
            raise ValueError('Invalid years or salary range')
        return self


def password_hash(password, salt=None):
    salt = salt or secrets.token_hex(16)
    result = scrypt(password.encode(), salt=bytes.fromhex(salt), n=2**17, r=8,
                    p=1, maxmem=192*1024**2, dklen=32)
    return 'scrypt1$' + salt + '$' + result.hex()


def matches(password, verifier):
    return compare_digest(password_hash(password, verifier.split('$')[1]), verifier)


def digest(token):
    return sha256(token.encode()).hexdigest()


def provision(conn, login, password, profile):
    from pydantic import TypeAdapter
    login = TypeAdapter(Login).validate_python(login)
    if not 15 <= len(password) <= 128 or not password.strip():
        raise ValueError('Use 15 to 128 characters')
    tenant, pid = uuid4(), uuid4()
    with conn.transaction():
        conn.execute("INSERT INTO tenants(id,name) VALUES (%s,'Personal')", (tenant,))
        conn.execute("""INSERT INTO profiles(tenant_id,id,display_name,preferences)
                        VALUES(%s,%s,%s,%s)""",
                     (tenant,pid,profile.name,Jsonb(profile.model_dump(exclude={'name'}))))
        conn.execute("""INSERT INTO accounts(id,login,verifier,tenant_id,profile_id)
                        VALUES(%s,%s,%s,%s,%s)""",
                     (uuid4(),login,password_hash(password),tenant,pid))
        conn.execute("INSERT INTO profile_versions VALUES(%s,%s,1,%s,now())",
                     (tenant,pid,Jsonb(profile.model_dump())))
        conn.execute("INSERT INTO account_events VALUES(%s,'created',now())",(tenant,))
