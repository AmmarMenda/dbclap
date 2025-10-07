import cv2
import tkinter as tk
from tkinter import messagebox
from PIL import Image, ImageTk
import pyscreenshot as ImageGrab
from datetime import datetime
import time
import numpy as np
import sounddevice as sd
import queue
import sys

class WebcamApp:
    def __init__(self, window, window_title):
        self.window = window
        self.window.title(window_title)
        self.window.resizable(False, False)

        # --- Webcam Setup ---
        self.cap = cv2.VideoCapture(0)
        if not self.cap.isOpened():
            messagebox.showerror("Webcam Error", "Could not open webcam.")
            self.window.destroy()
            return

        self.video_label = tk.Label(window)
        self.video_label.pack(padx=10, pady=10)

        # --- GUI Buttons ---
        button_frame = tk.Frame(window)
        button_frame.pack(padx=10, pady=(0, 10), fill="x", expand=True)
        self.screenshot_btn = tk.Button(button_frame, text="Screenshot", command=self.take_screenshot)
        self.screenshot_btn.pack(side="left", fill="x", expand=True, padx=(0, 5))
        self.quit_btn = tk.Button(button_frame, text="Quit", command=self.quit)
        self.quit_btn.pack(side="right", fill="x", expand=True, padx=(5, 0))

        # --- Stable Clap Detection Setup ---
        self.audio_queue = queue.Queue()
        self.clap_threshold = 0.2
        self.last_clap_time = 0
        self.double_clap_window = 1.0

        # --- FINAL FIX: Cooldown/Debounce variables ---
        self.screenshot_cooldown = 2.0  # 2 seconds between clap-triggered screenshots
        self.last_screenshot_time = 0

        # --- Main Application Loops ---
        self.is_running = True
        self.stream = None
        self.update_frame()
        self.start_audio_stream()
        if self.stream:
            self.window.after(100, self.check_for_claps)

        self.window.protocol("WM_DELETE_WINDOW", self.quit)

    def audio_callback(self, indata, frames, time_info, status):
        if status:
            print(status, file=sys.stderr)
        self.audio_queue.put(indata.copy())

    def start_audio_stream(self):
        try:
            device_info = sd.query_devices(sd.default.device[0], 'input')
            samplerate = int(device_info['default_samplerate'])
            self.stream = sd.InputStream(callback=self.audio_callback, channels=1, samplerate=samplerate)
            self.stream.start()
            print(f"Audio stream started at {samplerate} Hz.")
        except Exception as e:
            messagebox.showwarning("Audio Error", f"Could not start audio stream: {e}\nClap detection will be disabled.")
            self.stream = None

    def update_frame(self):
        if not self.is_running: return
        ret, frame = self.cap.read()
        if ret:
            cv2image = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            pil_img = Image.fromarray(cv2image)
            self.photo = ImageTk.PhotoImage(image=pil_img)
            self.video_label.configure(image=self.photo)
        self.window.after(15, self.update_frame)

    def check_for_claps(self):
        if not self.is_running or self.stream is None: return

        try:
            while not self.audio_queue.empty():
                audio_data = self.audio_queue.get()
                amplitude = np.max(np.abs(audio_data))
                current_time = time.time()

                # Ignore all sound if we are in the cooldown period
                if current_time - self.last_screenshot_time < self.screenshot_cooldown:
                    continue

                if amplitude > self.clap_threshold:
                    if (current_time - self.last_clap_time) <= self.double_clap_window:
                        print(f"Double clap detected! Amplitude: {amplitude:.2f}")
                        self.take_screenshot()
                        self.last_clap_time = 0
                        # Start the cooldown timer
                        self.last_screenshot_time = current_time
                    else:
                        self.last_clap_time = current_time
        except queue.Empty:
            pass
        finally:
            self.window.after(100, self.check_for_claps)

    def take_screenshot(self):
        try:
            timestamp = datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
            filename = f"screenshot_{timestamp}.png"
            ImageGrab.grab().save(filename)
            messagebox.showinfo("Success", f"Screenshot saved as {filename}")
        except Exception as e:
            messagebox.showerror("Screenshot Error", f"Could not take screenshot: {e}")

    def quit(self):
        print("Shutting down...")
        self.is_running = False
        if self.stream:
            self.stream.stop()
            self.stream.close()
        self.cap.release()
        self.window.destroy()

if __name__ == "__main__":
    root = tk.Tk()
    app = WebcamApp(root, "Webcam & Clap Screenshot")
    root.mainloop()
