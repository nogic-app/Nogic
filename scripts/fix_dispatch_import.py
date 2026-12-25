"""Replace the invalid placeholder import in dispatch_chat_request.py."""
from pathlib import Path

p = Path("backend/dispatch_chat_request.py")
content = p.read_text(encoding="utf-8")

# The invalid placeholder that was never filled in
bad = "from <module_where_it_lives> import delete_message_branch"
good = "from db_chats import delete_message_branch"

if bad not in content:
    if good in content:
        print("Already fixed — db_chats import is correct")
        raise SystemExit(0)
    print(f"ERROR: expected placeholder not found. First 500 chars:")
    print(content[:500])
    raise SystemExit(1)

content = content.replace(bad, good, 1)
p.write_text(content, encoding="utf-8")
print("Fixed: replaced placeholder with 'from db_chats import delete_message_branch'")