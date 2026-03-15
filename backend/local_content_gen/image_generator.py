"""
image_generator.py
Generates contextual images/diagrams for video scenes.

Strategy:
  - "stack"  → matplotlib memory-stack diagram
  - "code"   → matplotlib syntax-highlighted code block as PNG
  - "list"   → matplotlib styled bullet-list card
  - "stat"   → matplotlib big-number highlight card
  - "quote"  → matplotlib styled quote card
  - "concept"→ SDXL-Turbo (downloaded once, ~2.3B, runs locally) for anything else
"""

import os
import textwrap
import uuid
import traceback

# ── Force non-interactive (headless) backend BEFORE any pyplot import ─────────
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.patches as mpatches


# ── Matplotlib helpers ────────────────────────────────────────────────────────
def _save_fig(fig, out_dir, prefix="visual"):
    name = f"{prefix}_{uuid.uuid4().hex[:6]}.png"
    path = os.path.join(out_dir, name)
    fig.savefig(path, dpi=150, bbox_inches="tight",
                facecolor=fig.get_facecolor(), edgecolor="none")
    plt.close(fig)
    return name   # return just the filename (goes into public/)


def _dark_fig(w=8, h=5):
    fig = plt.figure(figsize=(w, h), facecolor="#0f172a")
    return fig


# ─── Stack diagram ─────────────────────────────────────────────────────────
def _generate_stack(visual_data, out_dir, accent):
    label  = visual_data.get("label", "Call Stack")
    items  = visual_data.get("items", [])
    if not items:
        return None

    fig = _dark_fig(7, max(3, len(items) * 1.1 + 1.2))
    ax  = fig.add_axes([0, 0, 1, 1])
    ax.set_facecolor("#0f172a")
    ax.axis("off")

    ax.text(0.5, 0.97, label, ha="center", va="top",
            color=accent, fontsize=18, fontweight="bold",
            transform=ax.transAxes)

    n    = len(items)
    slot = 0.82 / n
    for i, item in enumerate(items):
        y    = 0.85 - i * slot
        is_top = (i == 0)
        color  = accent if is_top else "#1e293b"
        border = accent if is_top else "#334155"
        txt_c  = "#0f172a" if is_top else "#cbd5e1"

        rect = mpatches.FancyBboxPatch(
            (0.08, y - slot * 0.82), 0.84, slot * 0.80,
            boxstyle="round,pad=0.01",
            linewidth=2, edgecolor=border, facecolor=color,
            transform=ax.transAxes, clip_on=False)
        ax.add_patch(rect)

        ax.text(0.50, y - slot * 0.42, item,
                ha="center", va="center",
                color=txt_c, fontsize=12, fontweight="bold" if is_top else "normal",
                transform=ax.transAxes)

        # Frame number label
        ax.text(0.11, y - slot * 0.42, f"[{n - i - 1}]",
                ha="left", va="center",
                color="#64748b", fontsize=9,
                transform=ax.transAxes)

    return _save_fig(fig, out_dir, "stack")


# ─── Code block ────────────────────────────────────────────────────────────
def _generate_code(visual_data, out_dir, accent):
    lang = visual_data.get("language", "code")
    code = visual_data.get("code", "# no code provided")

    lines  = code.strip().split("\n")
    n_lines = max(len(lines), 1)

    fig = _dark_fig(9, max(3, n_lines * 0.55 + 1.5))
    ax  = fig.add_axes([0, 0, 1, 1])
    ax.set_facecolor("#0d0d0d")
    ax.axis("off")

    # Title bar
    ax.text(0.03, 0.95, lang, ha="left", va="top",
            color=accent, fontsize=12,
            transform=ax.transAxes)

    ax.axhline(0.88, xmin=0.02, xmax=0.98, color="#1e293b", linewidth=1)

    for i, line in enumerate(lines):
        y_pos = 0.82 - i * (0.75 / n_lines)
        # Line number
        ax.text(0.03, y_pos, str(i + 1),
                ha="left", va="top",
                color="#475569", fontsize=10, family="monospace",
                transform=ax.transAxes)
        # Code text
        ax.text(0.08, y_pos, line,
                ha="left", va="top",
                color="#e2e8f0", fontsize=11, family="monospace",
                transform=ax.transAxes)

    return _save_fig(fig, out_dir, "code")


# ─── Bullet list card ───────────────────────────────────────────────────────
def _generate_list(visual_data, out_dir, accent):
    title = visual_data.get("title", "")
    items = visual_data.get("items", [])
    if not items:
        return None

    fig = _dark_fig(8, max(3, len(items) * 0.9 + 1.5))
    ax  = fig.add_axes([0.04, 0.04, 0.92, 0.92])
    ax.set_facecolor("#1e293b")
    ax.axis("off")
    ax.set_xlim(0, 10)
    ax.set_ylim(0, 10)

    # Border
    for spine in ax.spines.values():
        spine.set_edgecolor("#334155")
        spine.set_linewidth(1.5)

    y = 9.4
    if title:
        ax.text(0.3, y, title, ha="left", va="top",
                color=accent, fontsize=15, fontweight="bold")
        y -= 1.2
        ax.axhline(y + 0.5, xmin=0.02, xmax=0.98, color=accent, linewidth=1, alpha=0.4)
        y -= 0.3

    step = (y - 0.4) / max(len(items), 1)
    for item in items:
        wrapped = textwrap.fill(item, 55)
        ax.text(0.6, y, "▸", ha="left", va="top", color=accent, fontsize=13)
        ax.text(1.2, y, wrapped, ha="left", va="top", color="#e2e8f0", fontsize=11)
        y -= step

    return _save_fig(fig, out_dir, "list")


