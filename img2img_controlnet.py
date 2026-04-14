"""
KI Bildstil-Transformierer
ControlNet Canny — alle Einstellungen direkt in der GUI.
"""

import tkinter as tk
from tkinter import filedialog, ttk, messagebox
import threading
import os
import io
import time
import requests
from pathlib import Path
from PIL import Image, ImageTk, ImageOps


# ---------------------------------------------------------------------------
ART_STYLES = {
    "Van Gogh": (
        "painting by Vincent van Gogh, thick swirling impasto brushstrokes, "
        "vivid yellows and cobalt blues, post-impressionist, expressive, heavy texture",
        "photo, realistic, 3d, smooth, flat, comic, cartoon, anime, digital, outline, lineart",
    ),
    "Rembrandt": (
        "oil painting by Rembrandt van Rijn, dramatic chiaroscuro, deep warm shadows, "
        "golden candlelight, dark background, old master baroque, museum quality",
        "photo, realistic, bright, flat, cartoon, anime, modern, digital, outline",
    ),
    "Aquarell": (
        "watercolor painting, soft translucent washes, blooming wet edges, "
        "pastel tones, visible paper texture, loose expressive brushstrokes",
        "photo, realistic, 3d, oil paint, hard lines, cartoon, digital, dark, outline",
    ),
    "Impressionismus": (
        "impressionist oil painting, Claude Monet style, loose broken brushstrokes, "
        "dappled natural light, vibrant complementary colors, plein air, painterly texture",
        "photo, realistic, sharp lines, anime, digital, flat, cartoon, 3d, outline",
    ),
    "Bleistiftzeichnung": (
        "detailed pencil drawing, graphite sketch on white paper, "
        "fine cross-hatching, careful shading, black and white, sketchbook, hand-drawn",
        "color, paint, digital, cartoon, anime, photo, 3d",
    ),
    "Kohlezeichnung": (
        "charcoal drawing on textured paper, expressive dark strokes, "
        "smudged tonal shading, strong black and white contrast, raw gestural marks",
        "color, paint, digital, cartoon, photo, 3d, smooth",
    ),
    "Ölgemälde": (
        "classical oil painting, rich impasto brushwork, old masters technique, "
        "warm glazed colors, luminous depth, museum quality fine art",
        "comic, cartoon, anime, digital, flat, photo, 3d, sketch, outline",
    ),
    "Anime": (
        "anime illustration, clean cel-shaded coloring, vibrant saturated colors, "
        "soft gradients, professional anime studio quality, expressive style",
        "photo, realistic, oil paint, watercolor, western cartoon, 3d, rough, outline",
    ),
    "Kinderbuch": (
        "children's book illustration, warm friendly colors, soft rounded shapes, "
        "gentle color fills, storybook painting style, wholesome, gouache and ink",
        "dark, scary, realistic, photo, 3d, anime, harsh shadows, outline",
    ),
    "Cartoon": (
        "cartoon illustration, bright flat color fills, bold clean style, "
        "expressive coloring, animated TV show quality",
        "photo, realistic, oil paint, watercolor, anime, 3d, dark, gritty, outline",
    ),
    "Pop Art": (
        "pop art painting, Roy Lichtenstein style, bold flat graphic colors, "
        "halftone dot pattern, thick black outlines, high contrast, retro 1960s",
        "realistic, photo, soft, watercolor, oil paint, anime, 3d, dark",
    ),
    "Jugendstil": (
        "Art Nouveau illustration, Alphonse Mucha style, elegant flowing organic lines, "
        "ornate botanical motifs, muted jewel tones, decorative fine art",
        "cartoon, anime, modern, digital, 3d, photo, rough, outline",
    ),
    "Fantasy": (
        "epic fantasy concept art illustration, dramatic cinematic lighting, "
        "highly detailed painterly style, magical atmospheric depth, rich color palette",
        "comic strip, flat anime, photo, 3d render, rough, cartoon, outline",
    ),
    "Pixel Art": (
        "retro 16-bit pixel art, crisp visible pixels, limited color palette, "
        "SNES era video game sprite style, sharp pixel edges, no anti-aliasing",
        "smooth, realistic, photo, oil paint, watercolor, blurry, 3d",
    ),
}

