from transformers import AutoTokenizer

tok = AutoTokenizer.from_pretrained("meta-models/Muse-Glimmer-30B")
t = tok.chat_template or ""
print("template chars:", len(t))
msg = tok.apply_chat_template(
    [{"role": "user", "content": "hi"}, {"role": "assistant", "content": "hello"}], tokenize=False)
print(repr(msg[-300:]))
