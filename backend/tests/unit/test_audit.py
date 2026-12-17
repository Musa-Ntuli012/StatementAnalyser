import hashlib
import json


def test_hash_chain_canonical_form_is_stable()->None:
    event={"event_type":"export","metadata":{"row_count":3},"previous_hash":None}
    first=hashlib.sha256(json.dumps(event,sort_keys=True,separators=(",",":")).encode()).hexdigest();second=hashlib.sha256(json.dumps(event,sort_keys=True,separators=(",",":")).encode()).hexdigest();assert first==second and len(first)==64
