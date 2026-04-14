"""
AI Image Style Transformer
ControlNet Canny — edge-locked style transfer for drawings.

All tunable settings live in config.json next to this script.
Edit that file to change styles, thresholds, and API token.
"""

import tkinter as tk
from tkinter import filedialog, ttk, messagebox
import threading
import os
import io
import json
import time
import requests
from pathlib import Path
from PIL import Image, ImageTk, ImageOps


# ---------------------------------------------------------------------------
CONFIG_PATH = Path(__file__).parent / "config.json"

def load_config() -> dict:
    if not CONFIG_PATH.exists():
        messagebox.showerror(
            "Konfiguration fehlt",
            f"config.json not found at:\n{CONFIG_PATH}\n\n"
            "Please place config.json next to this script.")
        raise SystemExit(1)
    with open(CONFIG_PATH, "r", encoding="utf-8") as f:
        return json.load(f)


# ---------------------------------------------------------------------------
BG         = "#1a1a2e"
PANEL      = "#16213e"
ACCENT     = "#e94560"
ACCENT2    = "#0f3460"
TEXT       = "#eaeaea"
TEXT_MUTED = "#888"
FONT_H1    = ("Georgia", 18, "bold")
FONT_H2    = ("Georgia", 11, "bold")
FONT_BODY  = ("Courier New", 10)
FONT_BTN   = ("Courier New", 11, "bold")


def fit_image(img, max_w, max_h):
    img_copy = img.copy()
    img_copy.thumbnail((max_w, max_h), Image.LANCZOS)
    return ImageTk.PhotoImage(img_copy)


