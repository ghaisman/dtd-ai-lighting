"""Turns the published Beat This! Live checkpoint into models/beat_live.onnx.

    python -m listen.beat_export beat_this_live.ckpt models/beat_live.onnx

Only needed to rebuild that file (wants torch and onnx; the show does not).
Checkpoint and architecture: https://github.com/CPJKU/beat_this, MIT licence,
see models/beat_live.LICENSE.txt.

The graph is one 20 ms step. Attention memory lives outside it, in ring buffers
the caller owns: the graph reads them in place and returns only the newest entry,
so nothing is copied per step. Order inside a ring is irrelevant because every
key already carries its own position (rotary embedding).
"""
from __future__ import annotations

import sys

import torch
import torch.nn.functional as F

WINDOW = 256         # frames of memory; trained with 512, but half is as accurate and forgets the last song sooner
HEAD = 32            # size of one attention head
LAYERS = 6
CONV = [(1, 128), (32, 32), (64, 16), (128, 8)]                # channels, bands of each causal convolution
RINGS = [32] * 3 + [4] * LAYERS                                # heads x bands of each attention memory


def load(path):
    """The weights, without running anything the pickle asks for."""
    for name in torch.serialization.get_unsafe_globals_in_checkpoint(path):
        mod, cls = name.rsplit(".", 1)
        inert = type(cls, (), {"__init__": lambda s, *a, **k: None, "__setstate__": lambda s, x: None})
        torch.serialization.add_safe_globals([(inert, name)])
    c = torch.load(path, map_location="cpu", weights_only=True)
    return {k.removeprefix("model."): v.float() for k, v in c["state_dict"].items() if v.is_floating_point()}


def prepare(w):
    """Same function, fewer steps at run time: batch norms fold into the layers around
    them, and queries, keys and values come out as (heads, q|k|v, HEAD) with the two
    halves of each rotary pair 16 apart."""
    def norm(name):
        g = w.pop(name + ".weight") / (w.pop(name + ".running_var") + 1e-5).sqrt()
        return g, w.pop(name + ".bias") - w.pop(name + ".running_mean") * g

    w["scale"], w["shift"] = norm("frontend.stem.bn1d")
    for conv, bn in [("frontend.stem.conv2d", "frontend.stem.bn2d")] + \
                    [(f"frontend.blocks.{i}.conv2d", f"frontend.blocks.{i}.norm") for i in range(3)]:
        g, w[conv + ".bias"] = norm(bn)
        w[conv + ".weight"] = w.pop(conv + ".conv.weight") * g[:, None, None, None]
    pairs = torch.cat([torch.arange(0, HEAD, 2), torch.arange(1, HEAD, 2)])
    for k in [k for k in w if k.endswith("to_qkv.weight")]:
        q = w[k].view(3, -1, HEAD, w[k].shape[1])[:, :, pairs]
        q[:2] *= HEAD ** -.25                                   # the attention scale, half on each side
        w[k] = q.transpose(0, 1).flatten(0, 2)
    for k in [k for k in w if k.endswith("to_out.0.weight")]:
        w[k] = w[k].view(w[k].shape[0], -1, HEAD)[:, :, pairs].flatten(1)
    for k in [k for k in w if k.endswith("gamma")]:
        w[k] = w[k] * len(w[k]) ** .5
    return w


