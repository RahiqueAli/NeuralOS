# SmolLM2 135M Instruct

Source: [Hugging Face, HuggingFaceTB](https://huggingface.co/HuggingFaceTB/SmolLM2-135M-Instruct/tree/12fd25f77366fa6b3b4b768ec3050bf629380bac). Apache 2.0 license included.

The original tokenizer.json is renamed smol.json. The original onnx/model_int8.onnx is split into three sequential binary segments for distribution. The backend reassembles them byte-for-byte and verifies both SHA-256 checksums before use. No training or weight changes were made.
