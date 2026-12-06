"""Создаёт PNG-копию фотографии из пикселей после поворота по EXIF."""

from io import BytesIO
import os
from pathlib import Path
from queue import Empty, Queue
from tempfile import NamedTemporaryFile
from threading import Thread
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

from PIL import Image, ImageOps


MAX_BYTES = 50 * 1024 * 1024
MAX_PIXELS = 24_000_000


def export_png(source: Path, destination: Path) -> None:
    if destination.suffix.lower() != ".png":
        raise ValueError("Укажите имя с расширением .png.")
    with source.open("rb") as stream:
        data = stream.read(MAX_BYTES + 1)
    if len(data) > MAX_BYTES:
        raise ValueError("Исходный файл больше 50 МиБ.")
    with Image.open(BytesIO(data), formats=["JPEG", "PNG", "WEBP"]) as original:
        if original.width * original.height > MAX_PIXELS:
            raise ValueError("Изображение больше 24 мегапикселей.")
        if getattr(original, "n_frames", 1) != 1:
            raise ValueError("Выберите статичное изображение.")
        with ImageOps.exif_transpose(original) as oriented:
            mode = "RGBA" if "A" in oriented.getbands() or "transparency" in oriented.info else "RGB"
            with oriented.convert(mode) as pixels, Image.new(mode, oriented.size) as clean:
                clean.paste(pixels)
                save_new_png(clean, destination)


def save_new_png(image, destination: Path) -> None:
    with NamedTemporaryFile(dir=destination.parent, suffix=".png", delete=False) as temp:
        temporary = Path(temp.name)
        try:
            image.save(temp, "PNG")
            temp.flush()
            temp.close()
            if os.name == "nt":
                temporary.rename(destination)
            else:
                os.link(temporary, destination)
        finally:
            temp.close()
            temporary.unlink(missing_ok=True)


def main():
    window = tk.Tk()
    window.title("PhotoPlain · Фото для отправки")
    window.geometry("575x220")
    panel = ttk.Frame(window, padding=16)
    panel.pack(fill="both", expand=True)
    ttk.Label(
        panel, text="Создайте PNG из пикселей фотографии без EXIF, XMP и ICC.",
        wraplength=510,
    ).pack(anchor="w")
    status = tk.StringVar(value="Поддерживаются статичные JPEG, PNG и WebP.")
    pending = Queue()

    def worker(source, destination):
        try:
            export_png(source, destination)
        except (OSError, ValueError, Image.DecompressionBombError) as error:
            pending.put((False, str(error)))
        else:
            pending.put((True, destination.name))

    def wait_for_result():
        try:
            success, message = pending.get_nowait()
        except Empty:
            window.after(50, wait_for_result)
            return
        button.configure(state="normal")
        status.set(f"Сохранено {message}" if success else "Сохранение не удалось.")
        if not success:
            messagebox.showerror("PhotoPlain", message, parent=window)

    def choose():
        source = filedialog.askopenfilename(
            parent=window,
            filetypes=[("Изображения", "*.jpg *.jpeg *.png *.webp"), ("Все файлы", "*")],
        )
        if not source:
            return
        source = Path(source)
        destination = filedialog.asksaveasfilename(
            parent=window, defaultextension=".png", initialdir=source.parent,
            initialfile="photo-clean.png", filetypes=[("PNG", "*.png")],
        )
        if not destination:
            return
        button.configure(state="disabled")
        status.set("Создаю PNG…")
        Thread(target=worker, args=(source, Path(destination))).start()
        window.after(50, wait_for_result)

    button = ttk.Button(panel, text="Выбрать фото…", command=choose)
    button.pack(anchor="w", pady=14)
    ttk.Label(panel, textvariable=status, wraplength=500).pack(anchor="w")
    window.mainloop()


if __name__ == "__main__":
    main()