class Step(torch.nn.Module):
    def __init__(self, weights):
        super().__init__()
        pos = torch.arange(32.)[:, None] * weights["frontend.blocks.0.partial.attnF.rotary_embed.freqs"]
        weights = prepare({k: v for k, v in weights.items() if "freqs" not in k})
        self.names = {k: k.replace(".", "_") for k in weights}
        for k, v in weights.items():
            self.register_buffer(self.names[k], v)
        self.register_buffer("swap", torch.arange(HEAD).roll(16))
        self.register_buffer("bcos", torch.cat([pos.cos(), pos.cos()], 1))
        self.register_buffer("bsin", torch.cat([-pos.sin(), pos.sin()], 1))

    def w(self, name):
        return getattr(self, self.names[name])

    def lin(self, x, name):
        return F.linear(x, self.w(name + ".weight"), self.w(name + ".bias") if name + ".bias" in self.names else None)

    def rms(self, x, name):
        return x * (self.w(name + ".gamma") / x.norm(dim=-1, keepdim=True))

    def ff(self, x, name):
        return self.lin(F.gelu(self.lin(self.rms(x, name + ".net.0"), name + ".net.1")), name + ".net.4")

    def rotate(self, x, cos, sin):
        return x * cos + x[..., self.swap] * sin

    def across_bands(self, x, name):
        """x (bands, dim): the bands of one frame attend to each other."""
        n = len(x)
        x = self.rms(x, name + ".norm")
        qkv = self.lin(x, name + ".to_qkv").view(n, -1, 3, HEAD)
        qk, v = qkv.split([2, 1], 2)
        q, k = self.rotate(qk, self.bcos[:n, None, None], self.bsin[:n, None, None]).split(1, 2)
        q, k, v = q[:, :, 0].transpose(0, 1), k[:, :, 0].permute(1, 2, 0), v[:, :, 0].transpose(0, 1)
        y = ((q @ k).softmax(-1) @ v).transpose(0, 1) * self.lin(x, name + ".to_gates").sigmoid()[..., None]
        return self.lin(y.flatten(1), name + ".to_out.0")

    def across_time(self, x, name, ring, cos, sin, mask):
        """Every band attends to its own past. Returns the update and this frame's memory entry."""
        n = len(x)
        x = self.rms(x, name + ".norm")
        qk, v = self.lin(x, name + ".to_qkv").view(-1, 3, HEAD).split([2, 1], 1)
        q, k = self.rotate(qk, cos, sin).split(1, 1)
        p = torch.cat([q @ ring[0] + mask, (q * k).sum(-1, keepdim=True)], -1).softmax(-1)
        past, now = p.split([WINDOW, 1], -1)
        y = (past @ ring[1] + now * v) * self.lin(x, name + ".to_gates").sigmoid().view(-1, 1, 1)
        return self.lin(y.view(n, -1), name + ".to_out.0"), (k, v)

    def conv(self, x, name, past, stride):
        x = torch.cat([past, x], -1)
        return F.gelu(F.conv2d(x, self.w(name + ".weight"), self.w(name + ".bias"), (stride, 1))), x[..., 1:]

    def forward(self, mel, cos, sin, mask, convs, rings):
        x, c = self.conv((mel * self.w("scale") + self.w("shift")).view(1, 1, 128, 1), "frontend.stem.conv2d", convs[0], 4)
        conv_out, mem = [c], []
        for i in range(3):
            n = f"frontend.blocks.{i}"
            y = x[0, :, :, 0].T                                 # bands, channels
            y = y + self.across_bands(y, n + ".partial.attnF")
            y = y + self.ff(y, n + ".partial.ffF")
            u, m = self.across_time(y, n + ".partial.attnT", rings[i], cos, sin, mask)
            y = y + u
            y = y + self.ff(y, n + ".partial.ffT")
            x, c = self.conv(y.T[None, :, :, None], n + ".conv2d", convs[i + 1], 2)
            conv_out.append(c)
            mem.append(m)
        x = self.lin(x.view(1, -1), "frontend.linear")
        for i in range(LAYERS):
            n = f"transformer_blocks.layers.{i}"
            u, m = self.across_time(x, n + ".0", rings[i + 3], cos, sin, mask)
            x = x + u
            x = x + self.ff(x, n + ".1")
            mem.append(m)
        out = self.lin(self.rms(x, "transformer_blocks.norm"), "task_heads.beat_downbeat_lin")[0]
        return torch.stack([out[0] + out[1], out[1]]), conv_out, mem


def main(src, dst):
    step = Step(load(src)).eval()
    convs = [torch.zeros(1, c, f, 2) for c, f in CONV]
    rings = [(torch.zeros(h, HEAD, WINDOW), torch.zeros(h, WINDOW, HEAD)) for h in RINGS]
    inputs = (torch.zeros(128), torch.ones(HEAD), torch.zeros(HEAD), torch.zeros(WINDOW), convs, rings)
    n = range(len(RINGS))
    names = (["mel", "cos", "sin", "mask"] + [f"conv{i}" for i in range(4)] + [f"{a}{i}" for i in n for a in "kv"],
             ["logits"] + [f"conv{i}_new" for i in range(4)] + [f"{a}{i}_new" for i in n for a in "kv"])
    with torch.inference_mode():
        torch.onnx.export(step, inputs, dst, input_names=names[0], output_names=names[1], opset_version=20, dynamo=False)


if __name__ == "__main__":
    main(*sys.argv[1:])
