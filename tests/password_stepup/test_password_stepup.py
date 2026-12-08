import sys, os, types

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, REPO_ROOT)

# fake database so the test needs no Mongo
class FakeCollection:
    def __init__(self): self.docs = []
    def _match(self, doc, q): return all(doc.get(k) == v for k, v in q.items())
    def find_one(self, q):
        for d in self.docs:
            if self._match(d, q): return d
        return None
    def insert_one(self, doc): self.docs.append(dict(doc))
    def update_one(self, q, u):
        for d in self.docs:
            if self._match(d, q):
                for k, v in u.get("$set", {}).items(): d[k] = v
        class R: modified_count = 1
        return R()
    def create_index(self, *a, **k): pass

users = FakeCollection()
dbmod = types.ModuleType("util.database")
dbmod.user_collection = users
dbmod.__getattr__ = lambda name: FakeCollection()
sys.modules["util.database"] = dbmod

# stub the heavier modules so the test stays light
lf = types.ModuleType("repository.login_failure_repository")
lf.is_locked_out_db = lambda u: False
lf.record_failed_login_db = lambda u: None
lf.reset_failed_logins_db = lambda u: None
sys.modules["repository.login_failure_repository"] = lf

cs = types.ModuleType("service.chat_service")
cs.update_chat_author = lambda uid, name: None
sys.modules["service.chat_service"] = cs

ua = types.ModuleType("util.auth")
ua.extract_credentials = lambda req: []
ua.validate_password = lambda pw: True
sys.modules["util.auth"] = ua

import bcrypt
from service.auth_service import check_password_change_stepup, TOTP_OK, TOTP_MISSING, PW_MISSING, PW_INVALID

passed = failed = 0
def check(name, cond):
    global passed, failed
    print(("PASS " if cond else "FAIL ") + name)
    passed += 1 if cond else 0
    failed += 0 if cond else 1

pw_hash = bcrypt.hashpw(b"CorrectPass1!", bcrypt.gensalt())
users.insert_one({"id": "U1", "username": "bob", "password": pw_hash, "totp_secret": None})
users.insert_one({"id": "U2", "username": "ana", "password": pw_hash, "totp_secret": "ANASECRET"})

check("non-2FA: no current password is rejected", check_password_change_stepup("U1", None, "") == PW_MISSING)
check("non-2FA: wrong current password is rejected", check_password_change_stepup("U1", None, "WrongPass1!") == PW_INVALID)
check("non-2FA: correct current password is accepted", check_password_change_stepup("U1", None, "CorrectPass1!") == TOTP_OK)
check("2FA: still requires the authenticator code", check_password_change_stepup("U2", None, "") == TOTP_MISSING)

print()
print(str(passed) + " passed, " + str(failed) + " failed")
sys.exit(1 if failed else 0)