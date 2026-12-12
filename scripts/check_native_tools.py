"""Does Muse Glimmer have a native tool-calling format we ignored?

Prints the chat template's output when tools are passed, and any tool-related special
tokens. If the model renders tool calls natively, training it on our ad-hoc JSON text
protocol fights its own conventions.
"""
from transformers import AutoTokenizer

tok = AutoTokenizer.from_pretrained("meta-models/Muse-Glimmer-30B")
template = tok.chat_template or ""

for needle in ("tools", "tool_call", "tool_calls", "function"):
    hits = [ln.strip() for ln in template.splitlines() if needle in ln]
    print(f"template mentions {needle!r}: {len(hits)}")
    for h in hits[:3]:
        print("   ", h[:160])

tools = [{"type": "function",
          "function": {"name": "read_file", "description": "Read a file",
                       "parameters": {"type": "object",
                                      "properties": {"path": {"type": "string"}},
                                      "required": ["path"]}}}]
msgs = [{"role": "user", "content": "read a.py"}]
try:
    rendered = tok.apply_chat_template(msgs, tools=tools, add_generation_prompt=True, tokenize=False)
    print("\nrendered WITH tools:\n", rendered[-700:])
except Exception as exc:
    print("\ntools argument rejected:", type(exc).__name__, str(exc)[:200])

special = [t for t in tok.all_special_tokens if any(k in t.lower() for k in ("tool", "call", "function"))]
print("\nspecial tokens that look tool-related:", special)
