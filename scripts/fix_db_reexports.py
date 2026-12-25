"""Ensure db.py re-exports every function that split modules moved out."""
from pathlib import Path

# Which functions should db.py expose (union of everything callers expect)
db_path = Path("backend/db.py")
content = db_path.read_text(encoding="utf-8")

# Check what's currently imported by callers
# The error said: cannot import name 'add_chat_to_project' from 'db'
# Add explicit re-exports for all known functions the split moved

re_exports = '''
# --- Re-exports from split modules (Phase 2d compatibility) ---
# So that `from db import X` continues to work even though X lives in db_chats etc.
try:
    from db_chats import (  # noqa: F401
        add_chat_to_project,
        build_active_branch,
        clear_chat_context,
        delete_chat,
        delete_message_branch,
        get_active_leaf_id,
        get_chat,
        get_chats,
        get_chats_for_project,
        get_message_count,
        get_messages,
        link_message_to_chat,
        pin_chat,
        save_chat,
        save_message,
        update_chat_title,
    )
except ImportError as e:
    import sys
    print(f"[db] WARNING: re-export from db_chats failed: {e}", file=sys.stderr)

try:
    from db_settings import (  # noqa: F401
        get_setting,
        get_settings,
        save_setting,
    )
except ImportError as e:
    import sys
    print(f"[db] WARNING: re-export from db_settings failed: {e}", file=sys.stderr)

try:
    from db_library import (  # noqa: F401
        delete_law,
        delete_plant,
        get_laws_metadata,
        get_plants_metadata,
        get_prompts,
        delete_prompt,
        delete_all_prompts,
        save_prompt,
    )
except ImportError as e:
    import sys
    print(f"[db] WARNING: re-export from db_library failed: {e}", file=sys.stderr)

try:
    from db_learning import (  # noqa: F401
        get_learned_qa_count,
        save_learned_qa,
    )
except ImportError as e:
    import sys
    print(f"[db] WARNING: re-export from db_learning failed: {e}", file=sys.stderr)
'''

# Only add if not already there
if "from db_chats import" not in content:
    content += re_exports
    db_path.write_text(content, encoding="utf-8")
    print("Added re-exports to db.py")
else:
    print("db.py already has re-exports")