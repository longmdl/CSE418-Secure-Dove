
#Docker (only bcrypt). Run from the repo root:
#   python3 tests/username_unique/test_username_unique.py

import sys, os, types

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, REPO_ROOT)


# must be the SAME class auth_repository catches, so we define it here and raise it below.
pymongo = types.ModuleType("pymongo")
errors = types.ModuleType("pymongo.errors")
class DuplicateKeyError(Exception): pass
errors.DuplicateKeyError = DuplicateKeyError
pymongo.errors = errors
pymongo.ReturnDocument = object()
sys.modules["pymongo"] = pymongo
sys.modules["pymongo.errors"] = errors

class UniqueUsers:
    def __init__(self):
        self.docs = []
        self.race = False  
    def find_one(self, q):
        if self.race and list(q.keys()) == ["username"]:
            return None
        for d in self.docs:
            if all(d.get(k) == v for k, v in q.items()):
                return d
        return None
    def insert_one(self, doc):
        if any(d.get("username") == doc.get("username") for d in self.docs):
            raise DuplicateKeyError("duplicate username")  
        self.docs.append(dict(doc))
    def create_index(self, *a, **k): pass

users = UniqueUsers()
dbmod = types.ModuleType("util.database")
dbmod.user_collection = users
dbmod.__getattr__ = lambda name: None
sys.modules["util.database"] = dbmod

import bcrypt
from repository.auth_repository import register_user_db

passed = failed = 0
def check(name, cond):
    global passed, failed
    print(("PASS " if cond else "FAIL ") + name)
    passed += 1 if cond else 0
    failed += 0 if cond else 1

salt = bcrypt.gensalt()

# normal duplicate: the second registration is rejected by the upfront check
r1 = register_user_db("id1", "raceuser11", b"CorrectPass1!", salt)
r2 = register_user_db("id2", "raceuser11", b"CorrectPass1!", salt)
check("first registration succeeds", r1 is True)
check("second (normal) duplicate is rejected", r2 is False)

# the race: both callers pass the check at the same moment sso the unique index is the
# only thing standing between them and two identical accounts
users.docs = []
users.race = True
rr1 = register_user_db("id3", "raceuser11", b"CorrectPass1!", salt)
rr2 = register_user_db("id4", "raceuser11", b"CorrectPass1!", salt)
check("race: exactly one insert succeeds", rr1 is True and rr2 is False)
count = sum(1 for d in users.docs if d.get("username") == "raceuser11")
check("race: only one 'raceuser11' account exists", count == 1)

print()
print(str(passed) + " passed, " + str(failed) + " failed")
sys.exit(1 if failed else 0)