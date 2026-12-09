#!/usr/bin/env python3
"""Probe whether the Halo image can load Muse Glimmer, cheaply.

Runs inside the training image, so it uses the exact transformers build the trainer
uses. Downloads the config only (~5 KB), never the 55.7 GB weights.

The order matters. A text-only SFT run only needs the text tower, and building the
full 29.8B composite takes minutes, so the tower is probed FIRST and the composite
attempt is opt-in.

    python probe.py --model meta-models/Muse-Glimmer-30B
    python probe.py --model meta-models/Muse-Glimmer-30B --composite

Exit 0 when a text-only path exists, 2 when the tower does not build alone,
3 when there is no text config at all.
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


def try_build(label, cls, cfg):
    try:
        model = build(cls, cfg)
        n = sum(p.numel() for p in model.parameters()) / 1e9
        print(f"{label:26s} OK   -> {type(model).__name__}  {n:.1f}B params (meta)", flush=True)
        del model
        return True
    except Exception as exc:
        print(f"{label:26s} FAIL -> {type(exc).__name__}: {str(exc)[:160]}", flush=True)
        if "--verbose" in sys.argv:
            traceback.print_exc()
        return False


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", default="meta-models/Muse-Glimmer-30B")
    ap.add_argument("--composite", action="store_true",
                    help="also try the full VLM class (slow: a 29.8B construction)")
    args = ap.parse_args()

    import transformers
    from transformers import AutoConfig, AutoModel

    print(f"transformers {transformers.__version__}", flush=True)
    cfg = AutoConfig.from_pretrained(args.model)
    print(f"model_type   : {getattr(cfg, 'model_type', '?')}")
    print(f"architectures: {getattr(cfg, 'architectures', '?')}")
    text_cfg = getattr(cfg, "text_config", None)
    if text_cfg is not None:
        print(f"text tower   : hidden={getattr(text_cfg, 'hidden_size', '?')} "
              f"layers={getattr(text_cfg, 'num_hidden_layers', '?')} "
              f"vocab={getattr(text_cfg, 'vocab_size', '?')}")
        print("               composite VLM config (text_config present)")

    if text_cfg is None:
        print("\nVERDICT: no text_config, so there is no text path. Needs a wrapper.")
        return 3

    print("\ntext tower:", flush=True)
    print(f"  text model_type: {getattr(text_cfg, 'model_type', '?')}")
    ok_text = try_build("  AutoModel.from_config(text)", AutoModel, text_cfg)

    if args.composite:
        print("\nfull checkpoint:", flush=True)
        from transformers import AutoModelForCausalLM, AutoModelForImageTextToText
        try_build("  AutoModelForCausalLM", AutoModelForCausalLM, cfg)
        try_build("  AutoModelForImageTextToText", AutoModelForImageTextToText, cfg)

    if ok_text:
        print("\nVERDICT: a text-only path exists. Trainable without the vision tower.")
        return 0
    print("\nVERDICT: the text tower does not build alone. Needs a wrapper or "
          "text_only_model support.")
    return 2


if __name__ == "__main__":
    sys.exit(main())
