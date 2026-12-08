#!/usr/bin/env python3
"""Probe whether the Halo image can load Muse Glimmer at all.

Runs inside the training image, so it uses the exact transformers build the
trainer uses. Downloads the config only (~20 KB), never the 55.7 GB weights.

    python probe.py --model meta-models/Muse-Glimmer-30B

Exit 0 when a text-only causal-LM path exists, 2 when only the composite
conditional-generation class does, 3 when nothing resolves.
"""
import argparse
import sys
import traceback


def build(model_cls, cfg):
    """Instantiate with no memory cost: meta device when accelerate is present."""
    try:
        from accelerate import init_empty_weights
        with init_empty_weights():
            return model_cls._from_config(cfg)
    except Exception:
        pass
    try:
        return model_cls.from_config(cfg)
    except Exception:
        return model_cls(cfg)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", default="meta-models/Muse-Glimmer-30B")
    args = ap.parse_args()

    import transformers
    from transformers import AutoConfig

    print(f"transformers {transformers.__version__}")
    cfg = AutoConfig.from_pretrained(args.model)
    print(f"model_type   : {getattr(cfg, 'model_type', '?')}")
    print(f"architectures: {getattr(cfg, 'architectures', '?')}")
    text = getattr(cfg, "text_config", None)
    if text is not None:
        print(f"text tower   : hidden={getattr(text, 'hidden_size', '?')} "
              f"layers={getattr(text, 'num_hidden_layers', '?')} "
              f"vocab={getattr(text, 'vocab_size', '?')}")
        print("               composite VLM config (text_config present)")

    candidates = [
        ("AutoModelForCausalLM", "transformers.AutoModelForCausalLM"),
        ("AutoModelForImageTextToText", "transformers.AutoModelForImageTextToText"),
        ("AutoModel", "transformers.AutoModel"),
    ]

    ok_text_only = None
    built_any = False
    for label, dotted in candidates:
        try:
            mod_name, cls_name = dotted.rsplit(".", 1)
            cls = getattr(__import__(mod_name, fromlist=[cls_name]), cls_name)
        except Exception:
            print(f"{label:28s} MISSING in this transformers build")
            continue
        try:
            model = build(cls, cfg)
            n = sum(p.numel() for p in model.parameters()) / 1e9
            print(f"{label:28s} OK   -> {type(model).__name__}  {n:.1f}B params (meta)")
            built_any = True
            if label == "AutoModelForCausalLM":
                ok_text_only = True
        except Exception as exc:
            print(f"{label:28s} FAIL -> {type(exc).__name__}: {str(exc)[:160]}")
            if "--verbose" in sys.argv:
                traceback.print_exc()

    if not built_any:
        print("\nVERDICT: nothing resolves. This is outcome 2 - write the wrapper.")
        return 3

    # --- text tower alone ---------------------------------------------------
    # The checkpoint is a composite VLM, but the family also ships a text config and
    # text model (registered upstream as model_type "muse_glimmer_text"). A text-only
    # SFT run wants exactly that tower, so probe it separately: if it instantiates
    # standalone, Halo's text path has something real to open.
    print("\ntext tower:")
    text_cfg = getattr(cfg, "text_config", None)
    if text_cfg is None:
        print("  no text_config on the checkpoint config - cannot probe the tower alone")
    else:
        print(f"  text model_type: {getattr(text_cfg, 'model_type', '?')}")
        try:
            from transformers import AutoModel as _AM
            with_text = _AM.from_config(text_cfg)
            n = sum(p.numel() for p in with_text.parameters()) / 1e9
            print(f"  AutoModel.from_config(text_config)  OK -> {type(with_text).__name__}  {n:.1f}B")
            ok_text_only = True
        except Exception as exc:
            print(f"  AutoModel.from_config(text_config)  FAIL -> {type(exc).__name__}: {str(exc)[:160]}")
        for dotted in ("transformers.MuseGlimmerTextModel",):
            mod_name, cls_name = dotted.rsplit(".", 1)
            try:
                cls = getattr(__import__(mod_name, fromlist=[cls_name]), cls_name)
                print(f"  {cls_name:34s} importable")
            except Exception as exc:
                print(f"  {cls_name:34s} not importable ({type(exc).__name__})")

    if ok_text_only:
        print("\nVERDICT: a text-only path exists. Trainable without the vision tower.")
        return 0
    print("\nVERDICT: only the composite class loads. Needs a VLM-aware wrapper or "
          "text_only_model support before SFT will open it.")
    return 2


if __name__ == "__main__":
    sys.exit(main())