"""
beatnet.model — a small causal Temporal Convolutional Network.

Design constraints, in priority order:
  1. Causal. At runtime it predicts the *current* frame from current + past
     frames only — no peeking into the future, so it adds zero latency beyond
     the FFT the analyzer already pays.
  2. Cheap. ~30k params, 4 dilated conv layers. A forward pass over its
     ~31-frame receptive field is microseconds on a CPU at the 86 Hz hop rate.
  3. Per-frame, multi-output. Emits independent kick and hat logits every frame
     (sigmoid, not softmax — a frame can be both, or neither).

Dilations double each layer (1,2,4,8) so the receptive field grows
exponentially — ~360 ms of context, plenty to disambiguate a kick attack from
its decay tail, while staying tiny.
"""
from __future__ import annotations

import torch
import torch.nn as nn
import torch.nn.functional as F


class _CausalBlock(nn.Module):
    """Dilated causal conv → ReLU → dropout, wrapped in a residual."""

    def __init__(self, channels: int, kernel: int, dilation: int,
                 dropout: float) -> None:
        super().__init__()
        self.pad = (kernel - 1) * dilation
        self.conv = nn.Conv1d(channels, channels, kernel, dilation=dilation)
        self.drop = nn.Dropout(dropout)

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        # Left-pad only → the conv at time t sees [t-pad .. t], never the future.
        y = F.pad(x, (self.pad, 0))
        y = F.relu(self.conv(y))
        y = self.drop(y)
        return x + y


class BeatTCN(nn.Module):
    """
    Causal TCN with two output paths:

      trunk (dilations 1..2^(n_blocks-1))  → kick/hat head   [fast events]
      drop branch (dilations 16..128 on the trunk features)
                                           → drop head        [slow events]

    Drops need seconds of build context that the ~1.5 s trunk can't see; the
    drop branch's extra dilated blocks extend the drop head's receptive field
    to ~7 s while leaving kick/hat behavior completely untouched. With
    drop_head=False the module is identical to the original two-class model,
    so old checkpoints load unchanged.
    """

    DROP_DILATIONS = (16, 32, 64, 128)

    def __init__(self, n_mels: int, channels: int = 32, n_blocks: int = 4,
                 kernel: int = 3, dropout: float = 0.1, n_out: int = 2,
                 drop_head: bool = False) -> None:
        super().__init__()
        self.n_mels = n_mels
        self.channels = channels
        self.n_blocks = n_blocks
        self.kernel = kernel
        self.n_out = n_out
        self.drop_head = drop_head

        self.inp = nn.Conv1d(n_mels, channels, 1)
        self.blocks = nn.ModuleList([
            _CausalBlock(channels, kernel, 2 ** i, dropout)
            for i in range(n_blocks)
        ])
        self.head = nn.Conv1d(channels, n_out, 1)
        if drop_head:
            self.drop_blocks = nn.ModuleList([
                _CausalBlock(channels, kernel, d, dropout)
                for d in self.DROP_DILATIONS
            ])
            self.drop_out = nn.Conv1d(channels, 1, 1)

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        """x: [B, n_mels, T] → logits [B, n_out(+1 if drop head), T]."""
        h = F.relu(self.inp(x))
        for block in self.blocks:
            h = block(h)
        out = self.head(h)
        if self.drop_head:
            d = h
            for block in self.drop_blocks:
                d = block(d)
            out = torch.cat([out, self.drop_out(d)], dim=1)
        return out

    @property
    def receptive_field(self) -> int:
        rf = 1 + sum((self.kernel - 1) * (2 ** i) for i in range(self.n_blocks))
        if self.drop_head:
            rf += sum((self.kernel - 1) * d for d in self.DROP_DILATIONS)
        return rf

    def hparams(self) -> dict:
        return {
            "channels": self.channels,
            "n_blocks": self.n_blocks,
            "kernel": self.kernel,
            "n_out": self.n_out,
            "drop_head": self.drop_head,
        }