# ─── Stat / highlight ───────────────────────────────────────────────────────
def _generate_stat(visual_data, out_dir, accent):
    value = str(visual_data.get("value", "?"))
    label = visual_data.get("label", "")

    fig = _dark_fig(6, 4)
    ax  = fig.add_axes([0.05, 0.05, 0.90, 0.90])
    ax.set_facecolor("#1e293b")
    ax.axis("off")

    for spine in ax.spines.values():
        spine.set_edgecolor(accent)
        spine.set_linewidth(2)
        spine.set_visible(True)

    ax.text(0.5, 0.58, value, ha="center", va="center",
            color=accent, fontsize=60, fontweight="black",
            transform=ax.transAxes)
    if label:
        ax.text(0.5, 0.22, label, ha="center", va="center",
                color="#94a3b8", fontsize=16,
                transform=ax.transAxes)

    return _save_fig(fig, out_dir, "stat")


# ─── Quote card ─────────────────────────────────────────────────────────────
def _generate_quote(visual_data, out_dir, accent):
    text   = visual_data.get("text", "")
    source = visual_data.get("source", "")
    if not text:
        return None

    wrapped = textwrap.fill(f'"{text}"', 60)
    fig     = _dark_fig(8, 4)
    ax      = fig.add_axes([0, 0, 1, 1])
    ax.set_facecolor("#0f172a")
    ax.axis("off")

    # Accent bar on left
    ax.axvline(0.04, ymin=0.15, ymax=0.85, color=accent, linewidth=5)

    ax.text(0.10, 0.60, wrapped, ha="left", va="center",
            color="#e2e8f0", fontsize=14, style="italic",
            transform=ax.transAxes, wrap=True)

    if source:
        ax.text(0.10, 0.22, f"— {source}", ha="left", va="center",
                color=accent, fontsize=12,
                transform=ax.transAxes)

    return _save_fig(fig, out_dir, "quote")


# ─── SDXL-Turbo fallback (concept images) ──────────────────────────────────
_sdxl_pipe = None

def _load_sdxl():
    global _sdxl_pipe
    if _sdxl_pipe is not None:
        return _sdxl_pipe
    try:
        from diffusers import AutoPipelineForText2Image
        import torch
        print("Loading SDXL-Turbo for image generation...")
        _sdxl_pipe = AutoPipelineForText2Image.from_pretrained(
            "stabilityai/sdxl-turbo",
            torch_dtype=torch.float32,
            variant="fp16" if torch.cuda.is_available() else None,
        )
        if torch.cuda.is_available():
            _sdxl_pipe = _sdxl_pipe.to("cuda")
        print("SDXL-Turbo loaded.")
        return _sdxl_pipe
    except Exception as e:
        print(f"Could not load SDXL-Turbo: {e}. Will use matplotlib fallback.")
        return None


def _generate_concept(prompt, out_dir, fallback_visual, accent):
    """Try SDXL-Turbo; if unavailable, fall back to a list card."""
    pipe = _load_sdxl()
    if pipe is not None:
        try:
            image = pipe(
                prompt=f"Educational diagram, clean vector illustration: {prompt}",
                num_inference_steps=4,
                guidance_scale=0.0,
            ).images[0]
            name = f"concept_{uuid.uuid4().hex[:6]}.png"
            path = os.path.join(out_dir, name)
            image.save(path)
            return name
        except Exception as e:
            print(f"SDXL generation failed: {e}. Using fallback.")
    # Fallback: render whatever data we have as a list
    if fallback_visual:
        return _generate_list(fallback_visual, out_dir, accent)
    return None


# ─── Public API ─────────────────────────────────────────────────────────────
def generate_scene_image(visual_data, out_dir, accent="#38bdf8"):
    """
    Given a scene's visual dict and output dir, generate a PNG and return its filename.
    Returns None if generation fails or visual_data is empty.
    """
    if not visual_data:
        return None

    vtype = visual_data.get("type", "")

    try:
        if vtype == "stack":
            return _generate_stack(visual_data, out_dir, accent)
        elif vtype == "code":
            return _generate_code(visual_data, out_dir, accent)
        elif vtype == "list":
            return _generate_list(visual_data, out_dir, accent)
        elif vtype == "stat":
            return _generate_stat(visual_data, out_dir, accent)
        elif vtype == "quote":
            return _generate_quote(visual_data, out_dir, accent)
        else:
            # Unknown type — try SDXL on the label/title as prompt
            prompt = visual_data.get("label") or visual_data.get("title") or vtype
            return _generate_concept(prompt, out_dir, visual_data, accent)
    except Exception as e:
        print(f"Image generation failed for type '{vtype}': {e}")
        traceback.print_exc()
        return None