GLOBAL_NEGATIVE = (
    "blurry, low quality, bad anatomy, ugly, deformed, extra limbs, "
    "watermark, signature, text, logo, out of frame"
)

REPLICATE_MODEL = "jagilley/controlnet-canny"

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


class ImageTransformerApp:

    CANVAS_W = 370
    CANVAS_H = 310

    def __init__(self, root):
        self.root = root
        self.root.title("KI Bildstil-Transformierer")
        self.root.configure(bg=BG)
        self.root.resizable(True, True)
        self.selected_file = None
        self.result_image  = None
        self.save_path     = None
        self._build_ui()

    def _build_ui(self):
        root = self.root

        header = tk.Frame(root, bg=ACCENT2, pady=14)
        header.pack(fill=tk.X)
        tk.Label(header, text="KI BILDSTIL-TRANSFORMIERER",
                 font=FONT_H1, bg=ACCENT2, fg=TEXT).pack()

        ctrl = tk.Frame(root, bg=PANEL, padx=24, pady=18)
        ctrl.pack(fill=tk.X)

        def lbl(text, row):
            tk.Label(ctrl, text=text, font=FONT_BODY, bg=PANEL,
                     fg=TEXT_MUTED, anchor="w").grid(
                     row=row, column=0, sticky="w", padx=(0, 10), pady=5)

        def entry(var, row, width=44, show=None):
            kw = {"show": show} if show else {}
            e = tk.Entry(ctrl, textvariable=var, font=FONT_BODY,
                         bg=ACCENT2, fg=TEXT, insertbackground=TEXT,
                         relief="flat", bd=6, width=width, **kw)
            e.grid(row=row, column=1, sticky="w", pady=5)
            return e

        def hint(text, row):
            tk.Label(ctrl, text=text, font=("Courier New", 8),
                     bg=PANEL, fg=TEXT_MUTED).grid(
                     row=row, column=2, sticky="w", padx=(8, 0))

        def mkslider(row, var, from_, to, resolution, hint_text):
            sf = tk.Frame(ctrl, bg=PANEL)
            sf.grid(row=row, column=1, sticky="w", pady=5)
            tk.Scale(sf, from_=from_, to=to, resolution=resolution,
                     orient=tk.HORIZONTAL, variable=var,
                     length=220, bg=PANEL, fg=TEXT, troughcolor=ACCENT2,
                     activebackground=ACCENT, highlightthickness=0,
                     font=("Courier New", 8)).pack(side=tk.LEFT)
            tk.Label(sf, textvariable=var, font=FONT_BODY,
                     bg=PANEL, fg=ACCENT, width=5).pack(side=tk.LEFT, padx=6)
            hint(hint_text, row)

        # Row 0 — Quellbild
        lbl("Quellbild", 0)
        file_row = tk.Frame(ctrl, bg=PANEL)
        file_row.grid(row=0, column=1, sticky="w", pady=5)
        self.file_label = tk.Label(file_row, text="Keine Datei ausgewählt",
                                   font=FONT_BODY, bg=PANEL, fg=TEXT_MUTED,
                                   width=34, anchor="w")
        self.file_label.pack(side=tk.LEFT)
        self._btn(file_row, "Durchsuchen…", self._select_file,
                  padx=8, pady=3).pack(side=tk.LEFT, padx=(8, 0))

        # Row 2 — Ausgabename
        lbl("Ausgabename", 1)
        self.name_var = tk.StringVar(value="ausgabe")
        entry(self.name_var, 1, width=30)

        # Row 3 — Bildinhalt
        lbl("Bildinhalt", 2)
        self.subject_var = tk.StringVar(value="")
        entry(self.subject_var, 2, width=46)

        # Row 4 — Kunststil
        lbl("Kunststil", 3)
        self.style_var = tk.StringVar(value=list(ART_STYLES.keys())[0])
        ttk.Combobox(ctrl, textvariable=self.style_var,
                     values=list(ART_STYLES.keys()),
                     state="readonly", width=28,
                     font=FONT_BODY).grid(row=3, column=1, sticky="w", pady=5)

        # Row 5 — Kantenerkennung
        lbl("Kantenerkennung", 4)
        self.edge_var = tk.IntVar(value=80)
        mkslider(4, self.edge_var, 20, 200, 10,
                 "Niedrig = feine Details · Hoch = nur starke Konturen")

        # Row 6 — Kanteneinfluss
        lbl("Kanteneinfluss", 5)
        self.conditioning_var = tk.DoubleVar(value=0.8)
        mkslider(5, self.conditioning_var, 0.1, 1.0, 0.05,
                 "1.0 = Kanten strikt · 0.5 = Kanten als Hinweis · 0.1 = locker")

        # Row 7 — Stilstärke
        lbl("Stilstärke", 6)
        self.guidance_var = tk.DoubleVar(value=9.0)
        mkslider(6, self.guidance_var, 3.0, 20.0, 0.5,
                 "Wie stark der Kunststil angewendet wird (7–12 empfohlen)")

        # Transformieren-Button
        btn_row = tk.Frame(root, bg=BG, pady=14)
        btn_row.pack()
        self.exec_btn = tk.Button(
            btn_row, text="BILD TRANSFORMIEREN",
            font=FONT_BTN, bg=ACCENT, fg="white",
            activebackground="#c73652", activeforeground="white",
            relief="flat", bd=0, padx=24, pady=10,
            cursor="hand2", command=self._execute)
        self.exec_btn.pack()

        # Statuszeile
        self.status_var = tk.StringVar(value="Bereit — bitte ein Bild auswählen.")
        tk.Label(root, textvariable=self.status_var,
                 font=("Courier New", 9, "italic"),
                 bg=BG, fg=TEXT_MUTED).pack(pady=(0, 6))

        # Vorher / Nachher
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
                               text="— kein Bild —", fill=TEXT_MUTED, font=FONT_BODY)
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

    def _btn(self, parent, text, cmd, **kw):
        return tk.Button(parent, text=text, font=FONT_BTN,
                         bg=ACCENT2, fg=TEXT, activebackground=ACCENT,
                         activeforeground="white", relief="flat", bd=0,
                         cursor="hand2", command=cmd, **kw)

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
        self.name_var.set(Path(path).stem + "_stilisiert")
        self._draw_image(Image.open(path), self.before_canvas)
        self._set_status("Bild geladen. Stil wählen und Transformieren drücken.")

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
        token = "" #Token hier--------------------------------------------
        if not token or token == "DEIN_TOKEN_HIER":
            messagebox.showwarning("Kein Token",
                                   "Bitte den API Token im Quellcode eintragen.")
            return
        self.exec_btn.config(state=tk.DISABLED, text="Verarbeitung…")
        self.save_btn.config(state=tk.DISABLED)
        self._set_status("Starte…")
        threading.Thread(target=self._worker, args=(token,), daemon=True).start()

    def _worker(self, token):
        try:
            style_name   = self.style_var.get()
            pos_prompt, neg_prompt = ART_STYLES[style_name]
            subject      = self.subject_var.get().strip()
            edge_thresh  = int(self.edge_var.get())
            conditioning = float(self.conditioning_var.get())
            guidance     = float(self.guidance_var.get())

            if subject:
                prompt = f"{subject}, {pos_prompt}, {subject}"
            else:
                prompt = pos_prompt
            negative = f"{neg_prompt}, {GLOBAL_NEGATIVE}"

            auth_headers = {"Authorization": f"Bearer {token}"}

            # Schritt 1: Bild vorbereiten und hochladen
            self._set_status("Bild wird vorbereitet…")
            img = Image.open(self.selected_file).convert("RGB")
            img = ImageOps.invert(img)

            w, h  = img.size
            scale = min(512 / max(w, h), 1.0)
            new_w = max(8, (int(w * scale) // 8) * 8)
            new_h = max(8, (int(h * scale) // 8) * 8)
            if (new_w, new_h) != (w, h):
                img = img.resize((new_w, new_h), Image.LANCZOS)
            self._set_status(f"Bild wird hochgeladen ({new_w}×{new_h})…")

            buf = io.BytesIO()
            img.save(buf, format="PNG")
            buf.seek(0)
            upload = requests.post(
                "https://api.replicate.com/v1/files",
                headers=auth_headers,
                files={"content": ("bild.png", buf, "image/png")},
                timeout=60)
            if not upload.ok:
                raise ValueError(f"Upload fehlgeschlagen {upload.status_code}: {upload.text}")
            image_url = upload.json()["urls"]["get"]

            # Schritt 2: Modellversion abrufen
            self._set_status("Modellversion wird abgerufen…")
            ver_resp = requests.get(
                f"https://api.replicate.com/v1/models/{REPLICATE_MODEL}/versions",
                headers=auth_headers, timeout=30)
            if not ver_resp.ok:
                raise ValueError(f"Versionen nicht abrufbar: {ver_resp.text}")
            versions = ver_resp.json().get("results", [])
            if not versions:
                raise ValueError("Keine Versionen für das Modell gefunden.")
            version = versions[0]["id"]

            # Schritt 3: Vorhersage erstellen
            payload = {
                "version": version,
                "input": {
                    "image":                         image_url,
                    "prompt":                        prompt,
                    "negative_prompt":               negative,
                    "low_threshold":                 edge_thresh,
                    "high_threshold":                min(edge_thresh * 2, 255),
                    "guidance_scale":                guidance,
                    "num_inference_steps":           50,
                    "image_resolution":              "512",
                    "controlnet_conditioning_scale": conditioning,
                    "num_outputs":                   1,
                },
            }
            json_headers = {**auth_headers,
                            "Content-Type": "application/json",
                            "Prefer": "wait"}

            self._set_status(f"Stil '{style_name}' wird angewendet… (30–90 Sek.)")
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

            # Schritt 4: Auf Ergebnis warten
            elapsed = 0
            while status not in ("succeeded", "failed", "canceled"):
                time.sleep(3)
                elapsed += 3
                self._set_status(f"Verarbeitung… {elapsed}s (Status: {status})")
                poll = requests.get(
                    f"https://api.replicate.com/v1/predictions/{pred_id}",
                    headers=json_headers, timeout=30)
                poll.raise_for_status()
                prediction = poll.json()
                status = prediction.get("status")

            if status != "succeeded":
                raise ValueError(f"Vorhersage {status}: {prediction.get('error', 'unbekannt')}")

            output = prediction.get("output")
            if not output:
                raise ValueError("Replicate hat kein Ergebnis zurückgegeben.")
            result_url = output[-1] if isinstance(output, list) else output

            # Schritt 5: Herunterladen und speichern
            self._set_status("Ergebnis wird heruntergeladen…")
            dl = requests.get(result_url, timeout=60)
            dl.raise_for_status()
            self.result_image = Image.open(io.BytesIO(dl.content))

            out_name = self.name_var.get().strip() or "ausgabe"
            out_dir  = os.path.dirname(self.selected_file)
            self.save_path = os.path.join(out_dir, f"{out_name}.png")
            self.result_image.save(self.save_path)

            self.root.after(0, self._on_success)

        except Exception as exc:
            self.root.after(0, self._on_error, str(exc))

    def _on_success(self):
        self._draw_image(self.result_image, self.after_canvas)
        self._set_status(f"Fertig! Gespeichert → {self.save_path}")
        self.exec_btn.config(state=tk.NORMAL, text="BILD TRANSFORMIEREN")
        self.save_btn.config(state=tk.NORMAL)

    def _on_error(self, message):
        self._set_status(f"Fehler: {message}")
        messagebox.showerror("Fehler", f"Ein Fehler ist aufgetreten:\n\n{message}")
        self.exec_btn.config(state=tk.NORMAL, text="BILD TRANSFORMIEREN")

    def _set_status(self, msg):
        self.root.after(0, lambda: self.status_var.set(msg))

    def _save_dialog(self):
        if not self.result_image:
            return
        path = filedialog.asksaveasfilename(
            title="Transformiertes Bild speichern",
            defaultextension=".png",
            initialfile=self.name_var.get() or "ausgabe",
            filetypes=[("PNG", "*.png"), ("JPEG", "*.jpg"),
                       ("WebP", "*.webp"), ("Alle Dateien", "*.*")])
        if path:
            self.result_image.save(path)
            messagebox.showinfo("Gespeichert", f"Bild gespeichert unter:\n{path}")


if __name__ == "__main__":
    root = tk.Tk()
    root.minsize(880, 680)
    app = ImageTransformerApp(root)
    root.mainloop()