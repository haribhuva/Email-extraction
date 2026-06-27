from pymongo import MongoClient
import re, time

client = MongoClient('mongodb://localhost:27017/')
db = client['EmailDB']
col = db['Clean_data']

monitored = "ads@compubrain.in"
email_regex = re.compile(r'[\w.+-]+@[\w-]+\.[\w.]+')

def extract_all_emails(header):
    if not header:
        return []
    return [m.lower() for m in email_regex.findall(header)]

# Replicate the new endpoint logic
start = time.time()

all_docs = list(col.find(
    {"monitored_email": monitored},
    {"from_header": 1, "to_header": 1, "subject": 1, "name": 1, "date": 1, "_id": 0}
))

user_email_lower = monitored.lower()
contact_map = {}

for doc in all_docs:
    from_h = doc.get("from_header", "") or ""
    to_h = doc.get("to_header", "") or ""
    from_lower = from_h.lower()
    to_lower = to_h.lower()
    subject = doc.get("subject", "")
    name = doc.get("name", "")
    
    all_addrs = set(extract_all_emails(from_h) + extract_all_emails(to_h))
    all_addrs.discard(user_email_lower)
    
    for addr in all_addrs:
        if addr not in contact_map:
            contact_map[addr] = {"name": name or "", "subjects": set()}
        if addr in from_lower or addr in to_lower:
            contact_map[addr]["subjects"].add(subject)

elapsed = time.time() - start

# Check specific contacts
for target in ["harit.kothari@bakeri.com", "sales1@nakshatra-group.com"]:
    data = contact_map.get(target)
    count = len(data["subjects"]) if data else 0
    print(f"{target}: threadCount = {count}")

    # Cross-check with DB query
    safe = re.escape(target)
    pipeline = [
        {"$match": {"monitored_email": monitored, "$or": [
            {"from_header": {"$regex": safe, "$options": "i"}},
            {"to_header": {"$regex": safe, "$options": "i"}}
        ]}},
        {"$group": {"_id": "$subject"}},
        {"$count": "uniqueConversations"}
    ]
    db_result = list(col.aggregate(pipeline))
    db_count = db_result[0]["uniqueConversations"] if db_result else 0
    match = "MATCH" if count == db_count else "MISMATCH"
    print(f"  DB query says: {db_count} -> {match}")

print(f"\nTotal contacts: {len(contact_map)}")
print(f"Time taken: {elapsed:.2f}s")