# ---------------------------------------------------------------------------
class ImageTransformerApp:

    CANVAS_W = 370
    CANVAS_H = 310

    def __init__(self, root):
        self.root   = root
        self.config = load_config()
        self.root.title("AI Image Style Transformer")
        self.root.configure(bg=BG)
        self.root.resizable(True, True)
        self.selected_file = None
        self.result_image  = None
        self.save_path     = None
        self._build_ui()

    # ------------------------------------------------------------------
    def _build_ui(self):
        root = self.root

        header = tk.Frame(root, bg=ACCENT2, pady=14)
        header.pack(fill=tk.X)
        tk.Label(header, text="KI BILDSTIL-TRANSFORMIERER",
                 font=FONT_H1, bg=ACCENT2, fg=TEXT).pack()
        self._ctrl = tk.Frame(root, bg=PANEL, padx=24, pady=18)
        self._ctrl.pack(fill=tk.X)
        self._build_controls()

        btn_row = tk.Frame(root, bg=BG, pady=14)
        btn_row.pack()
        self.exec_btn = tk.Button(
            btn_row, text="BILD TRANSFORMIEREN",
            font=FONT_BTN, bg=ACCENT, fg="white",
            activebackground="#c73652", activeforeground="white",
            relief="flat", bd=0, padx=24, pady=10,
            cursor="hand2", command=self._execute)
        self.exec_btn.pack()

        self.status_var = tk.StringVar(value="Bereit — bitte ein Bild auswählen.")
        tk.Label(root, textvariable=self.status_var,
                 font=("Courier New", 9, "italic"),
                 bg=BG, fg=TEXT_MUTED).pack(pady=(0, 6))

        preview = tk.Frame(root, bg=BG)
        preview.pack(fill=tk.BOTH, expand=True, padx=24, pady=(0, 16))
        for col, title in enumerate(["Original", "Transformiert"]):
            tk.Label(preview, text=title, font=FONT_H2,
                     bg=BG, fg=TEXT).grid(row=0, column=col, pady=(0, 6))
            canvas = tk.Canvas(preview, width=self.CANVAS_W, height=self.CANVAS_H,
                               bg=ACCENT2, relief="flat",
                               highlightthickness=1, highlightbackground=ACCENT)
            canvas.grid(row=1, column=col, padx=10)
            canvas.create_text(self.CANVAS_W // 2, self.CANVAS_H // 2,
                               text="— no image —", fill=TEXT_MUTED, font=FONT_BODY)
            if col == 0:
                self.before_canvas = canvas
            else:
                self.after_canvas = canvas
        preview.columnconfigure(0, weight=1)
        preview.columnconfigure(1, weight=1)

        self.save_btn = self._btn(root, "Ergebnis speichern unter…",
                                  self._save_dialog, padx=16, pady=6)
        self.save_btn.config(state=tk.DISABLED)
        self.save_btn.pack(pady=(0, 18))

    def _build_controls(self):
        ctrl = self._ctrl
        for w in ctrl.winfo_children():
            w.destroy()

        def lbl(text, row):
            tk.Label(ctrl, text=text, font=FONT_BODY, bg=PANEL,
                     fg=TEXT_MUTED, anchor="w").grid(
                     row=row, column=0, sticky="w", padx=(0, 10), pady=6)

        def entry(var, row, width=44, show=None):
            kw = {"show": show} if show else {}
            e = tk.Entry(ctrl, textvariable=var, font=FONT_BODY,
                         bg=ACCENT2, fg=TEXT, insertbackground=TEXT,
                         relief="flat", bd=6, width=width, **kw)
            e.grid(row=row, column=1, sticky="w", pady=6)
            return e

        # Row 0 — file picker
        lbl("Dein Bild", 0)
        file_row = tk.Frame(ctrl, bg=PANEL)
        file_row.grid(row=0, column=1, sticky="w", pady=6)
        file_text = "No file selected"
        if self.selected_file:
            name = Path(self.selected_file).name
            file_text = name if len(name) <= 36 else "…" + name[-34:]
        self.file_label = tk.Label(file_row, text=file_text,
                                   font=FONT_BODY, bg=PANEL,
                                   fg=TEXT if self.selected_file else TEXT_MUTED,
                                   width=34, anchor="w")
        self.file_label.pack(side=tk.LEFT)
        self._btn(file_row, "Durchsuchen…", self._select_file,
                  padx=8, pady=3).pack(side=tk.LEFT, padx=(8, 0))

        # Row 1 — output name
        lbl("Ausgabename", 1)
        if not hasattr(self, "name_var"):
            self.name_var = tk.StringVar(value="output")
        entry(self.name_var, 1, width=30)

        # Row 2 — subject
        lbl("Name deines Bildes", 2)
        if not hasattr(self, "subject_var"):
            self.subject_var = tk.StringVar(value="")
        entry(self.subject_var, 2, width=46)

        # Row 3 — style dropdown
        lbl("Kunststil", 3)
        style_names = list(self.config["art_styles"].keys())
        if not hasattr(self, "style_var"):
            self.style_var = tk.StringVar(value=style_names[0])
        self._style_cb = ttk.Combobox(ctrl, textvariable=self.style_var,
                                      values=style_names, state="readonly",
                                      width=28, font=FONT_BODY)
        self._style_cb.grid(row=3, column=1, sticky="w", pady=6)

        # Row 4 — reload button
        self._btn(ctrl, "↺  Konfig neu laden", self._reload_config,
                  padx=8, pady=2).grid(row=4, column=1, sticky="w", pady=4)

    # ------------------------------------------------------------------
    def _btn(self, parent, text, cmd, **kw):
        return tk.Button(parent, text=text, font=FONT_BTN,
                         bg=ACCENT2, fg=TEXT, activebackground=ACCENT,
                         activeforeground="white", relief="flat", bd=0,
                         cursor="hand2", command=cmd, **kw)

    def _reload_config(self):
        try:
            self.config = load_config()
            self._build_controls()
            self._set_status("Konfiguration neu geladen.")
        except Exception as e:
            messagebox.showerror("Konfigurationsfehler", f"Neu laden fehlgeschlagen:\n{e}")

    def _select_file(self):
        path = filedialog.askopenfilename(
            title="Quellbild auswählen",
            filetypes=[("Bilder", "*.jpg *.jpeg *.png *.bmp *.webp *.tiff"),
                       ("Alle Dateien", "*.*")])
        if not path:
            return
        self.selected_file = path
        name = Path(path).name
        self.file_label.config(
            text=name if len(name) <= 36 else "…" + name[-34:], fg=TEXT)
        self.name_var.set(Path(path).stem + "_styled")
        self._draw_image(Image.open(path), self.before_canvas)
        self._set_status("Image loaded. Choose a style and press Transform.")

    def _draw_image(self, img, canvas):
        photo = fit_image(img, self.CANVAS_W - 10, self.CANVAS_H - 10)
        canvas.delete("all")
        canvas.create_image(self.CANVAS_W // 2, self.CANVAS_H // 2,
                            anchor=tk.CENTER, image=photo)
        canvas.image = photo

    def _execute(self):
        if not self.selected_file:
            messagebox.showwarning("Kein Bild", "Bitte zuerst ein Quellbild auswählen.")
            return
        token = (self.config.get("replicate_api_token", "") or
                 os.environ.get("REPLICATE_API_TOKEN", "")).strip()
        if not token:
            messagebox.showwarning("Kein Token",
                                   "replicate_api_token in config.json setzen oder "
                                   "die Umgebungsvariable REPLICATE_API_TOKEN verwenden.")
            return
        self.exec_btn.config(state=tk.DISABLED, text="Verarbeitung…")
        self.save_btn.config(state=tk.DISABLED)
        self._set_status("Starting…")
        threading.Thread(target=self._worker, args=(token,), daemon=True).start()

    # ------------------------------------------------------------------
    def _worker(self, token):
        try:
            cfg      = self.config
            defaults = cfg["defaults"]
            styles   = cfg["art_styles"]

            style_name = self.style_var.get()
            style_cfg  = styles.get(style_name, {})
            pos_prompt = style_cfg.get("prompt", "")
            neg_prompt = style_cfg.get("negative_prompt", "")
            subject    = self.subject_var.get().strip()

            edge_thresh = int(defaults["edge_threshold"])
            edge_infl   = float(defaults["edge_influence"])
            guidance    = float(defaults["guidance_scale"])
            steps       = int(defaults["num_inference_steps"])
            resolution  = str(defaults["image_resolution"])
            global_neg  = cfg.get("global_negative_prompt", "")
            model       = cfg.get("model", "jagilley/controlnet-canny")

            if subject:
                prompt = f"{subject}, {pos_prompt}, {subject}"
            else:
                prompt = pos_prompt
            negative = f"{neg_prompt}, {global_neg}".strip(", ")

            auth_headers = {"Authorization": f"Bearer {token}"}

            # Step 1: prepare and upload
            self._set_status("Preparing image…")
            img = Image.open(self.selected_file).convert("RGB")
            img = ImageOps.invert(img)   # invert so edges blend, not paste

            max_px = int(resolution)
            w, h   = img.size
            scale  = min(max_px / max(w, h), 1.0)
            new_w  = max(8, (int(w * scale) // 8) * 8)
            new_h  = max(8, (int(h * scale) // 8) * 8)
            if (new_w, new_h) != (w, h):
                img = img.resize((new_w, new_h), Image.LANCZOS)
            self._set_status(f"Uploading at {new_w}×{new_h}…")

            buf = io.BytesIO()
            img.save(buf, format="PNG")
            buf.seek(0)
            upload = requests.post(
                "https://api.replicate.com/v1/files",
                headers=auth_headers,
                files={"content": ("image.png", buf, "image/png")},
                timeout=60)
            if not upload.ok:
                raise ValueError(f"Upload failed {upload.status_code}: {upload.text}")
            image_url = upload.json()["urls"]["get"]

            # Step 2: fetch version
            self._set_status("Fetching model version…")
            ver_resp = requests.get(
                f"https://api.replicate.com/v1/models/{model}/versions",
                headers=auth_headers, timeout=30)
            if not ver_resp.ok:
                raise ValueError(f"Could not fetch versions: {ver_resp.text}")
            versions = ver_resp.json().get("results", [])
            if not versions:
                raise ValueError("No versions found for model.")
            version = versions[0]["id"]

            # Step 3: prediction
            payload = {
                "version": version,
                "input": {
                    "image":                         image_url,
                    "prompt":                        prompt,
                    "negative_prompt":               negative,
                    "low_threshold":                 edge_thresh,
                    "high_threshold":                min(edge_thresh * 2, 255),
                    "guidance_scale":                guidance,
                    "num_inference_steps":           steps,
                    "image_resolution":              resolution,
                    "controlnet_conditioning_scale": edge_infl,
                    "num_outputs":                   1,
                },
            }
            json_headers = {**auth_headers,
                            "Content-Type": "application/json",
                            "Prefer": "wait"}

            self._set_status(f"Applying '{style_name}'… (30–90 s)")
            resp = requests.post(
                "https://api.replicate.com/v1/predictions",
                json=payload, headers=json_headers, timeout=120)
            if not resp.ok:
                try:
                    err = resp.json().get("detail", resp.text)
                except Exception:
                    err = resp.text
                raise ValueError(f"HTTP {resp.status_code}: {err}")

            prediction = resp.json()
            pred_id = prediction.get("id")
            status  = prediction.get("status")

            # Step 4: poll
            elapsed = 0
            while status not in ("succeeded", "failed", "canceled"):
                time.sleep(3)
                elapsed += 3
                self._set_status(f"Processing… {elapsed}s (status: {status})")
                poll = requests.get(
                    f"https://api.replicate.com/v1/predictions/{pred_id}",
                    headers=json_headers, timeout=30)
                poll.raise_for_status()
                prediction = poll.json()
                status = prediction.get("status")

            if status != "succeeded":
                raise ValueError(f"Prediction {status}: {prediction.get('error', 'unknown')}")

            output = prediction.get("output")
            if not output:
                raise ValueError("Replicate returned no output.")
            result_url = output[-1] if isinstance(output, list) else output

            # Step 5: download & save
            self._set_status("Downloading result…")
            dl = requests.get(result_url, timeout=60)
            dl.raise_for_status()
            self.result_image = Image.open(io.BytesIO(dl.content))

            out_name = self.name_var.get().strip() or "output"
            out_dir  = os.path.dirname(self.selected_file)
            self.save_path = os.path.join(out_dir, f"{out_name}.png")
            self.result_image.save(self.save_path)

            self.root.after(0, self._on_success)

        except Exception as exc:
            self.root.after(0, self._on_error, str(exc))

    # ------------------------------------------------------------------
    def _on_success(self):
        self._draw_image(self.result_image, self.after_canvas)
        self._set_status(f"Fertig! Gespeichert → {self.save_path}")
        self.exec_btn.config(state=tk.NORMAL, text="✦  BILD TRANSFORMIEREN  ✦")
        self.save_btn.config(state=tk.NORMAL)

    def _on_error(self, message):
        self._set_status(f"Fehler: {message}")
        messagebox.showerror("Fehler", f"Ein Fehler ist aufgetreten:\n\n{message}")
        self.exec_btn.config(state=tk.NORMAL, text="BILD TRANSFORMIEREN ")

    def _set_status(self, msg):
        self.root.after(0, lambda: self.status_var.set(msg))

    def _save_dialog(self):
        if not self.result_image:
            return
        path = filedialog.asksaveasfilename(
            title="Transformiertes Bild speichern",
            defaultextension=".png",
            initialfile=self.name_var.get() or "output",
            filetypes=[("PNG", "*.png"), ("JPEG", "*.jpg"),
                       ("WebP", "*.webp"), ("Alle Dateien", "*.*")])
        if path:
            self.result_image.save(path)
            messagebox.showinfo("Gespeichert", f"Bild gespeichert unter:\n{path}")


# ---------------------------------------------------------------------------
if __name__ == "__main__":
    root = tk.Tk()
    root.minsize(860, 620)
    app = ImageTransformerApp(root)
    root.mainloop()